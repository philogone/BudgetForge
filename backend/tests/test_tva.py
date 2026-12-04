from decimal import Decimal

import pytest

from app.services.tva import compute_amounts, compute_vat

D = Decimal


@pytest.mark.parametrize("ht,rate,vat", [
    ("100.00", "20.00", "20.00"),
    ("100.00", "10.00", "10.00"),
    ("100.00", "5.50", "5.50"),
    ("100.00", "0.00", "0.00"),
    ("19.99", "20.00", "4.00"),    # 3.998 -> 4.00
    ("0.05", "10.00", "0.01"),     # 0.005 -> 0.01 (arrondi commercial, pas bancaire)
    ("33.33", "5.50", "1.83"),     # 1.83315
    ("1234567.89", "20.00", "246913.58"),
])
def test_compute_vat(ht, rate, vat):
    assert compute_vat(D(ht), D(rate)) == D(vat)


def test_ttc_is_ht_plus_tva_exactly():
    ht, tva, ttc = compute_amounts(D("19.99"), D("20.00"))
    assert (ht, tva, ttc) == (D("19.99"), D("4.00"), D("23.99"))


def test_no_float_drift():
    # 0.1 + 0.2 avec des floats donnerait 0.30000000000000004
    _, _, ttc = compute_amounts(D("0.10"), D("0.00"))
    _, _, ttc2 = compute_amounts(D("0.20"), D("0.00"))
    assert ttc + ttc2 == D("0.30")


def test_free_rate():
    assert compute_vat(D("200.00"), D("8.50")) == D("17.00")


def test_vat_override_within_tolerance():
    assert compute_amounts(D("100.00"), D("20.00"), D("20.01"))[1:] == (D("20.01"), D("120.01"))


def test_vat_override_out_of_tolerance_rejected():
    with pytest.raises(ValueError):
        compute_amounts(D("100.00"), D("20.00"), D("25.00"))
