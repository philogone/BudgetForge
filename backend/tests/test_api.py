from decimal import Decimal

from .conftest import PDF_BYTES, expense_payload

D = Decimal


# ---------- Auth & rôles
async def test_login_bad_password(client):
    r = await client.post("/api/auth/login", data={"username": "admin@test.io", "password": "nope"})
    assert r.status_code == 401


async def test_endpoints_require_auth(client, budget):
    assert (await client.get("/api/years")).status_code == 401


async def test_reader_can_read_but_not_write(client, admin, reader, budget):
    assert (await client.get("/api/budgets/2026", headers=reader)).status_code == 200
    r = await client.post("/api/years/2026/categories", json={"name": "X"}, headers=reader)
    assert r.status_code == 403
    r = await client.post("/api/expenses", json=expense_payload(budget["cloud"]["id"]), headers=reader)
    assert r.status_code == 403
    assert (await client.get("/api/users", headers=reader)).status_code == 403
    assert (await client.get("/api/exports/2026/expenses.csv", headers=reader)).status_code == 200


async def test_last_admin_cannot_be_demoted(client, admin):
    me = (await client.get("/api/auth/me", headers=admin)).json()
    r = await client.patch(f"/api/users/{me['id']}", json={"role": "LECTEUR"}, headers=admin)
    assert r.status_code == 409


# ---------- Agrégation bout en bout
async def test_budget_tree_aggregates_bottom_up(client, admin, budget):
    b = (await client.get("/api/budgets/2026", headers=admin)).json()["total"]
    infra, lic = b["children"]
    assert D(infra["allocated"]) == D("1500.50")
    assert D(lic["allocated"]) == D("2000.00")
    assert D(b["allocated"]) == D("3500.50")


async def test_allocation_only_on_subcategory(client, admin, budget):
    # Aucun champ de montant n'est accepté au niveau catégorie : il est ignoré, le total reste calculé
    r = await client.patch(f"/api/categories/{budget['infra']['id']}", json={"allocated": "99999"}, headers=admin)
    assert r.status_code == 200
    b = (await client.get("/api/budgets/2026", headers=admin)).json()["total"]
    assert D(b["children"][0]["allocated"]) == D("1500.50")


async def test_total_follows_subcategory_edits(client, admin, budget):
    await client.patch(f"/api/subcategories/{budget['cloud']['id']}", json={"allocated": "2000.00"}, headers=admin)
    b = (await client.get("/api/budgets/2026", headers=admin)).json()["total"]
    assert D(b["allocated"]) == D("4500.50")


# ---------- Dépenses / TVA
async def test_expense_vat_computed_automatically(client, admin, budget):
    r = await client.post("/api/expenses", json=expense_payload(budget["cloud"]["id"], montant_ht="19.99"), headers=admin)
    assert r.status_code == 201, r.text
    e = r.json()
    assert (D(e["montant_ht"]), D(e["montant_tva"]), D(e["montant_ttc"])) == (D("19.99"), D("4.00"), D("23.99"))


async def test_expense_vat_rates_and_free_rate(client, admin, budget):
    for rate, tva in [("10.00", "10.00"), ("5.50", "5.50"), ("0.00", "0.00"), ("8.50", "8.50")]:
        r = await client.post("/api/expenses", json=expense_payload(budget["cloud"]["id"], taux_tva=rate), headers=admin)
        assert D(r.json()["montant_tva"]) == D(tva)


async def test_expense_vat_manual_rounding_adjustment(client, admin, budget):
    r = await client.post("/api/expenses", json=expense_payload(budget["cloud"]["id"], montant_tva="20.01"), headers=admin)
    assert (D(r.json()["montant_tva"]), D(r.json()["montant_ttc"])) == (D("20.01"), D("120.01"))
    r = await client.post("/api/expenses", json=expense_payload(budget["cloud"]["id"], montant_tva="30.00"), headers=admin)
    assert r.status_code == 422


async def test_expense_update_recomputes_vat(client, admin, budget):
    e = (await client.post("/api/expenses", json=expense_payload(budget["cloud"]["id"]), headers=admin)).json()
    r = await client.patch(f"/api/expenses/{e['id']}", json={"montant_ht": "200.00", "taux_tva": "10.00"}, headers=admin)
    assert (D(r.json()["montant_tva"]), D(r.json()["montant_ttc"])) == (D("20.00"), D("220.00"))


