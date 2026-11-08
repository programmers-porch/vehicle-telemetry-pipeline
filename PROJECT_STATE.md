# Project State

## Last Updated
2026-11-08 08:10 IST

## Current Phase
Phases 1-4 complete locally. Phases 5-10 BLOCKED on AWS access. Phase 11 (documentation) can proceed locally.

## Overall Status
IN PROGRESS

## Completed
- [x] Repo, `.gitignore`, `.env.example`, `pytest.ini`
- [x] Phase 1: generator (`generator/generator.py`) — IMPLEMENTED, TESTED
- [x] Phase 1: `generator/s3_uploader.py` — IMPLEMENTED, TESTED with mocked boto3 only. NOT VERIFIED against real S3.
- [x] Phase 2: ETL core (`etl/config.py`, `validator.py`, `transformer.py`, `alerts.py`) — IMPLEMENTED, TESTED
- [x] Phase 2: `etl/lambda_function.py` — IMPLEMENTED, TESTED locally with fake S3 + real local PostgreSQL. NOT DEPLOYED, NOT triggered by real S3.
- [x] Phase 4: `api/` (database.py, schemas.py, models.py, app.py) - IMPLEMENTED, TESTED, VERIFIED on a real local uvicorn server against local PostgreSQL (all 6 endpoints, 404/422/503 paths). NOT deployed to EC2.
- [x] Phase 3: `etl/schema.sql` + `etl/db.py` — IMPLEMENTED, TESTED, VERIFIED against a real local PostgreSQL 16 (schema idempotent; duplicate readings skipped; transaction rollback; redelivery-safe alerts)

## In Progress
- [ ] Phase 11 (local part): README.md, docs/design.md, docs/architecture.md, docs/troubleshooting.md

## Next Task
1. ASK THE USER for AWS go-ahead: account access method (never secrets in chat), region, and approval for billable resources (see Blockers).
2. Meanwhile (local, no AWS): write README.md (all sections in the spec), docs/design.md, docs/architecture.md,
   docs/troubleshooting.md (use "Known Problems / Notes" below), and a DRAFT docs/deployment.md clearly marked UNVERIFIED.
3. Add Lambda packaging script (psycopg2 for Lambda runtime/arch) - drafted locally, not run against AWS.
4. Decide API authentication (none yet) before any public exposure.

## Repository
Branch: `main` (local only; no GitHub remote configured). 21 commits at time of writing.

## Files Created
- Root: .gitignore, .env.example, pytest.ini, PROJECT_STATE.md, CHANGELOG.md
- generator/: generator.py, s3_uploader.py, requirements.txt, README.md
- etl/: config.py, validator.py, transformer.py, alerts.py, db.py, lambda_function.py, schema.sql, requirements.txt, README.md
- api/: app.py, database.py, models.py, schemas.py, requirements.txt, README.md
- tests/: test_generator.py, test_transformer.py, test_lambda.py, test_db_integration.py, test_api.py
- Empty dirs: infra/, docs/

## Files Modified
- none outstanding (all committed)

## Tests
Command (no DB; integration tests skip):
`python3 -m pytest -q`
Result: 116 passed, 20 skipped.

Command (real local PostgreSQL):
`TEST_DB_HOST=127.0.0.1 TEST_DB_PORT=54329 TEST_DB_NAME=telemetry_test TEST_DB_USER=postgres python3 -m pytest -q`
Result: 136 passed.
All required test cases from the spec are covered (valid telemetry, invalid speed, invalid GPS, RPM outlier, fuel/battery normalization, alert generation, Lambda event parsing, API health, API vehicle endpoint, API 404).

## AWS Resources
- S3: none
- Lambda: none
- RDS: none
- EC2: none
- CloudWatch: none
- IAM: none
- VPC: none

## AWS Deployment Status
Nothing deployed or created. No AWS credentials used or available.
Phases 5–10 are BLOCKED — AWS credentials/access required (account, region, approval for billable resources).

