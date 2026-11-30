"""Personal inflation maths: Laspeyres same-basket index from own receipts.

Base month's basket (items + quantities) is repriced in the comparison month
using that month's mean unit price per item. Items missing in either month
are excluded and reported via coverage, never imputed.
"""
from __future__ import annotations


def _mean_unit_price(items: list[dict], name: str) -> float | None:
    prices = [i["unit_price"] for i in items if i["normalized_name"] == name]
    return round(sum(prices) / len(prices), 2) if prices else None


def basket_comparison(base_items: list[dict], cmp_items: list[dict]) -> dict:
    """Compare one base month against one comparison month.

    Returns index (base = 100), rate_pct, basket size, matched count,
    coverage, and per-item price changes.
    """
    # Base basket: one entry per distinct item, qty summed.
    basket: dict[str, dict] = {}
    for it in base_items:
        e = basket.setdefault(it["normalized_name"], {"name": it["name"], "qty": 0.0})
        e["qty"] += it["qty"]
    per_item = []
    cost_base = cost_cmp = 0.0
    matched = 0
    for norm, e in basket.items():
        base_price = _mean_unit_price(base_items, norm)
        cmp_price = _mean_unit_price(cmp_items, norm)
        if base_price is None or cmp_price is None:
            continue
        matched += 1
        cost_base += base_price * e["qty"]
        cost_cmp += cmp_price * e["qty"]
        per_item.append(
            {
                "name": e["name"],
                "base_price": base_price,
                "compare_price": cmp_price,
                "change_pct": round((cmp_price / base_price - 1) * 100, 2),
            }
        )
    # shortcut: items absent in the comparison month are excluded, not
    # imputed — index is only valid when coverage is high; callers show it.
    if cost_base <= 0 or matched == 0:
        return {
            "index": None, "rate_pct": None, "basket_size": len(basket),
            "matched": 0, "coverage": 0.0, "items": [],
        }
    index = round(cost_cmp / cost_base * 100, 2)
    return {
        "index": index,
        "rate_pct": round(index - 100, 2),
        "basket_size": len(basket),
        "matched": matched,
        "coverage": round(matched / len(basket), 2),
        "items": sorted(per_item, key=lambda x: -abs(x["change_pct"])),
    }


def monthly_series(months: dict[str, list[dict]]) -> list[dict]:
    """Personal index per month, base = earliest month (index 100).
    Months with coverage < 0.5 are reported with index None, not faked."""
    ordered = sorted(months)
    if not ordered:
        return []
    base_month = ordered[0]
    out = [{"month": base_month, "index": 100.0, "coverage": 1.0, "rate_pct": 0.0}]
    for m in ordered[1:]:
        cmp = basket_comparison(months[base_month], months[m])
        out.append(
            {
                "month": m,
                "index": cmp["index"] if cmp["coverage"] >= 0.5 else None,
                "coverage": cmp["coverage"],
                "rate_pct": cmp["rate_pct"] if cmp["coverage"] >= 0.5 else None,
            }
        )
    return out
