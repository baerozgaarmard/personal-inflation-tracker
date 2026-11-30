"""Parser tests on realistic OCR text (receipts typed as OCR would emit)."""
from parse import normalize_name, parse_receipt_text

# Fixture: a real-format grocery receipt, OCR-style (noisy caps, totals, footer).
RECEIPT_TEXT = """FRESH MART
12 HIGH STREET
14/01/2026 10:23
MILK 1L 1.89
2 x BREAD 400G 2.40
EGGS 12 3.10
RICE BASMATI 1KG 4.75
TOMATOES 1KG 2.05
Subtotal 14.19
Tax 0.00
TOTAL 14.19
Thank you
"""

RECEIPT_NOISY = """SUPERMARKET
WELCOME
CHICKEN BREAST 1KG 6.49
AMUL BUTTER 500G 5.20
LOYALTY POINTS 120
"""


def test_parses_items_with_qty_and_unit_prices():
    out = parse_receipt_text(RECEIPT_TEXT)
    by_name = {i["normalized_name"]: i for i in out["items"]}
    assert by_name["milk 1l"]["unit_price"] == 1.89
    assert by_name["milk 1l"]["qty"] == 1
    assert by_name["bread 400g"]["qty"] == 2
    assert by_name["bread 400g"]["unit_price"] == 1.20  # 2.40 / 2
    assert by_name["bread 400g"]["total_price"] == 2.40
    assert by_name["eggs 12"]["unit_price"] == 3.10
    assert by_name["rice basmati 1kg"]["total_price"] == 4.75


def test_totals_and_headers_are_not_items():
    out = parse_receipt_text(RECEIPT_TEXT)
    names = [i["normalized_name"] for i in out["items"]]
    assert not any("total" in n or "subtotal" in n for n in names)
    assert len(out["items"]) == 5


def test_lines_without_a_price_are_reported_not_invented():
    out = parse_receipt_text(RECEIPT_NOISY)
    names = [i["normalized_name"] for i in out["items"]]
    assert "loyalty points 120" not in names
    assert "LOYALTY POINTS 120" in out["unparsed"]  # raw line kept as-is
    assert len(out["items"]) == 2


def test_normalize_name_matches_same_product():
    assert normalize_name("Milk  1L!") == "milk 1l"
    assert normalize_name("BREAD 400G") == "bread 400g"


def test_ocr_misread_total_is_skipped_not_stored_as_item():
    # RapidOCR read TOTAL as T0TAL on a real sample receipt (2026-11-30).
    out = parse_receipt_text("MILK 1L 1.89\nT0TAL 20.68\n")
    assert [i["normalized_name"] for i in out["items"]] == ["milk 1l"]
    assert out["skipped"] == 1
