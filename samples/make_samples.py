"""Generate the two SAMPLE receipts (images + expected items JSON).

SAMPLE = demo data made up for trying the flow. Never presented as real.
Same 6-item basket in Jan and Oct 2026 so the personal-inflation maths
has a real, hand-checkable answer:
  base cost 20.68, Oct cost 22.60 -> index 109.28, rate +9.28%.
"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 60)
SMALL = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 48)

ITEMS = [
    ("MILK 1L", 1, 1.89, 2.05),
    ("BREAD 400G", 2, 1.20, 1.30),
    ("EGGS 12", 1, 3.10, 3.35),
    ("RICE BASMATI 1KG", 1, 4.75, 5.10),
    ("TOMATOES 1KG", 1, 2.05, 2.30),
    ("CHICKEN BREAST 1KG", 1, 6.49, 7.20),
]


def render(month_label, date_str, prices, out_png):
    lines = [
        "SAMPLE RECEIPT - DEMO DATA ONLY",
        "FRESH MART (SAMPLE)",
        "12 HIGH STREET",
        date_str,
        "",
    ]
    total = 0.0
    for (name, qty, _jan, _oct), price in zip(ITEMS, prices):
        line_total = round(qty * price, 2)
        total += line_total
        if qty > 1:
            lines.append(f"{qty} x {name} {line_total:.2f}")
        else:
            lines.append(f"{name} {line_total:.2f}")
    lines += ["", f"TOTAL {total:.2f}", "Thank you"]
    img = Image.new("RGB", (1520, 120 + 88 * len(lines)), "white")
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        font = SMALL if i == 0 else FONT
        d.text((60, 60 + 88 * i), line, fill="black", font=font)
    img.save(out_png)
    return round(total, 2)


def main():
    jan_prices = [it[2] for it in ITEMS]
    oct_prices = [it[3] for it in ITEMS]
    jan_total = render("JAN", "14/01/2026 10:23", jan_prices,
                       os.path.join(HERE, "sample-receipt-2026-01.png"))
    oct_total = render("OCT", "12/10/2026 18:41", oct_prices,
                       os.path.join(HERE, "sample-receipt-2026-10.png"))
    for label, date_str, prices, total in [
        ("2026-01", "2026-01-14", jan_prices, jan_total),
        ("2026-10", "2026-10-12", oct_prices, oct_total),
    ]:
        expected = [
            {"name": name, "qty": qty, "unit_price": price,
             "total_price": round(qty * price, 2)}
            for (name, qty, _j, _o), price in zip(ITEMS, prices)
        ]
        with open(os.path.join(HERE, f"sample-receipt-{label}.expected.json"), "w") as f:
            json.dump(
                {"sample": True, "receipt_date": date_str, "store": "FRESH MART (SAMPLE)",
                 "total": total, "items": expected},
                f, indent=2,
            )
    print(f"jan total {jan_total}, oct total {oct_total}")
    print(f"expected index: {oct_total / jan_total * 100:.2f}")


if __name__ == "__main__":
    main()
