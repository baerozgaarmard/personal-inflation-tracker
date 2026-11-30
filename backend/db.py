"""SQLite storage (stdlib sqlite3). One file, no ORM."""
from __future__ import annotations

import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS receipts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store TEXT,
    receipt_date TEXT NOT NULL,
    source TEXT NOT NULL,
    filename TEXT,
    ocr_raw_text TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_id INTEGER NOT NULL REFERENCES receipts(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    qty REAL NOT NULL,
    unit_price REAL NOT NULL,
    total_price REAL NOT NULL,
    confidence TEXT NOT NULL
);
"""


def connect(db_path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def insert_receipt(conn, store, receipt_date, source, filename, ocr_raw_text, items):
    cur = conn.execute(
        "INSERT INTO receipts (store, receipt_date, source, filename, ocr_raw_text)"
        " VALUES (?, ?, ?, ?, ?)",
        (store, receipt_date, source, filename, ocr_raw_text),
    )
    rid = cur.lastrowid
    for it in items:
        conn.execute(
            "INSERT INTO items (receipt_id, name, normalized_name, qty,"
            " unit_price, total_price, confidence) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (rid, it["name"], it["normalized_name"], it["qty"],
             it["unit_price"], it["total_price"], it["confidence"]),
        )
    conn.commit()
    return rid


def list_receipts(conn):
    rows = conn.execute(
        "SELECT r.*, COALESCE(SUM(i.total_price), 0) AS total,"
        " COUNT(i.id) AS item_count FROM receipts r"
        " LEFT JOIN items i ON i.receipt_id = r.id"
        " GROUP BY r.id ORDER BY r.receipt_date DESC, r.id DESC"
    ).fetchall()
    return [dict(r) for r in rows]


def get_receipt(conn, rid):
    row = conn.execute("SELECT * FROM receipts WHERE id = ?", (rid,)).fetchone()
    if not row:
        return None
    items = conn.execute(
        "SELECT * FROM items WHERE receipt_id = ? ORDER BY id", (rid,)
    ).fetchall()
    d = dict(row)
    d["items"] = [dict(i) for i in items]
    return d


def delete_receipt(conn, rid):
    cur = conn.execute("DELETE FROM receipts WHERE id = ?", (rid,))
    conn.commit()
    return cur.rowcount


def items_by_month(conn):
    """All items grouped by receipt month (YYYY-MM)."""
    rows = conn.execute(
        "SELECT substr(r.receipt_date, 1, 7) AS month, i.normalized_name,"
        " i.name, i.qty, i.unit_price, i.total_price FROM items i"
        " JOIN receipts r ON r.id = i.receipt_id ORDER BY month"
    ).fetchall()
    months: dict[str, list[dict]] = {}
    for r in rows:
        months.setdefault(r["month"], []).append(dict(r))
    return months
