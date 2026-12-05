# Vehicle Telemetry Data Pipeline

A small, production-style AWS data pipeline: a generator simulates vehicle telemetry, S3 receives raw JSON, a Lambda validates and transforms it into PostgreSQL (with alerts), and a read-only FastAPI service exposes the results. Everything is sized for a Free Plan account and built to be deleted when finished.

```
 EC2 generator ──JSON──▶ S3 raw/YYYY/MM/DD/telemetry_HHMMSS.json
                              │ ObjectCreated (prefix raw/, suffix .json)
                              ▼
                      Lambda ETL (VPC, arm64)  ── validate · clamp · detect outliers · alerts
                              │ one transaction per file, idempotent
                              ▼
                  RDS PostgreSQL (private)  ◀── read-only ──  FastAPI on EC2 ◀── you (IP-restricted, API key)
                  vehicles · telemetry_readings · alerts
                              │
        CloudWatch: logs (7-day retention) and alarms        Terraform: infra as code
```

## Status (what is actually proven)

| Component | State |
|---|---|
| Generator (`generator/`) | TESTED (unit); run on a real EC2 instance and VERIFIED end to end |
| ETL (`etl/`) | TESTED against local PostgreSQL 16; DEPLOYED as a Lambda and VERIFIED on AWS (writes, alerts, idempotent redelivery) |
| API (`api/`) | TESTED (no-DB and real PostgreSQL); DEPLOYED on EC2 and VERIFIED over the public IP (health, 401 without key, data with key); that host has since been deleted to stop billing, so no live API is running |
| S3, VPC, RDS, IAM, log groups | DEPLOYED with `infra/manual/*.ps1` and VERIFIED from user-run CLI output |
| `generator/s3_uploader.py` | TESTED with a mocked boto3 only; not run against real S3 (the verified path uses `aws s3 cp`) |
| CloudWatch alarms | 4 alarms (ETL errors/duration, RDS CPU/free storage) created in the live account with `infra/manual/06_create_alarms.ps1`, configuration VERIFIED; a forced `set-alarm-state` test proved the state can change. No real Lambda error or CPU spike was induced, so triggering on real metrics is NOT proven. The EC2 status-check alarm exists in Terraform only |
| Terraform (`infra/terraform/`) | IMPLEMENTED and statically checked; **not** validated, planned or applied (no Terraform binary in the build sandbox) |

Test counts: 152 pass with a local PostgreSQL, 126 pass and 26 skip without one (plus 14 static Terraform checks when `python-hcl2` is installed).

## Quick start (local, no AWS)

```bash
python -m venv .venv && . .venv/bin/activate      # PowerShell: .venv\Scripts\Activate.ps1
pip install -r etl/requirements.txt -r api/requirements.txt pytest httpx python-hcl2
python generator/generator.py --batches 3 --output-dir output --seed 42
pytest -q                                          # DB-backed tests skip unless TEST_DB_* is set
```

To run the DB-backed tests, point at a **scratch** PostgreSQL that already has `etl/schema.sql` applied: `TEST_DB_HOST`, `TEST_DB_PORT`, `TEST_DB_NAME`, `TEST_DB_USER` (and `TEST_DB_PASSWORD` if needed). **Never point these at a real database:** the integration and API tests `TRUNCATE` the readings and alerts tables between tests. Only `tests/test_db_admin.py` makes its own throwaway database.

## API

`GET /health` · `GET /api/vehicles` · `GET /api/vehicles/{id}` · `GET /api/vehicles/{id}/telemetry` · `GET /api/alerts` · `GET /api/vehicles/{id}/alerts`

Paginated (`limit` 1–500, `offset`), filterable, read-only. If `API_KEY` is set, send `X-API-Key` (everything except `/health`). Details: [api/README.md](api/README.md).

## Documentation

- [docs/design.md](docs/design.md): decisions and trade-offs (read this first)
- [docs/deployment.md](docs/deployment.md): manual and Terraform deployment, verification, cleanup
- [docs/troubleshooting.md](docs/troubleshooting.md): problems actually hit, and fixes
- [generator/README.md](generator/README.md), [etl/README.md](etl/README.md), [api/README.md](api/README.md), [infra/terraform/README.md](infra/terraform/README.md)

## Cost (Sydney, verified from the AWS Price List API)

| Resource | Rate | Per day |
|---|---|---|
| RDS `db.t4g.micro`, PostgreSQL | 0.025 USD/hr | 0.60 |
| RDS 20 GB gp3 | 0.138 USD/GB-month | 0.09 |
| EC2 `t4g.micro` | 0.0106 USD/hr | 0.25 |
| Public IPv4 | 0.005 USD/hr | 0.12 |
| EBS gp3 8 GB | 0.096 USD/GB-month | 0.03 |

Running everything costs about 1.09 USD/day; Lambda, S3 and logs are cents at this scale. Delete what you are not using ([cleanup](docs/deployment.md#cleanup)). A stopped RDS instance is restarted by AWS after 7 days and still bills storage.

## Security

No secrets in Git (`.env` ignored, `.env.example` only). RDS is private; its security group admits only the Lambda and API security groups. The API host admits only your IP on port 8000, has no SSH (SSM Session Manager) and requires IMDSv2. IAM is least-privilege and scoped by prefix. Known trade-offs are listed in [docs/design.md](docs/design.md).
