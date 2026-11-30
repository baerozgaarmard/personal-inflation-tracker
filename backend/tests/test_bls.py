"""BLS response-parsing tests on the real response shape (values from a
live BLS v1 call for CUUR0000SA0, 2026-11-30)."""
from bls import parse_bls_response, rebase

BLS_FIXTURE = {
    "status": "REQUEST_SUCCEEDED",
    "responseTime": 12,
    "message": [],
    "Results": {"series": [{"seriesID": "CUUR0000SA0", "data": [
        {"year": "2026", "period": "M10", "periodName": "October",
         "latest": "true", "value": "337.511", "footnotes": [{}]},
        {"year": "2026", "period": "M09", "periodName": "September",
         "value": "336.940", "footnotes": [{}]},
        {"year": "2026", "period": "M01", "periodName": "January",
         "value": "325.252", "footnotes": [{}]},
        {"year": "2026", "period": "Q01", "periodName": "Quarter 1",
         "value": "999.0", "footnotes": [{}]},
    ]}]},
}


def test_parses_monthly_values_and_skips_quarters():
    series = parse_bls_response(BLS_FIXTURE)
    assert len(series) == 3  # quarterly row skipped
    assert series[0] == {"year": 2026, "month": 1, "value": 325.252}
    assert series[-1] == {"year": 2026, "month": 10, "value": 337.511}


def test_error_status_raises_instead_of_returning_junk():
    import pytest

    with pytest.raises(ValueError):
        parse_bls_response({"status": "REQUEST_FAILED", "message": ["bad key"]})


def test_rebase_sets_base_month_to_100():
    series = parse_bls_response(BLS_FIXTURE)
    rebased = rebase(series, 2026, 1)
    assert rebased[0] == {"month": "2026-01", "index": 100.0}
    # Oct 2026 vs Jan 2026: 337.511/325.252 = 103.77
    assert rebased[-1] == {"month": "2026-10", "index": 103.77}


def test_rebase_with_unknown_base_returns_empty():
    assert rebase(parse_bls_response(BLS_FIXTURE), 1999, 1) == []
