"""Règles d'agrégation ascendante (Bottom-Up) — tests purs, sans base."""
from decimal import Decimal
from types import SimpleNamespace as NS

from app.services.aggregation import Amounts, build_tree

D = Decimal


def cat(i, name, active=True):
    return NS(id=i, name=name, active=active)


def sub(i, cid, name, alloc, active=True):
    return NS(id=i, category_id=cid, name=name, allocated=D(alloc), active=active)


def amt(ht, tva):
    return Amounts(D(ht), D(tva), D(ht) + D(tva))


def test_category_is_exact_sum_of_subcategories_and_total_sum_of_categories():
    cats = [cat(1, "Infra"), cat(2, "Licences")]
    subs = [sub(1, 1, "Cloud", "0.10"), sub(2, 1, "Backup", "0.20"), sub(3, 2, "SaaS", "1000.35")]
    root = build_tree(2026, cats, subs, {})
    infra, lic = root.children
    assert infra.allocated == D("0.30")          # pas de dérive flottante
    assert lic.allocated == D("1000.35")
    assert root.allocated == D("1000.65")
    assert root.allocated == sum(c.allocated for c in root.children)


def test_spending_rolls_up_by_status():
    cats = [cat(1, "Infra")]
    subs = [sub(1, 1, "Cloud", "1000"), sub(2, 1, "Backup", "500")]
    sums = {
        (1, "PREVISIONNEL"): amt("50.00", "10.00"),
        (1, "ENGAGE"): amt("200.00", "40.00"),
        (1, "FACTURE"): amt("300.00", "60.00"),
        (2, "FACTURE"): amt("100.00", "20.00"),
    }
    root = build_tree(2026, cats, subs, sums)
    infra = root.children[0]
    assert infra.forecast == amt("50.00", "10.00")
    assert infra.invoiced == amt("400.00", "80.00")
    assert infra.engaged == amt("600.00", "120.00")      # ENGAGE + FACTURE
    assert root.engaged.ttc == D("720.00")
    assert root.remaining_to_commit("ht") == D("1500") - D("600.00")
    assert root.remaining_to_pay == amt("200.00", "40.00")  # engagé - facturé
    assert root.consumption_rate("ht") == D("26.67")        # 400 / 1500


def test_consumption_rate_zero_allocation_no_division_error():
    root = build_tree(2026, [cat(1, "A")], [sub(1, 1, "x", "0")], {(1, "FACTURE"): amt("10.00", "2.00")})
    assert root.consumption_rate("ht") == D("0.00")


def test_inactive_subcategory_and_category_envelope_excluded_but_spending_kept():
    cats = [cat(1, "Infra"), cat(2, "Old", active=False)]
    subs = [sub(1, 1, "Cloud", "1000"), sub(2, 1, "Legacy", "400", active=False), sub(3, 2, "X", "999")]
    sums = {(2, "FACTURE"): amt("10.00", "2.00")}
    root = build_tree(2026, cats, subs, sums)
    assert root.allocated == D("1000.00")
    assert root.invoiced.ht == D("10.00")


def test_empty_year():
    root = build_tree(2030, [], [], {})
    assert root.allocated == D("0.00") and root.children == []