async def test_expense_validation(client, admin, budget):
    sid = budget["cloud"]["id"]
    assert (await client.post("/api/expenses", json=expense_payload(sid, expense_date="2025-03-10"), headers=admin)).status_code == 422
    assert (await client.post("/api/expenses", json=expense_payload(sid, montant_ht="-1"), headers=admin)).status_code == 422
    assert (await client.post("/api/expenses", json=expense_payload(sid, taux_tva="150"), headers=admin)).status_code == 422
    assert (await client.post("/api/expenses", json=expense_payload(sid, status="BIDON"), headers=admin)).status_code == 422
    assert (await client.post("/api/expenses", json=expense_payload(9999), headers=admin)).status_code == 404


async def test_kpis_follow_expenses_and_status(client, admin, budget):
    sid = budget["cloud"]["id"]
    for ht, st in [("100.00", "FACTURE"), ("200.00", "ENGAGE"), ("400.00", "PREVISIONNEL")]:
        await client.post("/api/expenses", json=expense_payload(sid, montant_ht=ht, status=st), headers=admin)
    k = (await client.get("/api/dashboard/2026?basis=ht", headers=admin)).json()["kpis"]
    assert D(k["allocated"]) == D("3500.50")
    assert D(k["engaged"]) == D("300.00")           # ENGAGE + FACTURE, prévisionnel exclu
    assert D(k["invoiced"]) == D("100.00")
    assert D(k["remaining_to_commit"]) == D("3200.50")
    assert D(k["remaining_to_pay"]) == D("200.00")
    assert D(k["consumption_rate"]) == D("2.86")
    t = (await client.get("/api/dashboard/2026?basis=ttc", headers=admin)).json()["kpis"]
    assert D(t["invoiced"]) == D("120.00") and D(t["engaged"]) == D("360.00")
    assert D(t["total_vat_invoiced"]) == D("20.00")


async def test_dashboard_alerts_and_monthly(client, admin, budget):
    sid = budget["backup"]["id"]  # alloué 500.50
    e = (await client.post("/api/expenses", json=expense_payload(sid, montant_ht="600.00", expense_date="2026-02-01"),
                           headers=admin)).json()
    d = (await client.get("/api/dashboard/2026", headers=admin)).json()
    assert d["overruns"][0]["subcategory"] == "Backup" and D(d["overruns"][0]["overrun"]) == D("99.50")
    assert [m["expense_id"] for m in d["missing_proofs"]] == [e["id"]]  # FACTURE sans PDF
    feb = d["monthly"][1]
    assert D(feb["engaged"]) == D("600.00") and D(feb["invoiced"]) == D("600.00")
    assert len(d["monthly"]) == 12


# ---------- Années : clonage et exceptions
async def test_clone_year_without_and_with_amounts(client, admin, budget):
    await client.patch(f"/api/subcategories/{budget['backup']['id']}", json={"active": False}, headers=admin)
    r = await client.post("/api/years", json={"year": 2027, "clone_from_year": 2026}, headers=admin)
    assert r.status_code == 201
    b = (await client.get("/api/budgets/2027", headers=admin)).json()["total"]
    names = [(c["name"], [s["name"] for s in c["children"]]) for c in b["children"]]
    assert names == [("Infrastructure", ["Cloud"]), ("Licences", ["SaaS"])]   # pôle désactivé non reconduit
    assert D(b["allocated"]) == D("0.00")
    await client.post("/api/years", json={"year": 2028, "clone_from_year": 2026, "carry_amounts": True}, headers=admin)
    b = (await client.get("/api/budgets/2028", headers=admin)).json()["total"]
    assert D(b["allocated"]) == D("3000.00")


async def test_year_exceptions_are_isolated(client, admin, budget):
    await client.post("/api/years", json={"year": 2027, "clone_from_year": 2026, "carry_amounts": True}, headers=admin)
    b27 = (await client.get("/api/budgets/2027", headers=admin)).json()["total"]
    cat27 = b27["children"][0]
    await client.patch(f"/api/categories/{cat27['id']}", json={"name": "Infra & Cloud"}, headers=admin)
    await client.post(f"/api/years/2027/categories", json={"name": "Sécurité"}, headers=admin)
    b26 = (await client.get("/api/budgets/2026", headers=admin)).json()["total"]
    assert [c["name"] for c in b26["children"]] == ["Infrastructure", "Licences"]
    assert D(b26["allocated"]) == D("3500.50")


