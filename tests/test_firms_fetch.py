from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

from app.etl import firms_fetch


def test_fetch_requires_map_key(monkeypatch):
    monkeypatch.setattr(firms_fetch, "FIRMS_MAP_KEY", "")

    with pytest.raises(RuntimeError, match="FIRMS_MAP_KEY is required"):
        firms_fetch.run(date(2020, 1, 1), date(2020, 1, 2), ["VIIRS_SNPP_SP"])


def test_fetch_rejects_empty_date_range(monkeypatch):
    monkeypatch.setattr(firms_fetch, "FIRMS_MAP_KEY", "test-key")

    with pytest.raises(ValueError, match="exclusive --to date"):
        firms_fetch.run(date(2020, 1, 1), date(2020, 1, 1), ["VIIRS_SNPP_SP"])


def test_fetch_requires_source(monkeypatch):
    monkeypatch.setattr(firms_fetch, "FIRMS_MAP_KEY", "test-key")

    with pytest.raises(ValueError, match="at least one source"):
        firms_fetch.run(date(2020, 1, 1), date(2020, 1, 2), [])


def test_fetch_fails_when_any_window_failed():
    with pytest.raises(RuntimeError, match=r"2 window\(s\) failed"):
        firms_fetch._ensure_complete({"errors": 2})


def test_fetch_accepts_complete_run():
    firms_fetch._ensure_complete({"errors": 0})


@pytest.mark.parametrize("status", [200, 403])
def test_firms_error_does_not_expose_key(monkeypatch, status, caplog):
    key = "synthetic-secret"
    monkeypatch.setattr(firms_fetch, "FIRMS_MAP_KEY", key)
    monkeypatch.setattr(firms_fetch, "MAX_ATTEMPTS", 1)
    caplog.set_level("INFO", logger="httpx")
    transport = httpx.MockTransport(lambda req: httpx.Response(status, text=str(req.url)))
    with httpx.Client(transport=transport) as client:
        with pytest.raises((RuntimeError, ValueError)) as caught:
            body = firms_fetch._fetch_csv("test", "0,0,1,1", date(2020, 1, 1), 1, client)
            firms_fetch._parse_rows(body, "test")
    assert key not in str(caught.value)
    assert key not in caplog.text
    if status == 403:
        assert "HTTP 403" in str(caught.value)


def test_runbook_fetch_covers_last_us_night():
    runbook = Path(__file__).resolve().parents[1] / "docs/production-deploy-runbook.md"
    command = next(line for line in runbook.read_text().splitlines() if "cli fetch-firms " in line)
    start, end = [date.fromisoformat(arg) for arg in command.split() if arg[0].isdigit()]
    utc_day = date(2021, 1, 1)
    assert firms_fetch.night_date(utc_day, "0800", -90) == date(2020, 12, 31)
    assert any(
        day <= utc_day < day + timedelta(days=span)
        for day, span in firms_fetch._date_windows(start, end)
    )
