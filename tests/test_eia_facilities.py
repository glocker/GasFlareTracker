from unittest.mock import MagicMock

import pandas as pd
import pytest

from app.etl import eia_facilities as eia
from app.etl.eia_facilities import _registry_limitation_note, _registry_year


def test_registry_year_reads_eia_period_column() -> None:
    df = pd.DataFrame({"PERIOD": ["26", "26"]})

    assert _registry_year(df) == 2026


def test_registry_year_unknown_when_period_is_ambiguous() -> None:
    df = pd.DataFrame({"PERIOD": ["20", "26"]})

    assert _registry_year(df) is None


def test_registry_limitation_note_flags_mismatched_event_year() -> None:
    note = _registry_limitation_note(2026)

    assert "2026" in note
    assert "2020" in note
    assert "may be out of sync" in note


def test_load_reports_missing_facilities_and_counts_existing_on_retry(monkeypatch):
    frame = pd.DataFrame(
        {
            "CORPORATION": ["Corp", "Corp"],
            "COMPANY_NAME": ["A", "B"],
            "STATE_NAME": ["Texas", "Texas"],
            "SITE": ["One", "Two"],
        }
    )
    pool = MagicMock()
    conn = pool.connection.return_value.__enter__.return_value
    conn.execute.return_value.fetchone.side_effect = [None, (1,), None, (1, 1), None, (2,)]
    monkeypatch.setattr(pd, "read_excel", lambda *args, **kwargs: frame)
    monkeypatch.setattr(eia, "_db_pool", lambda: pool)
    monkeypatch.setattr(eia, "lookup_known_coordinates", lambda *args: None)
    monkeypatch.setattr(eia.time, "sleep", lambda _: None)
    point = eia.Geocoded(-90, 30)
    geocode = MagicMock(side_effect=[point, None, point])
    monkeypatch.setattr(eia, "_geocode", geocode)
    with pytest.raises(RuntimeError, match="skipped_facilities.*1"):
        eia.load("test.xlsx")
    assert eia.load("test.xlsx") == {
        "total_facilities": 2,
        "existing_facilities": 1,
        "inserted_facilities": 1,
        "skipped_facilities": 0,
    }
    assert geocode.call_count == 3
