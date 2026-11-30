"""Personal Inflation Tracker API.

Real data only: numbers come from receipts the user uploads (OCR or manual
entry) and from live BLS CPI fetches. Anything demo is labelled SAMPLE.
"""
from __future__ import annotations

import os
import re
import tempfile
from datetime import date

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import bls
import db
import inflation
import ocr
from parse import normalize_name, parse_receipt_text

DB_PATH = os.environ.get("PIT_DB", os.path.join(os.path.dirname(__file__), "data", "tracker.db"))
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

app = FastAPI(title="Personal Inflation Tracker")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173",
                   "http://localhost:5175", "http://127.0.0.1:5175"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _conn():
    return db.connect(DB_PATH)


def _check_date(value: str) -> str:
    if not DATE_RE.match(value or ""):
        raise HTTPException(400, "receipt_date must be YYYY-MM-DD")
    return value


class ManualItem(BaseModel):
    name: str = Field(min_length=2)
    qty: float = Field(gt=0)
    unit_price: float = Field(gt=0)


class ManualReceipt(BaseModel):
    store: str = ""
    receipt_date: str
    items: list[ManualItem] = Field(min_length=1)


@app.get("/api/health")
def health():
    return {"status": "ok", "ocr_available": ocr.ocr_available(), "ocr_engine": ocr.ocr_engine()}


@app.post("/api/receipts/parse")
async def parse_only(
    file: UploadFile = File(...),
):
    """OCR + parse without storing, so the user can correct items first."""
    if not ocr.ocr_available():
        raise HTTPException(
            503,
            "No OCR engine is installed on this server — "
            "use manual item entry instead (POST /api/receipts/manual)",
        )
    suffix = os.path.splitext(file.filename or "")[1].lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}:
        raise HTTPException(400, "upload an image file (png/jpg/webp/tif/bmp)")
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name
    try:
        raw_text = ocr.ocr_image(tmp_path)
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    finally:
        os.unlink(tmp_path)
    parsed = parse_receipt_text(raw_text)
    return {**parsed, "ocr_text": raw_text}


@app.post("/api/receipts/upload")
async def upload_receipt(
    file: UploadFile = File(...),
    receipt_date: str = Form(default_factory=lambda: date.today().isoformat()),
    store: str = Form(""),
):
    if not ocr.ocr_available():
        raise HTTPException(
            503,
            "No OCR engine is installed on this server — "
            "use manual item entry instead (POST /api/receipts/manual)",
        )
    _check_date(receipt_date)
    suffix = os.path.splitext(file.filename or "")[1].lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}:
        raise HTTPException(400, "upload an image file (png/jpg/webp/tif/bmp)")
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name
    try:
        raw_text = ocr.ocr_image(tmp_path)
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    finally:
        os.unlink(tmp_path)
    parsed = parse_receipt_text(raw_text)
    if not parsed["items"]:
        raise HTTPException(
            422,
            {"detail": "no priced line items found in this image",
             "unparsed": parsed["unparsed"], "ocr_text": raw_text[:2000]},
        )
    conn = _conn()
    rid = db.insert_receipt(conn, store, receipt_date, "ocr", file.filename,
                            raw_text, parsed["items"])
    receipt = db.get_receipt(conn, rid)
    receipt["parse_report"] = {
        "parsed": len(parsed["items"]),
        "unparsed": parsed["unparsed"],
        "skipped": parsed["skipped"],
    }
    return receipt


@app.post("/api/receipts/manual")
def manual_receipt(body: ManualReceipt):
    _check_date(body.receipt_date)
    items = [
        {
            "name": it.name.strip(),
            "normalized_name": normalize_name(it.name),
            "qty": it.qty,
            "unit_price": round(it.unit_price, 2),
            "total_price": round(it.qty * it.unit_price, 2),
            "confidence": "manual",
        }
        for it in body.items
    ]
    conn = _conn()
    rid = db.insert_receipt(conn, body.store, body.receipt_date, "manual", None, None, items)
    return db.get_receipt(conn, rid)


@app.get("/api/receipts")
def list_receipts():
    return db.list_receipts(_conn())


@app.get("/api/receipts/{rid}")
def get_receipt(rid: int):
    receipt = db.get_receipt(_conn(), rid)
    if not receipt:
        raise HTTPException(404, "receipt not found")
    return receipt


@app.delete("/api/receipts/{rid}")
def delete_receipt(rid: int):
    if not db.delete_receipt(_conn(), rid):
        raise HTTPException(404, "receipt not found")
    return {"deleted": rid}


@app.get("/api/inflation/personal")
def personal_inflation(base: str, compare: str):
    """Same-basket inflation between two months (YYYY-MM)."""
    for v in (base, compare):
        if not re.match(r"^\d{4}-\d{2}$", v or ""):
            raise HTTPException(400, "base/compare must be YYYY-MM")
    months = db.items_by_month(_conn())
    if base not in months or compare not in months:
        raise HTTPException(404, "no receipts in one of those months")
    result = inflation.basket_comparison(months[base], months[compare])
    return {"base": base, "compare": compare, **result}


@app.get("/api/inflation/cpi")
def cpi(start: int = 2025, end: int = 2026):
    try:
        return {"series_id": bls.SERIES_ID, **bls.get_cpi(start, end)}
    except RuntimeError as e:
        raise HTTPException(503, str(e))


@app.get("/api/inflation/compare")
def compare():
    """Personal index series vs CPI, both rebased to 100 at the earliest
    receipt month. Personal months with coverage < 0.5 are shown as null."""
    months = db.items_by_month(_conn())
    series = inflation.monthly_series(months)
    if not series:
        return {"personal": [], "cpi": [], "cpi_source": None, "cpi_fetched_at": None,
                "base_month": None, "note": "upload receipts first"}
    base_month = series[0]["month"]
    by, bm = int(base_month[:4]), int(base_month[5:7])
    try:
        cpi_data = bls.get_cpi(by, date.today().year)
        cpi_series = bls.rebase(cpi_data["series"], by, bm)
        cpi_source, fetched_at = cpi_data["source"], cpi_data["fetched_at"]
    except RuntimeError:
        cpi_series, cpi_source, fetched_at = [], "unavailable", None
    return {
        "personal": series,
        "cpi": cpi_series,
        "cpi_source": cpi_source,
        "cpi_fetched_at": fetched_at,
        "base_month": base_month,
        "note": "CPI is US CPI-U (CUUR0000SA0); personal index is from your own receipts",
    }