async def test_duplicate_year_and_category_conflict(client, admin, budget):
    assert (await client.post("/api/years", json={"year": 2026}, headers=admin)).status_code == 409
    r = await client.post("/api/years/2026/categories", json={"name": "Infrastructure"}, headers=admin)
    assert r.status_code == 409


async def test_cannot_delete_subcategory_with_expenses_but_can_deactivate(client, admin, budget):
    sid = budget["cloud"]["id"]
    await client.post("/api/expenses", json=expense_payload(sid), headers=admin)
    assert (await client.delete(f"/api/subcategories/{sid}", headers=admin)).status_code == 409
    assert (await client.patch(f"/api/subcategories/{sid}", json={"active": False}, headers=admin)).status_code == 200
    r = await client.post("/api/expenses", json=expense_payload(sid), headers=admin)
    assert r.status_code == 409   # pôle désactivé : plus de nouvelle dépense


# ---------- Upload PDF
async def _new_expense(client, admin, budget):
    return (await client.post("/api/expenses", json=expense_payload(budget["cloud"]["id"]), headers=admin)).json()


def pdf(name="facture.pdf", data=PDF_BYTES, ctype="application/pdf"):
    return ("files", (name, data, ctype))


async def test_upload_valid_pdf_download_and_flag(client, admin, budget):
    e = await _new_expense(client, admin, budget)
    r = await client.post(f"/api/expenses/{e['id']}/attachments", files=[pdf()], headers=admin)
    assert r.status_code == 201, r.text
    att = r.json()[0]
    import hashlib
    assert att["sha256"] == hashlib.sha256(PDF_BYTES).hexdigest() and att["size"] == len(PDF_BYTES)
    d = await client.get(f"/api/attachments/{att['id']}/download?inline=true", headers=admin)
    assert d.status_code == 200 and d.content == PDF_BYTES and d.headers["content-type"] == "application/pdf"
    assert "inline" in d.headers["content-disposition"]
    assert (await client.get(f"/api/expenses/{e['id']}", headers=admin)).json()["has_pdf"] is True


async def test_upload_multiple_files_and_uuid_storage(client, admin, budget):
    e = await _new_expense(client, admin, budget)
    r = await client.post(f"/api/expenses/{e['id']}/attachments",
                          files=[pdf("a.pdf"), pdf("b.pdf", PDF_BYTES + b"x")], headers=admin)
    assert r.status_code == 201 and len(r.json()) == 2
    from app.config import settings
    import os, re
    stored = os.listdir(settings.pdf_storage_dir)
    assert stored and all(re.fullmatch(r"[0-9a-f-]{36}\.pdf", n) for n in stored)   # noms UUID, pas ceux de l'utilisateur


async def test_upload_rejects_wrong_mime(client, admin, budget):
    e = await _new_expense(client, admin, budget)
    r = await client.post(f"/api/expenses/{e['id']}/attachments", files=[pdf("x.pdf", PDF_BYTES, "text/plain")], headers=admin)
    assert r.status_code == 415


async def test_upload_rejects_fake_pdf_content(client, admin, budget):
    e = await _new_expense(client, admin, budget)
    r = await client.post(f"/api/expenses/{e['id']}/attachments", files=[pdf("x.pdf", b"MZ not a pdf")], headers=admin)
    assert r.status_code == 415


