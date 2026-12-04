"""Calculs HT / TVA / TTC — Decimal uniquement, arrondi commercial (ROUND_HALF_UP)."""
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
STANDARD_RATES = [Decimal("20.00"), Decimal("10.00"), Decimal("5.50"), Decimal("0.00")]


def q2(value: Decimal) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def compute_vat(ht: Decimal, rate: Decimal) -> Decimal:
    """Montant de TVA = HT × taux / 100, arrondi au centime."""
    return q2(Decimal(ht) * Decimal(rate) / Decimal(100))


def compute_amounts(
    ht: Decimal, rate: Decimal, vat_override: Decimal | None = None, tolerance: Decimal = Decimal("1.00")
) -> tuple[Decimal, Decimal, Decimal]:
    """Retourne (ht, tva, ttc).

    `vat_override` permet de corriger la TVA d'un écart d'arrondi facture ;
    l'écart avec la TVA calculée ne doit pas dépasser `tolerance`.
    """
    ht = q2(ht)
    computed = compute_vat(ht, rate)
    if vat_override is None:
        tva = computed
    else:
        tva = q2(vat_override)
        if tva < 0 or abs(tva - computed) > tolerance:
            raise ValueError(
                f"TVA saisie ({tva}) trop éloignée de la TVA calculée ({computed}) : "
                f"écart maximal toléré {tolerance} €"
            )
    return ht, tva, ht + tva
