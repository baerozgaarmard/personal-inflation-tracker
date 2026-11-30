"""Official CPI from the BLS public API (v1, no key required for limited
queries — verified live 2026-11-30). Optional BLS_API_KEY env raises limits.

Series CUUR0000SA0 = CPI-U, all items, not seasonally adjusted, monthly.
Results are cached to disk with the fetch date; on a failed live fetch the
cache is used and labelled as cached, never presented as fresh.
"""
from __future__ import annotations

import json
import os
from datetime import date

import httpx

BLS_URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
SERIES_ID = "CUUR0000SA0"  # CPI-U, all items, NSA
CACHE_FILE = os.path.join(os.path.dirname(__file__), "data", "cpi_cache.json")


def parse_bls_response(payload: dict) -> list[dict]:
    """Extract [{year, month, value}] from a BLS v1 response. Raises
    ValueError on an error status so callers can fall back to cache."""
    if payload.get("status") != "REQUEST_SUCCEEDED":
        raise ValueError(f"BLS request failed: {payload.get('message')}")
    out = []
    for series in payload.get("Results", {}).get("series", []):
        for d in series.get("data", []):
            if not d["period"].startswith("M"):
                continue
            out.append(
                {
                    "year": int(d["year"]),
                    "month": int(d["period"][1:]),
                    "value": float(d["value"]),
                }
            )
    return sorted(out, key=lambda x: (x["year"], x["month"]))


def _client() -> httpx.Client:
    # shortcut: this VM's NO_PROXY contains bare IPv6 entries (e.g. ::1)
    # that httpx's env parsing chokes on (InvalidURL "Invalid port: ':1]'"),
    # so ignore env entirely and pass the proxy explicitly. TLS goes through
    # the egress proxy, whose CA is not in certifi's bundle — add it when
    # present, keeping the default public CAs.
    import ssl

    proxy = (
        os.environ.get("HTTPS_PROXY")
        or os.environ.get("https_proxy")
        or os.environ.get("HTTP_PROXY")
        or os.environ.get("http_proxy")
    )
    ctx = ssl.create_default_context()
    ca = "/usr/local/share/ca-certificates/hatch-egress-ca.crt"
    if os.path.exists(ca):
        ctx.load_verify_locations(ca)
    return httpx.Client(proxy=proxy or None, trust_env=False, timeout=30, verify=ctx)


def fetch_cpi(start_year: int, end_year: int, api_key: str | None = None) -> list[dict]:
    body = {"seriesid": [SERIES_ID], "startyear": str(start_year), "endyear": str(end_year)}
    if api_key:
        body["registrationkey"] = api_key
    with _client() as client:
        resp = client.post(BLS_URL, json=body)
    resp.raise_for_status()
    return parse_bls_response(resp.json())


def _read_cache() -> list[dict] | None:
    try:
        with open(CACHE_FILE) as f:
            return json.load(f)["series"]
    except (OSError, ValueError, KeyError):
        return None


def _cache_fetched_at() -> str | None:
    try:
        with open(CACHE_FILE) as f:
            return json.load(f).get("fetched_at")
    except (OSError, ValueError):
        return None


def _write_cache(series: list[dict]) -> None:
    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    with open(CACHE_FILE, "w") as f:
        json.dump(
            {"fetched_at": date.today().isoformat(), "series_id": SERIES_ID, "series": series},
            f,
        )


def get_cpi(start_year: int, end_year: int) -> dict:
    """Return {"series": [...], "source": "live"|"cache", "fetched_at": str}.
    Falls back to cache on any live failure; raises RuntimeError if neither
    live nor cache can serve the range."""
    try:
        series = fetch_cpi(start_year, end_year, os.environ.get("BLS_API_KEY"))
        _write_cache(series)
        return {"series": series, "source": "live", "fetched_at": date.today().isoformat()}
    except Exception:
        cached = _read_cache()
        if cached:
            lo = [s for s in cached if start_year <= s["year"] <= end_year]
            if lo:
                return {"series": lo, "source": "cache", "fetched_at": _cache_fetched_at()}
        raise RuntimeError("BLS fetch failed and no cached CPI series is available")


def rebase(series: list[dict], base_year: int, base_month: int) -> list[dict]:
    """Rebase a monthly CPI series to 100 at the given base month."""
    base = next((s["value"] for s in series if s["year"] == base_year and s["month"] == base_month), None)
    if base is None:
        return []
    return [
        {"month": f"{s['year']}-{s['month']:02d}", "index": round(s["value"] / base * 100, 2)}
        for s in series
    ]
