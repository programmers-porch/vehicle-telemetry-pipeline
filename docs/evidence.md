# Evidence: what actually ran on AWS

Everything below comes from output the owner ran in their own PowerShell session against a real AWS account (region `ap-southeast-2`) and pasted back, on 2026-12-04 and 2026-12-05. Account ID, endpoints and resource IDs were never recorded. Nothing here was produced by the build sandbox.

## Summary of claims

| Claim | Evidence | Verified |
|---|---|---|
| S3 upload triggers the ETL Lambda | Five ETL invocations in CloudWatch Logs, below | 2026-12-04, re-read 2026-12-05 |
| ETL rejects bad records and keeps the rest | First run: 5 records, 4 accepted, 1 rejected | 2026-12-04 |
| Redelivery is idempotent | Same file again: `inserted 0, duplicates 4, alerts 0` | 2026-12-04 |
| Generator on EC2 feeds the pipeline | 3 files from the instance, 15 readings stored | 2026-12-04 |
| API on EC2 reads the data | `/health` ok with database up; `/api/vehicles` total 5; `/api/alerts` total 2 | 2026-12-04 |
| API key is enforced | `/api/vehicles` returned 401 without the key and data with it | 2026-12-04 |
| RDS is private and encrypted | Configuration below | 2026-12-05 |
| EC2 stack fully removed | Instance terminated; no volumes, security group, role or parameters left | 2026-12-05 |
| Alarms exist and are healthy | Four alarms, all `OK` | 2026-12-05 |

## ETL invocations (CloudWatch Logs, `Summary:` lines)

| Time (UTC) | What was uploaded | Records | Accepted | Rejected | Inserted | Duplicates | Alerts |
|---|---|---|---|---|---|---|---|
| 2026-12-04 09:04 | first test file | 5 | 4 | 1 | 4 | 0 | 2 |
| 2026-12-04 09:21 | the same file again | 5 | 4 | 1 | 0 | 4 | 0 |
| 2026-12-04 15:19 | generator file 1 (EC2) | 5 | 5 | 0 | 5 | 0 | 0 |
| 2026-12-04 15:19 | generator file 2 (EC2) | 5 | 5 | 0 | 5 | 0 | 0 |
| 2026-12-04 15:19 | generator file 3 (EC2) | 5 | 5 | 0 | 5 | 0 | 0 |

Alerts stayed at 2 after the last three files because all 15 readings passed every alert threshold. The generator injects anomalies at random (8% by default), and a batch of 15 with none has about a 29% chance.

## Database state (admin Lambda `status`, 2026-12-05)

- PostgreSQL 16.16 on aarch64, database `telemetry`.
- Rows: 5 vehicles, 19 telemetry readings (4 + 15), 2 alerts.
- Alerts by type: 1 `HIGH_RPM` (CRITICAL), 1 `INVALID_GPS` (WARNING).
- Latest reading: 2026-12-04T15:21:13Z.

## RDS configuration (2026-12-05)

| Setting | Value |
|---|---|
| Status | available |
| Class | db.t4g.micro |
| Engine | PostgreSQL 16.16 |
| Publicly accessible | **false** |
| Storage encrypted | **true** |
| Storage | 20 GB gp3 |
| Multi-AZ | false |
| Backup retention | 1 day |

## Lambdas, trigger and bucket (2026-12-05)

- `telemetry-etl` and `telemetry-db-admin`: python3.13, arm64, 256 MB, 60 s timeout, inside the VPC, state Active.
- S3 notification `raw-json-to-etl`: `s3:ObjectCreated:*`, prefix `raw/`, suffix `.json`.
- Bucket public-access block: all four settings true.
- Stored under `raw/`: 5 objects, 6,524 bytes.

## Alarms (2026-12-05)

| Alarm | State |
|---|---|
| telemetry-etl-errors | OK |
| telemetry-etl-duration | OK |
| telemetry-rds-cpu-high | OK |
| telemetry-rds-free-storage-low | OK |

An earlier forced `set-alarm-state` test moved `telemetry-etl-errors` to `ALARM`; it has since returned to `OK`.

## Cost observed

Prices come from the AWS Price List API for Sydney: EC2 `t4g.micro` 0.0106 USD/hr, public IPv4 0.005 USD/hr, gp3 0.096 USD/GB-month, RDS `db.t4g.micro` 0.025 USD/hr plus 0.138 USD/GB-month storage, standard alarm 0.10 USD/month. The EC2 host ran about 16 hours, roughly 0.27 USD. All usage was drawn from Free Plan credit.

## Not proven

- Terraform has never been validated, planned or applied.
- No alarm has fired on a real metric; only a forced state change was tested.
- `generator/s3_uploader.py` was never run against real S3 (the verified path uses `aws s3 cp`).
- The CI workflow and the Docker Compose demo have not been run.
- The API was verified only while the EC2 host existed; no API is running now.