## Environment Variables
See `.env.example`. Test-only: TEST_DB_HOST, TEST_DB_PORT, TEST_DB_NAME, TEST_DB_USER, TEST_DB_PASSWORD.
Optional: TH_<THRESHOLD_NAME> overrides (see etl/config.py), LOG_LEVEL, DB_CONNECT_TIMEOUT.
AWS_REGION in `.env.example` (ap-south-1) is only a placeholder; the user has NOT chosen a region.

## Local dev database (throwaway, NOT an AWS resource)
PostgreSQL 16 cluster at `/var/lib/postgresql/devpg-telemetry`, port 54329, listens on 127.0.0.1, trust auth, DB `telemetry_test`
(schema applied). Created because the `postgres` OS user cannot read the scratchpad path.
```
# start
su postgres -c "/usr/lib/postgresql/16/bin/pg_ctl -D /var/lib/postgresql/devpg-telemetry -o '-p 54329 -k /var/lib/postgresql/devpg-telemetry -c listen_addresses=127.0.0.1' -l /var/lib/postgresql/devpg-telemetry/log.txt -w start"
# stop
su postgres -c "/usr/lib/postgresql/16/bin/pg_ctl -D /var/lib/postgresql/devpg-telemetry stop"
# (re)apply schema
psql -h 127.0.0.1 -p 54329 -U postgres -d telemetry_test -f etl/schema.sql
```
If the environment was reset, re-create with `initdb` as above. Integration tests TRUNCATE tables — only use on this test DB.

## Known Problems / Notes
- API has NO authentication/rate limiting. Do not expose publicly until decided (restrict security group or add API key).
- API opens one DB connection per request (fine for demo scale; pool if needed).
- The throwaway local DB currently contains leftover test fixture rows (tests TRUNCATE tables); it is not real data.
- The local DB was found stopped at session start (sandbox restarts do this); restart with the commands above (remove stale postmaster.pid if needed).
- `reading_id` in `alerts` is nullable by design (INVALID_GPS alerts refer to rejected records). Document in docs/design.md.
- Alerts are created per reading; a vehicle that stays in a bad state raises a new alert each reading (no alert de-bouncing yet) — possible future improvement.
- Lambda packaging: psycopg2 must be built for the Lambda runtime/arch (see etl/requirements.txt). Not yet addressed; do in Phase 6.
- Installed in this sandbox (pip, --break-system-packages): psycopg2-binary, boto3, fastapi, uvicorn, httpx, pydantic.
  A fresh environment must `pip install -r` the requirement files.
- Fixed during development: record without `eventName` was silently ignored (now InvalidEventError); redelivered S3 events duplicated
  INVALID_GPS alerts (now idempotent). Record both in docs/troubleshooting.md in Phase 11.

## Decisions
- Reject = structurally invalid or physically impossible; clamp fuel/battery >100 (logged); outliers (RPM, temp, speed) are KEPT and alerted.
- Duplicate telemetry handled by UNIQUE (vehicle_id, recorded_at) + ON CONFLICT DO NOTHING; one transaction per S3 file.
- Permanent errors logged & skipped; transient errors raised for Lambda retry.
- Unknown but well-formed vehicle IDs (^VH\d{3}$) are auto-registered in `vehicles`.
- Region unset; ask before any AWS work.

## Important Commands
```
python3 -m pytest -q
cd generator && python3 generator.py --batches 2 --seed 1 --output-dir output
```

## Cost/Safety Notes
No billable resources exist. Before Phase 5+ confirm Free Tier status and warn about RDS, EC2, public IPv4, CloudWatch logs, Secrets Manager.

## Blockers
- AWS account/region/credentials not provided (blocks Phases 5–10 only). Phases 4 and 11 (docs) can proceed locally.

## Resume Instructions
1. Read this file.
2. Inspect the repository (`git status`, `git log --oneline`).
3. Verify the local dev DB is running (see above) and run the test commands.
4. Continue from "Next Task".
