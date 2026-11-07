# ETL

Pipeline per record: **validate -> normalize -> detect outliers / alerts -> store**.

| File | Role |
|------|------|
| `config.py` | All thresholds. Override with `TH_<NAME>` env vars (e.g. `TH_RPM_WARNING=5500`). |
| `validator.py` | Rejects structurally broken / physically impossible records, with error codes. |
| `transformer.py` | Clamps fuel/battery to 100, rounds, parses timestamps; `process_record` runs the whole pipeline (no I/O). |
| `alerts.py` | LOW_FUEL, LOW_BATTERY, HIGH_ENGINE_TEMPERATURE, HIGH_RPM, OVERSPEED, INVALID_GPS. |
| `db.py` | PostgreSQL persistence (single transaction per file, idempotent). |
| `lambda_function.py` | S3 ObjectCreated handler. |
| `schema.sql` | Idempotent schema + seed vehicles. |

## Rules
- **Rejected** (logged with reason, never stored): missing/non-numeric fields, bad vehicle id/timestamp, negative or impossible speed, GPS out of range, negative fuel/battery, impossible temperature/RPM.
- **Modified** (logged): fuel/battery above 100 clamped to 100.
- **Kept + alerted** (outliers): high RPM, high engine temperature, overspeed, low fuel/battery.
- A rejected record with invalid GPS still raises an `INVALID_GPS` alert (stored with `reading_id = NULL`).
- Duplicate `(vehicle_id, recorded_at)` readings are skipped, so S3 event redelivery is safe.

## Error policy (Lambda)
Permanent errors (bad event, invalid JSON, missing object) are logged and skipped. Transient errors (S3/DB down) are raised so Lambda retries.

## Local database
```bash
psql -h <host> -U <user> -d <db> -f etl/schema.sql
TEST_DB_HOST=<host> TEST_DB_PORT=5432 TEST_DB_NAME=<db> TEST_DB_USER=<user> pytest   # integration tests TRUNCATE tables!
```
