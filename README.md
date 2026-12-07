# Vehicle Telemetry Data Pipeline

A small, production-style AWS data pipeline: a generator simulates vehicle telemetry, S3 receives raw JSON, a Lambda validates and transforms it into PostgreSQL (with alerts), and a read-only FastAPI service exposes the results. Everything is sized for a Free Plan account and built to be deleted when finished.

```mermaid
flowchart LR
    G["Generator<br/>EC2 or local"] -->|JSON| S3[("S3<br/>raw/YYYY/MM/DD/telemetry_HHMMSS.json")]
    S3 -->|"ObjectCreated<br/>prefix raw/, suffix .json"| L["Lambda ETL (VPC, arm64)<br/>validate, clamp, outliers, alerts"]
    L -->|"one transaction per file<br/>idempotent"| DB[("RDS PostgreSQL, private<br/>vehicles, telemetry_readings, alerts")]
    API["FastAPI on EC2<br/>read-only"] -->|read-only session| DB
    U["You<br/>one IP + API key"] --> API
    L -.->|logs, 7-day retention| CW["CloudWatch<br/>logs and alarms"]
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

Test counts: 168 pass with a local PostgreSQL; 140 pass and 28 skip without one. These include 14 static Terraform checks (need `python-hcl2`) and 2 local-demo tests. CI (`.github/workflows/ci.yml`) runs the full suite against a Postgres container; it is untested until it has run on GitHub.

## Try it locally in one command (no AWS)

```bash
docker compose up --build
```

This starts PostgreSQL, feeds generated telemetry through the real ETL code (`scripts/local_demo.py`), then serves the real API at `http://127.0.0.1:8000/docs`. `docker compose down -v` removes it. The compose file and Dockerfile are validated for syntax only; they have not been run here (no Docker daemon in the build sandbox). The demo database password is a throwaway local value, the database is not published to the host, and the API port binds to 127.0.0.1 only.

Without Docker, `python scripts/local_demo.py` does the same against any PostgreSQL named by the `DB_*` variables.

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

## Built with AI assistance

This project was built by Varad Lawate with Claude (Anthropic) as an AI pair-programmer. Most commits (74 of 79) carry a `Co-Authored-By` trailer naming Claude; the first five predate that convention. All AWS actions were run by the owner, and every claim in the status table above comes from output the owner pasted back or from tests that ran.

## Documentation

- [docs/design.md](docs/design.md): decisions and trade-offs (read this first)
- [docs/evidence.md](docs/evidence.md): what actually ran on AWS, with the logged numbers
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
