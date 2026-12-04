# API

Read-only FastAPI service over the processed telemetry database.

```bash
pip install -r api/requirements.txt
cd api
export DB_HOST=... DB_PORT=5432 DB_NAME=... DB_USER=... DB_PASSWORD=...   # or load from .env
uvicorn app:app --host 127.0.0.1 --port 8000
```
Swagger UI: `http://127.0.0.1:8000/docs`

**Authentication (optional).** If the `API_KEY` environment variable is set, every `/api/*` endpoint requires a matching `X-API-Key` header (401 otherwise; compared in constant time, never logged or echoed). `/health` stays open for monitoring. If `API_KEY` is unset or empty, auth is disabled (local development). The key is a shared secret: keep it in the environment, never in Git.

```bash
export API_KEY=...   # server side
curl -H "X-API-Key: $API_KEY" http://127.0.0.1:8000/api/vehicles
```

| Endpoint | Notes |
|----------|-------|
| `GET /health` | 200 `{"status":"ok","database":"up"}`; 503 if the DB is unreachable |
| `GET /api/vehicles` | paginated list |
| `GET /api/vehicles/{vehicle_id}` | detail + `reading_count`, `alert_count`, `last_reading_at`; 404 if unknown |
| `GET /api/vehicles/{vehicle_id}/telemetry` | newest first; filters `start`, `end` (ISO-8601) |
| `GET /api/alerts` | newest first; filters `severity`, `alert_type`, `vehicle_id` |
| `GET /api/vehicles/{vehicle_id}/alerts` | filters `severity`, `alert_type` |

Lists return `{items, total, limit, offset}`; `limit` 1–500 (default 50), `offset` >= 0.

Status codes: 200 OK, 404 unknown vehicle, 422 invalid input (malformed id, bad limit/enum/date, `start` > `end`),
503 database unavailable/error (details are logged server-side, never returned).

Design notes
- Vehicle ids must match `^VH\d{3}$`; a well-formed unknown id is 404, a malformed one is 422.
- All SQL is parameterized. The API's DB session is **read-only** (`default_transaction_read_only`) with a 10 s `statement_timeout`.
- One short-lived connection per request (see `database.py`); add a pool if load requires it.
- Alerts about rejected records (e.g. `INVALID_GPS`) have `reading_id: null`.
- No authentication yet: do not expose publicly without adding it (or restricting the security group). Tracked in PROJECT_STATE.md.