async def test_upload_rejects_oversize(client, admin, budget, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    e = await _new_expense(client, admin, budget)
    big = b"%PDF-1.4\n" + b"0" * (1024 * 1024 + 10)
    r = await client.post(f"/api/expenses/{e['id']}/attachments", files=[pdf("big.pdf", big)], headers=admin)
    assert r.status_code == 413


async def test_upload_duplicate_detection(client, admin, budget):
    e1, e2 = await _new_expense(client, admin, budget), await _new_expense(client, admin, budget)
    await client.post(f"/api/expenses/{e1['id']}/attachments", files=[pdf()], headers=admin)
    again = await client.post(f"/api/expenses/{e1['id']}/attachments", files=[pdf("copie.pdf")], headers=admin)
    assert again.status_code == 409                                    # même dépense : refusé
    other = await client.post(f"/api/expenses/{e2['id']}/attachments", files=[pdf()], headers=admin)
    assert other.status_code == 201 and other.json()[0]["duplicate_of_expense_id"] == e1["id"]   # autre dépense : signalé


async def test_upload_atomic_one_bad_file_stores_nothing(client, admin, budget):
    e = await _new_expense(client, admin, budget)
    r = await client.post(f"/api/expenses/{e['id']}/attachments",
                          files=[pdf("ok.pdf"), pdf("bad.pdf", b"nope")], headers=admin)
    assert r.status_code == 415
    assert (await client.get(f"/api/expenses/{e['id']}", headers=admin)).json()["attachments"] == []


async def test_delete_expense_removes_files(client, admin, budget):
    from app.config import settings
    import os
    e = await _new_expense(client, admin, budget)
    await client.post(f"/api/expenses/{e['id']}/attachments", files=[pdf("unique.pdf", PDF_BYTES + b"u")], headers=admin)
    before = set(os.listdir(settings.pdf_storage_dir))
    assert (await client.delete(f"/api/expenses/{e['id']}", headers=admin)).status_code == 204
    assert len(set(os.listdir(settings.pdf_storage_dir))) == len(before) - 1


# ---------- API externe
async def _key(client, admin):
    r = await client.post("/api/api-keys", json={"name": "ERP"}, headers=admin)
    assert r.status_code == 201
    return r.json()


async def test_external_requires_api_key(client, admin, budget):
    assert (await client.get("/api/v1/external/budgets/2026")).status_code == 401
    assert (await client.get("/api/v1/external/budgets/2026", headers={"X-API-Key": "bf_wrong"})).status_code == 401
    assert (await client.get("/api/v1/external/budgets/2026", headers=admin)).status_code == 401   # un JWT ne suffit pas


async def test_api_key_is_stored_hashed(client, admin):
    k = await _key(client, admin)
    from sqlalchemy import select
    from app.db import SessionLocal
    from app.models import ApiKey
    async with SessionLocal() as s:
        row = (await s.execute(select(ApiKey))).scalar_one()
    assert k["key"] not in (row.key_hash, row.prefix) and len(row.key_hash) == 64
    listing = (await client.get("/api/api-keys", headers=admin)).json()[0]
    assert "key" not in listing


async def test_external_budget_and_expenses(client, admin, budget):
    sid = budget["cloud"]["id"]
    await client.post("/api/expenses", json=expense_payload(sid, montant_ht="100.00", status="FACTURE"), headers=admin)
    await client.post("/api/expenses", json=expense_payload(sid, montant_ht="50.00", status="ENGAGE", taux_tva="10.00"), headers=admin)
    await client.post("/api/expenses", json=expense_payload(budget["saas"]["id"], montant_ht="10.00", status="FACTURE"), headers=admin)
    h = {"X-API-Key": (await _key(client, admin))["key"]}

    b = (await client.get("/api/v1/external/budgets/2026", headers=h)).json()
    assert b["year"] == 2026
    tot = b["total"]
    assert D(tot["allocated"]) == D("3500.50")
    assert (D(tot["invoiced"]["ht"]), D(tot["invoiced"]["tva"]), D(tot["invoiced"]["ttc"])) == (D("110.00"), D("22.00"), D("132.00"))
    assert D(tot["engaged"]["ht"]) == D("160.00")
    infra = tot["children"][0]
    assert infra["name"] == "Infrastructure" and infra["children"][0]["name"] == "Cloud"
    assert D(infra["children"][0]["remaining_to_commit"]["ht"]) == D("850.00")

    allx = (await client.get("/api/v1/external/budgets/2026/expenses", headers=h)).json()
    assert len(allx) == 3
    f = (await client.get(f"/api/v1/external/budgets/2026/expenses?subcategory_id={sid}&status=ENGAGE", headers=h)).json()
    assert len(f) == 1 and f[0]["status"] == "ENGAGE"
    c = (await client.get(f"/api/v1/external/budgets/2026/expenses?category_id={budget['lic']['id']}", headers=h)).json()
    assert [e["subcategory"] for e in c] == ["SaaS"]
    assert (await client.get("/api/v1/external/budgets/1999", headers=h)).status_code == 404


async def test_external_is_read_only(client, admin, budget):
    h = {"X-API-Key": (await _key(client, admin))["key"]}
    for method in ("post", "put", "patch", "delete"):
        r = await getattr(client, method)("/api/v1/external/budgets/2026", headers=h)
        assert r.status_code == 405


async def test_revoked_key_is_rejected(client, admin, budget):
    k = await _key(client, admin)
    h = {"X-API-Key": k["key"]}
    assert (await client.get("/api/v1/external/budgets/2026", headers=h)).status_code == 200
    assert (await client.delete(f"/api/api-keys/{k['id']}", headers=admin)).status_code == 200
    assert (await client.get("/api/v1/external/budgets/2026", headers=h)).status_code == 401


async def test_openapi_documents_external_api(client):
    spec = (await client.get("/api/openapi.json")).json()
    assert "/api/v1/external/budgets/{year}" in spec["paths"]
    assert "/api/v1/external/budgets/{year}/expenses" in spec["paths"]
    assert (await client.get("/api/docs")).status_code == 200


# ---------- Exports
async def _with_data(client, admin, budget):
    sid = budget["cloud"]["id"]
    e = (await client.post("/api/expenses", json=expense_payload(sid, label="Facture; avec \"guillemets\""), headers=admin)).json()
    await client.post(f"/api/expenses/{e['id']}/attachments", files=[pdf()], headers=admin)
    await client.post("/api/expenses", json=expense_payload(budget["saas"]["id"], label="Licence", status="ENGAGE"), headers=admin)


async def test_export_csv(client, admin, budget):
    await _with_data(client, admin, budget)
    r = await client.get("/api/exports/2026/expenses.csv", headers=admin)
    assert r.status_code == 200 and "text/csv" in r.headers["content-type"]
    assert r.content.startswith(b"\xef\xbb\xbf")
    lines = r.content.decode("utf-8-sig").splitlines()
    assert lines[0] == ("Année;Catégorie;Sous-catégorie;Fournisseur;Libellé;Statut;Date;N° Facture;Montant HT;"
                        "Taux TVA;Montant TVA;Montant TTC;Justificatif PDF")
    assert len(lines) == 3
    cloud = next(l for l in lines if "Cloud" in l)
    assert "100,00;20,00;20,00;120,00;Oui" in cloud and "10/03/2026" in cloud
    assert next(l for l in lines if "SaaS" in l).endswith("Non")
    filtered = (await client.get(f"/api/exports/2026/expenses.csv?category_id={budget['lic']['id']}", headers=admin)).content
    assert len(filtered.decode("utf-8-sig").splitlines()) == 2


async def test_export_xlsx_multi_sheets(client, admin, budget):
    await _with_data(client, admin, budget)
    r = await client.get("/api/exports/2026/expenses.xlsx", headers=admin)
    assert r.status_code == 200
    import io
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames[:2] == ["Synthèse", "Dépenses"] and "Infrastructure" in wb.sheetnames and "Licences" in wb.sheetnames
    ws = wb["Dépenses"]
    assert [c.value for c in ws[1]][:3] == ["Année", "Catégorie", "Sous-catégorie"]
    assert ws.cell(2, 9).value == 100 and ws.cell(2, 12).value == 120 and ws.cell(2, 13).value == "Oui"
    syn = wb["Synthèse"]
    assert any(row[0].value == "TOTAL" and row[2].value == 3500.5 for row in syn.iter_rows())


async def test_export_pdfs(client, admin, budget):
    await _with_data(client, admin, budget)
    for url in ("/api/exports/2026/budget.pdf",
                f"/api/exports/2026/categories/{budget['infra']['id']}.pdf",
                f"/api/exports/2026/subcategories/{budget['cloud']['id']}.pdf"):
        r = await client.get(url, headers=admin)
        assert r.status_code == 200, (url, r.text[:200])
        assert r.content.startswith(b"%PDF-") and len(r.content) > 2000
    assert (await client.get("/api/exports/2026/categories/9999.pdf", headers=admin)).status_code == 404


async def test_pdf_has_page_numbering_and_content(client, admin, budget):
    await _with_data(client, admin, budget)
    r = await client.get("/api/exports/2026/categories/%d.pdf" % budget["infra"]["id"], headers=admin)
    import io, re
    from pypdf import PdfReader
    pages = PdfReader(io.BytesIO(r.content)).pages
    n = len(pages)
    text = "\n".join(p.extract_text() for p in pages)
    assert f"Page {n} / {n}" in text                      # pied de page « Page X / Y »
    assert "Infrastructure" in text and "guillemets" in text
    assert "Oui" in text                                   # justificatif présent
    assert "1 000,00" in re.sub(r"[  \s]+", " ", text)   # format monétaire français
