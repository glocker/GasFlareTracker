from psycopg.types.json import Json

from app.db import pool

# Mirrors the elevated/reduced thresholds already used by the facility_status
# view (db/schema.sql) so "spike" in flare_event lines up with "elevated" on
# the map instead of drifting apart as two independently-tuned numbers.
DEFAULT_PARAMS = {
    "spike_multiplier": 2.0,
    "reduced_multiplier": 0.5,
    "baseline_window_days": 365,
    "recent_window_days": 30,
    # With recent_window_days=30 the 365-day baseline window has 335 usable
    # nights. Requiring 300 blocks detections from thin/partial history while
    # keeping full-2019 baseline usable for January 2020 events.
    "min_baseline_nights": 300,
    # how many days above/below event must last before it stops being a
    # spike and becomes regime_up/regime_down
    "event_min_duration_days": 14,
    # Quantity of normal nights in a row required to close event - avoids
    # one noisy night splitting single event into two
    "event_close_delay_nights": 3,
}


def run(name: str = "v0.1-baseline-min-coverage", code_sha: str | None = None) -> int:
    # Caller owns pool lifecycle (see app/cli.py) - assumed already open here.
    with pool.connection() as conn:
        row = conn.execute(
            """
            INSERT INTO detector_version (name, params, code_sha)
            VALUES (%s, %s, %s)
            RETURNING id
            """,
            (name, Json(DEFAULT_PARAMS), code_sha),
        ).fetchone()
        if row is None:
            raise RuntimeError("detector_version insert did not return an id")
        return row[0]


if __name__ == "__main__":
    pool.open()
    try:
        print(f"inserted detector_version id={run()}")
    finally:
        pool.close()
