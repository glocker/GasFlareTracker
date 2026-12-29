# v0.1 production deployment runbook

This runbook prepares and deploys the v0.1 historical demo on Render. It is an operator document, not user-facing product documentation.

All pipeline date ranges use an exclusive upper bound: `[FROM, TO)`. FIRMS acquisition dates are UTC. Fetch through 2021-01-01 inclusive to cover the last US night of 2020. The local night range for matching and rollups is `[2019-01-01, 2021-01-01)` and published event detection is `[2020-01-01, 2021-01-01)`.

## 1. Pre-deploy release gates

Run from a clean checkout of the exact commit that will be deployed:

```sh
python -m ruff check app tests
python -m pytest tests/test_night_date.py tests/test_event_detector.py tests/test_firms_fetch.py tests/test_eia_facilities.py tests/test_known_coordinates.py
cd frontend
npm ci
npm run typecheck
npm run test:e2e
```

Run the following from the repository root with DATABASE_URL exported for a disposable PostGIS database. Apply migrations first. Run the spatial and temporal tests on the fresh schema, then populate the test database with US facilities, nights, events and refreshed status before the API checks. Use separate processes because each TestClient closes the shared connection pool.

```sh
alembic upgrade head
python -m pytest -rs tests/test_match_detections.py tests/test_facility_status_temporal.py
# After loading test data:
python -m pytest tests/test_api_facilities.py
python -m pytest tests/test_api_events.py
python -m pytest tests/test_health.py
```

Record every result. Any failure or skipped database test blocks release.

## 2. Create the Render Blueprint

Create the services from `render.yaml`. Before continuing, verify:

- the web service and PostgreSQL database are both in Frankfurt;
- the selected PostgreSQL plan provides the persistence, backups, and retention required for the backfill;
- `DATABASE_URL` is populated from `gasflaretracker-db`;
- `PYTHON_VERSION` is `3.11.11`;
- `FIRMS_MAP_KEY` is set without exposing its value.

Do not begin the backfill until the database backup/retention policy has been reviewed. The historical backfill is reproducible, but rebuilding it consumes external API quota and operator time.

## 3. Apply and verify migrations

Open Render Shell for the web service and run:

```sh
alembic upgrade head
alembic current
```

Expected Alembic revision: `0005`.

`GET /health` only proves database connectivity. It does not prove that migrations or pipeline data are ready.

## 4. Bootstrap facilities and fetch regions

```sh
python -m app.cli load-facilities data/refcap26.xlsx
```

Require a positive total, zero skipped facilities and inserted + existing = total. On geocoding misses the command exits nonzero after committing resolved facilities. Review each skipped site, correct its coordinates and rerun the import before building regions.

```sh
python -m app.cli build-fetch-regions --clusters 15
```

Stop on any error.

`build-fetch-regions` is a pre-fetch operation. Do not rerun it after `fetch_log` rows exist: generated regions are referenced by those logs.

Facility loading may use Nominatim for facilities not covered by known coordinates. The importer identifies itself as GasFlareTracker/0.1 and waits one second between lookups.

## 5. Bootstrap the detector once

Render exposes the deployed commit as `RENDER_GIT_COMMIT`, which `bootstrap-detector` records by default:

```sh
python -m app.cli bootstrap-detector
```

Record the returned `detector_id` and commit SHA in the deployment notes. Do not rerun this command casually: `/api/events` serves the latest detector version, so a newly bootstrapped version has no events until detection is run for its ID.

## 6. Fetch the internal 2019–2020 history

```sh
python -m app.cli fetch-firms --from 2019-01-01 --to 2021-01-02
```

The command now exits nonzero if the FIRMS key is missing, no fetch regions exist, the range is invalid, or any fetch window fails. It is safe to rerun the same range: successful windows are skipped and failed windows are retried.

Do not proceed to matching or nightly rollups until `fetch-firms` exits successfully with zero failed windows.

## 7. Build facility history

```sh
python -m app.cli match-detections --from 2019-01-01 --to 2021-01-01 --force-rematch
python -m app.cli rebuild-facility-nights --from 2019-01-01 --to 2021-01-01
python -m app.cli coordinate-qa --from 2019-01-01 --to 2021-01-01
```

Review the coordinate QA report, especially facilities with no detections and dense clusters. Matching and nightly rebuild are safe to rerun for the same range.

## 8. Detect published 2020 events

Use the detector ID recorded in step 5:

```sh
python -m app.cli detect-events --from 2020-01-01 --to 2021-01-01 --detector-id DETECTOR_ID
```

Replace `DETECTOR_ID` with the numeric ID. Event detection is safe to rerun for the same detector and range; stale rows for that detector window are replaced.

## 9. Refresh map status

For the first population of the materialized view, do not use `--concurrently`:

```sh
python -m app.cli refresh-status
```

Use `python -m app.cli refresh-status --concurrently` only for subsequent refreshes after the view has been populated.

## 10. Verify data and APIs

Before public smoke testing, verify all of the following:

- Alembic is at revision `0005`;
- facility loading completed;
- FIRMS fetch completed with zero failed windows;
- `facility_night` covers 2019-01-01 through 2020-12-31;
- coordinate QA was reviewed;
- the latest detector ID is the ID used for event detection;
- that detector has 2020 event rows;
- `/api/facilities?current_date=2020-12-31&country=US` returns `data_ready: true` and non-empty `features`;
- `/api/events?date_from=2020-01-01&date_to=2020-12-31` returns `data_ready: true` and an `events` array.

Then complete `docs/release-smoke-checklist.md` against the production URL.

## 11. Record the release

Record:

- production URL;
- deployed commit SHA;
- Alembic revision;
- detector ID and detector `code_sha`;
- facility, detection, unmatched-detection, facility-night, and event counts;
- loaded coverage dates;
- coordinate QA findings and accepted limitations;
- Render database plan and backup policy;
- release smoke-check result.

Task 19 is complete only after this record exists and every required smoke check passes on the deployed URL.
