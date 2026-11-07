# Project State

## Last Updated
2026-11-07 17:50 IST

## Current Phase
Phase 1 — Local generator (code complete; moving to Phase 2)

## Overall Status
IN PROGRESS

## Completed
- [x] Repo created, git initialised (branch `main`), `.gitignore`, `.env.example`
- [x] Phase 1: `generator/generator.py` — IMPLEMENTED, TESTED (5 vehicles, random-walk state, 6 anomaly types, S3-style key layout, CLI)
- [x] Phase 1: `generator/s3_uploader.py` — IMPLEMENTED, TESTED with mocked boto3 only. NOT DEPLOYED / NOT VERIFIED against real S3.

## In Progress
- [ ] Phase 2: Local ETL (validator, transformer, alerts)

## Next Task
Phase 2 — create `etl/config.py` (alert/validation thresholds, env-overridable), then `etl/validator.py`,
`etl/transformer.py`, `etl/alerts.py`, with `tests/test_transformer.py` covering: valid telemetry, invalid speed,
invalid GPS, RPM outlier, fuel normalization, battery normalization, alert generation.
Then `etl/lambda_function.py` event parsing + `tests/test_lambda.py` (mocked S3/DB).

## Repository
Branch: `main` (local only; no GitHub remote configured yet)

## Files Created
- .gitignore, .env.example, pytest.ini
- generator/generator.py, generator/s3_uploader.py, generator/requirements.txt
- tests/test_generator.py
- PROJECT_STATE.md, CHANGELOG.md
- Empty dirs: etl/, api/, infra/, docs/

## Files Modified
- none

## Tests
Command:
`python3 -m pytest -q`

Result:
13 passed (Phase 1, generator + mocked uploader). Run 2026-11-07.
Also ran generator CLI manually; output JSON matches spec and anomalies appear as expected.

## AWS Resources
- S3: none
- Lambda: none
- RDS: none
- EC2: none
- CloudWatch: none
- IAM: none
- VPC: none

## AWS Deployment Status
Nothing deployed. Nothing created. No AWS credentials used or available.
All AWS-dependent items are BLOCKED — AWS credentials/access required (until the user provides an account/region and approves billable resources).

## Environment Variables
See `.env.example`: AWS_REGION, S3_BUCKET_NAME, GENERATOR_VEHICLE_COUNT, GENERATOR_ANOMALY_RATE,
GENERATOR_OUTPUT_DIR, DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD.
AWS_REGION in `.env.example` (ap-south-1) is only a placeholder; the user has NOT chosen a region.

## Known Problems
- boto3, fastapi, psycopg2 are not installed in this environment yet (needed from Phase 2/3/4 onward).
  Local PostgreSQL availability not yet checked.
- `generator/` directory name matches module name `generator`; `pytest.ini` `pythonpath` puts it first so imports resolve to `generator.py`.

## Decisions
- Generator is stdlib-only; boto3 imported lazily in the uploader.
- Region left unset; must be asked before any AWS work.
- Timestamps are UTC ISO-8601 with `Z`.
- Anomalies are injected after clamping so normal readings are always within valid ranges.

## Important Commands
```
python3 -m pytest -q
cd generator && python3 generator.py --batches 2 --seed 1 --output-dir output
```

## Cost/Safety Notes
No billable resources exist. Before Phase 5+ warn about costs (RDS, EC2, public IPv4, CloudWatch logs) and confirm free-tier status.

## Blockers
- AWS account/region/credentials not provided (blocks Phases 5–10 only).

## Resume Instructions
1. Read this file.
2. Inspect the repository.
3. Verify the current phase.
4. Continue from "Next Task".
