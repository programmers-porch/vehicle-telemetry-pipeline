# Changelog

## 2026-12-05
- VERIFIED: 4 CloudWatch alarms created in the live account (config verified, forced state-change test passed). Real-metric triggering not tested.
- EC2 stack deleted by the user via `96_delete_ec2.ps1` (VERIFIED by read-only checks: instance terminated, no volumes, SG, role or parameters left).
- Phase 10: Terraform configuration (S3, VPC rules, private RDS, Lambdas, IAM, log groups, 5 alarms, optional EC2) with 14 static guard-rail tests; not applied or validated with the Terraform binary.
- Phase 11: README, docs/design.md, docs/deployment.md, docs/troubleshooting.md.
- VERIFIED end to end on AWS (user-run): generator on EC2 -> S3 -> ETL Lambda -> RDS -> API (readings 4 -> 19). Fixed generator launcher (`s3 cp` instead of `s3 sync`, no ListBucket in the least-privilege role).

## 2026-12-04 (session 5)
- VERIFIED end to end from EC2: generator (via SSM) -> S3 raw/ -> Lambda ETL -> private RDS -> API (readings 4 -> 19). Fixed generator upload to use `s3 cp` (role has no ListBucket by design).
- VERIFIED (user-run): EC2 t4g.micro running the API behind an IP-restricted SG; /health ok, 401 without API key, data with key (5 vehicles, 2 alerts). Added deploy packaging (`infra/build_deploy.py`), `infra/ec2/bootstrap.sh`, EC2 role script (verified) and `96_delete_ec2.ps1` (not run).
- API: added optional API-key authentication (`API_KEY` / `X-API-Key`, /health open, off when unset) with 16 new tests. Totals: 152 pass with DB, 126 pass / 26 skip without. Tested locally only.
- S3 upload VERIFIED from user-reported output: test object uploaded with `aws s3 cp`, AES256, versioned, anonymous GET returns 403.
- Added `infra/build_lambda.py` (builds Lambda zip for python3.13/arm64 incl. psycopg2); user chose build-verify-delete.
- Read-only discovery (user-run): default VPC with 3 subnets in ap-southeast-2; no stray RDS/EC2/NAT resources.
- VERIFIED idempotency on the real stack: re-uploading the same file inserted 0 rows, skipped 4 duplicates, raised no new alerts (2nd S3 version, 2nd invocation confirmed in the unfiltered log).
- VERIFIED end-to-end: S3 upload -> trigger -> ETL Lambda -> private RDS (4 readings + 2 alerts), cross-checked against the local ETL on the same input.
- `telemetry-etl` Lambda and S3 ObjectCreated trigger created; configuration VERIFIED (end-to-end write test pending).
- VERIFIED: Lambda-to-private-RDS connectivity and schema applied (db-admin init/status invoked from a real Lambda in the VPC). Added `infra/manual/04_create_lambdas.ps1`.
- Lambda `telemetry-db-admin` created and Active (VPC, arm64, python3.13); log groups with 7-day retention VERIFIED. Schema init pending.
- IAM role `telemetry-lambda-role` VERIFIED (user-run). User chose to temporarily STOP the RDS instance and resume later (resume or delete by 2026-12-10).
- Added `etl/db_admin.py` (schema init + status Lambda) with 6 tests (142 pass with DB); rebuilt Lambda zip; added IAM role and Lambda-stack delete scripts (unverified).
- RDS instance `telemetry-db` VERIFIED available (created 2026-12-04 04:14Z). Earlier note: created by the user (status creating; PostgreSQL 16.16, db.t4g.micro, private, encrypted, 20 GB gp3). Cleanup instructions recorded.
- User approved RDS creation (stage 2) with 8 binding conditions (recorded in PROJECT_STATE.md). Nothing created yet.
- Stage 1 networking VERIFIED (user-run): 2 security groups, DB subnet group, S3 gateway endpoint; no cost.
- Added manual networking create/delete scripts (`infra/manual/02_create_network.ps1`, `98_delete_network.ps1`); unverified until the user runs them.
- VERIFIED (user-run): db.t4g.micro orders PostgreSQL 16.11-16.16 with gp3 (min 20 GB) in ap-southeast-2; planned version 16.16.
- Official Sydney prices obtained via user-run Price List API (db.t4g.micro $0.025/hr, gp3 $0.138/GB-mo); plan state FREE/ACTIVE, ~$120 credit, expires <expiry date>.
- Researched RDS cost and Free Plan eligibility; official Sydney prices unavailable to the agent, user given read-only commands to get them.
- Researched Free Plan/RDS cost facts for Phase 6/7 planning (recorded in PROJECT_STATE.md); nothing created.
- Session resumed after a pause; repo intact, 116 tests pass (20 DB tests skipped; local test DB was stopped).

## 2026-11-09 (session 4, cont.)
- S3 bucket (ap-southeast-2) created by the user and VERIFIED: public access blocked, SSE-S3, versioning, 4 lifecycle rules.
- Added manual S3 setup/cleanup PowerShell scripts under `infra/manual/` (setup script has been run by the user; cleanup script not run).

## 2026-11-09 (session 4)
- Recorded AWS decisions: user runs CLI commands themselves (no secrets shared), region originally ap-south-1, per-resource billing confirmation required.
- AWS CLI 2.39.6 and identity check VERIFIED (user-reported): signed in via assumed role, not root. No AWS resources created.
- AWS Budget `telemetry-monthly-guardrail` ($10/month) created by the user and VERIFIED; a pre-existing `VehicleTelemetry-Budget` ($1) also exists.
- User reports Free Plan, $120 credit, expiry <expiry date>.
- CLI region is ap-southeast-2; user decided the project uses ap-southeast-2 (Sydney) instead of ap-south-1. Updated `.env.example` and state.

## 2026-11-08 (session 3)
- Phase 4: added FastAPI app (6 endpoints, pagination, filters, 404/422/503 handling, read-only DB sessions) and API README.
- Added 40 API tests (no-DB + real PostgreSQL); smoke-tested on a live uvicorn server. Totals: 136 pass with DB, 116 pass / 20 skip without.

## 2026-11-07 (session 2)
- Phase 2: added configurable thresholds, validator, transformer, alert generation (86 tests total without DB).
- Phase 2: added Lambda handler (event parsing, error classification, summary metrics) with fake S3/DB tests.
- Phase 3: added PostgreSQL schema and idempotent persistence layer; verified against a real local PostgreSQL 16 (96 tests pass).
- Fixed: S3 record without `eventName` was silently ignored; redelivered S3 events duplicated INVALID_GPS alerts.
- Added ETL README and requirements.

## 2026-11-07 (session 1)
- Initialised repository, `.gitignore`, `.env.example`.
- Phase 1: added telemetry generator (5 vehicles, anomaly injection, S3 key layout) and S3 uploader.
- Added 13 pytest tests for the generator and uploader (mocked boto3); all passing.
- Added `PROJECT_STATE.md` for session continuity.
