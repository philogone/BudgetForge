import csv
import io
from datetime import date
from decimal import Decimal
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
STATUS_FR = {"PREVISIONNEL": "Prévisionnel", "ENGAGE": "Engagé", "FACTURE": "Facturé"}

COLUMNS = ["Année", "Catégorie", "Sous-catégorie", "Fournisseur", "Libellé", "Statut", "Date", "N° Facture",
           "Montant HT", "Taux TVA", "Montant TVA", "Montant TTC", "Justificatif PDF"]


def _eur(v) -> str:
    v = Decimal(v)
    s = f"{v:,.2f}".replace(",", " ").replace(".", ",")
    return f"{s} €"


def _env() -> Environment:
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))
    env.filters["eur"] = _eur
    env.filters["pct"] = lambda v: f"{Decimal(v):.2f}".replace(".", ",") + " %"
    env.filters["fdate"] = lambda d: d.strftime("%d/%m/%Y")
    env.filters["status"] = lambda s: STATUS_FR.get(s, s)
    return env


def render_pdf(template: str, **ctx) -> bytes:
    from weasyprint import HTML  # import tardif : charge Pango uniquement quand nécessaire

    html = _env().get_template(template).render(generated=date.today(), **ctx)
    return HTML(string=html).write_pdf()


def row_values(e: dict) -> list:
    return [e["year"], e["category"], e["subcategory"], e["supplier"], e["label"], STATUS_FR[e["status"]],
            e["expense_date"], e["invoice_number"], e["montant_ht"], e["taux_tva"], e["montant_tva"],
            e["montant_ttc"], "Oui" if e["has_pdf"] else "Non"]


def build_csv(expenses: list[dict]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(COLUMNS)
    for e in expenses:
        vals = row_values(e)
        vals[6] = e["expense_date"].strftime("%d/%m/%Y")
        for i in (8, 9, 10, 11):  # décimales à la française
            vals[i] = f"{Decimal(vals[i]):.2f}".replace(".", ",")
        w.writerow(vals)
    return buf.getvalue().encode("utf-8-sig")  # BOM : ouverture directe dans Excel


HEADER_FILL = PatternFill("solid", fgColor="1E3A5F")
HEADER_FONT = Font(bold=True, color="FFFFFF")
THIN = Side(style="thin", color="D0D5DD")
EUR_FMT = '#,##0.00 "€"'


def _style_header(ws, row=1):
    for c in ws[row]:
        c.fill, c.font = HEADER_FILL, HEADER_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _autowidth(ws):
    for i, col in enumerate(ws.columns, 1):
        width = max((len(str(c.value)) if c.value is not None else 0) for c in col)
        ws.column_dimensions[get_column_letter(i)].width = min(max(width + 2, 10), 50)


def _expense_sheet(ws, expenses: list[dict]):
    ws.append(COLUMNS)
    _style_header(ws)
    for e in expenses:
        ws.append(row_values(e))
    for r in ws.iter_rows(min_row=2):
        r[6].number_format = "DD/MM/YYYY"
        r[9].number_format = '0.00"%"'
        for i in (8, 10, 11):
            r[i].number_format = EUR_FMT
        for c in r:
            c.border = Border(bottom=THIN)
    n = len(expenses) + 1
    if expenses:
        ws.append(["", "", "", "", "TOTAL", "", "", "", f"=SUBTOTAL(109,I2:I{n})", "",
                   f"=SUBTOTAL(109,K2:K{n})", f"=SUBTOTAL(109,L2:L{n})", ""])
        for c in ws[n + 1]:
            c.font = Font(bold=True)
        for i in (9, 11, 12):
            ws.cell(row=n + 1, column=i).number_format = EUR_FMT
        ws.auto_filter.ref = f"A1:M{n}"
    ws.freeze_panes = "A2"
    _autowidth(ws)


def build_xlsx(year: int, tree: dict, expenses: list[dict]) -> bytes:
    """Classeur multi-onglets : Synthèse, Dépenses, puis un onglet par catégorie."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Synthèse"
    ws.append([f"Budget IT {year}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    ws.append(["Catégorie", "Sous-catégorie", "Alloué", "Engagé HT", "Engagé TVA", "Engagé TTC",
               "Facturé HT", "Facturé TVA", "Facturé TTC", "Reste à engager (HT)", "Reste à payer (HT)",
               "Conso. HT (%)"])
    _style_header(ws, 3)

    def line(cat, name, n):
        return [cat, name, n["allocated"], n["engaged"].ht, n["engaged"].tva, n["engaged"].ttc,
                n["invoiced"].ht, n["invoiced"].tva, n["invoiced"].ttc,
                n["remaining_to_commit"]["ht"], n["remaining_to_pay"].ht, n["consumption_rate"]["ht"]]

    for cat in tree["children"]:
        ws.append(line(cat["name"], "(total catégorie)", cat))
        for c in ws[ws.max_row]:
            c.font = Font(bold=True)
        for sub in cat["children"]:
            ws.append(line("", sub["name"], sub))
    ws.append(line("TOTAL", "", tree))
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="E8EEF5")
    for r in ws.iter_rows(min_row=4):
        for c in r[2:11]:
            c.number_format = EUR_FMT
        r[11].number_format = '0.00"%"'
    ws.freeze_panes = "A4"
    _autowidth(ws)
    ws.column_dimensions["A"].width = 28

    _expense_sheet(wb.create_sheet("Dépenses"), expenses)
    by_cat: dict[str, list[dict]] = {}
    for e in expenses:
        by_cat.setdefault(e["category"], []).append(e)
    used = {"Synthèse", "Dépenses"}
    for name, rows in by_cat.items():
        title = "".join(ch for ch in name if ch not in '[]:*?/\\')[:31] or "Catégorie"
        base, k = title, 2
        while title in used:
            title = f"{base[:28]}_{k}"
            k += 1
        used.add(title)
        _expense_sheet(wb.create_sheet(title), rows)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
