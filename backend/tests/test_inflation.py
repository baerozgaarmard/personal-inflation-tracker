"""Inflation maths tests on a fixed basket (hand-computed expectations)."""
from inflation import basket_comparison, monthly_series

BASE = [
    {"normalized_name": "milk 1l", "name": "MILK 1L", "qty": 2, "unit_price": 1.89},
    {"normalized_name": "bread 400g", "name": "BREAD 400G", "qty": 1, "unit_price": 1.20},
    {"normalized_name": "eggs 12", "name": "EGGS 12", "qty": 1, "unit_price": 3.10},
]
# Base basket cost: 2*1.89 + 1.20 + 3.10 = 8.08
CMP = [
    {"normalized_name": "milk 1l", "name": "MILK 1L", "qty": 2, "unit_price": 2.05},
    {"normalized_name": "bread 400g", "name": "BREAD 400G", "qty": 1, "unit_price": 1.30},
    {"normalized_name": "eggs 12", "name": "EGGS 12", "qty": 1, "unit_price": 3.35},
]
# Comparison cost: 2*2.05 + 1.30 + 3.35 = 8.75 -> index 108.29, rate 8.29%


def test_same_basket_index_matches_hand_calculation():
    out = basket_comparison(BASE, CMP)
    assert out["index"] == 108.29
    assert out["rate_pct"] == 8.29
    assert out["basket_size"] == 3
    assert out["matched"] == 3
    assert out["coverage"] == 1.0
    milk = next(i for i in out["items"] if i["name"] == "MILK 1L")
    assert milk["change_pct"] == 8.47  # 2.05/1.89 - 1


def test_missing_item_is_excluded_and_coverage_reported():
    partial = [c for c in CMP if c["normalized_name"] != "eggs 12"]
    out = basket_comparison(BASE, partial)
    assert out["matched"] == 2
    assert out["coverage"] == 0.67
    # index only over matched items: (4.10+1.30)/(3.78+1.20) = 5.40/4.98 = 108.43
    assert out["index"] == 108.43


def test_no_overlap_returns_null_index_not_a_fake_number():
    out = basket_comparison(BASE, [{"normalized_name": "rice 1kg", "name": "RICE",
                                    "qty": 1, "unit_price": 4.00}])
    assert out["index"] is None
    assert out["rate_pct"] is None


def test_monthly_series_rebases_to_first_month():
    months = {"2026-01": BASE, "2026-10": CMP}
    series = monthly_series(months)
    assert series[0] == {"month": "2026-01", "index": 100.0, "coverage": 1.0, "rate_pct": 0.0}
    assert series[1]["index"] == 108.29
