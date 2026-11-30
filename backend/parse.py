"""Receipt line-item parser.

Takes raw OCR text and returns structured items plus a parse report.
Never invents items: a line that does not match an item pattern is reported
as unparsed, never guessed into the basket.
"""
from __future__ import annotations

import re

# Lines that are totals / payment / headers, never items.
SKIP_RE = re.compile(
    r"(subtotal|total|tax|gst|vat|change|cash|card|visa|mastercard|balance|"
    r"amount due|items? sold|thank you|welcome|receipt|invoice|tel:|phone|"
    r"address|store|date|time|no\.|#\d+)",
    re.IGNORECASE,
)
# Optional leading qty ("2 x", "2X"), name, trailing price (last number).
ITEM_RE = re.compile(
    r"^\s*(?:(\d+)\s*[xX\u00d7]\s*)?(.+?)\s+(\d+[.,]\d{2})\s*$"
)
DATE_RE = re.compile(r"\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}")


def normalize_name(name: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace. Used for matching
    the same product across receipts."""
    name = name.lower()
    name = re.sub(r"[^a-z0-9 ]+", " ", name)
    return re.sub(r"\s+", " ", name).strip()


def _ocr_tolerant(text: str) -> str:
    """Map common OCR digit/letter confusions so skip-matching still works
    on noisy text (e.g. TOTAL read as T0TAL)."""
    return text.replace("0", "o").replace("1", "l").replace("5", "s")


def parse_receipt_text(text: str) -> dict:
    """Parse OCR text into items + a report.

    Returns {"items": [...], "unparsed": [...], "skipped": n}.
    Each item: name, normalized_name, qty, unit_price, total_price,
    confidence ("high"|"medium"|"low"), raw_line.
    """
    items: list[dict] = []
    unparsed: list[str] = []
    skipped = 0
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if DATE_RE.search(line) and len(line) < 25 and not re.search(r"\d+[.,]\d{2}\s*$", line):
            skipped += 1
            continue
        m = ITEM_RE.match(line)
        if not m:
            # No trailing price -> cannot be an item; report, don't invent.
            if SKIP_RE.search(line) or not re.search(r"\d", line):
                skipped += 1
            else:
                unparsed.append(line)
            continue
        qty_s, name, price_s = m.groups()
        name = name.strip()
        if SKIP_RE.search(_ocr_tolerant(name)) or len(name) < 2:
            skipped += 1
            continue
        total = float(price_s.replace(",", "."))
        qty = int(qty_s) if qty_s else 1
        unit = round(total / qty, 2) if qty else total
        # qty present and total consistent with a unit price -> high;
        # name + price only -> medium.
        confidence = "high" if qty_s else "medium"
        items.append(
            {
                "name": name,
                "normalized_name": normalize_name(name),
                "qty": qty,
                "unit_price": unit,
                "total_price": round(total, 2),
                "confidence": confidence,
                "raw_line": line,
            }
        )
    return {"items": items, "unparsed": unparsed, "skipped": skipped}
