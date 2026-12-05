# Design and trade-offs

## Data flow

1. The generator writes one JSON array per batch (one reading per vehicle) to `raw/YYYY/MM/DD/telemetry_HHMMSS.json` (UTC).
2. S3 `ObjectCreated` events for `raw/*.json` invoke the ETL Lambda.
3. The ETL validates each record, clamps what is safely correctable, flags outliers, and writes readings and alerts in **one transaction per file**.
4. The API reads PostgreSQL through a read-only session.

## ETL rules

| Situation | Decision | Why |
|---|---|---|
| Missing field, wrong type, impossible value (speed < 0 or > 300, GPS outside range, RPM > 20000, temperature outside -50..250) | **Reject** the record with an error code (`MISSING_FIELD`, `INVALID_TYPE`, `INVALID_GPS`, `INVALID_SPEED`, ...) and keep going | One bad record must not lose the file |
| Fuel or battery above 100 | **Clamp** to 100 and log it | A sensor over-read, not a missing reading |
| High RPM, high temperature, high speed, low fuel/battery | **Keep** the reading and raise an alert | Outliers are the interesting data |
| Invalid GPS | Reject the reading, but raise an `INVALID_GPS` alert (not linked to a reading) | The fault itself is worth surfacing |

Alert types: `LOW_FUEL`, `LOW_BATTERY`, `HIGH_ENGINE_TEMPERATURE`, `HIGH_RPM`, `INVALID_GPS`, `OVERSPEED`; severities `INFO`, `WARNING`, `CRITICAL`. Every threshold is in `etl/config.py` and can be overridden with a `TH_<NAME>` environment variable (for example `TH_RPM_WARNING=5500`).

## Idempotency

S3 delivers events at least once, so the same file can arrive twice.

- `UNIQUE (vehicle_id, recorded_at)` plus `ON CONFLICT DO NOTHING` makes re-inserting readings harmless.
- Alerts linked to a reading are only created for newly inserted readings.
- Alerts with no reading (`INVALID_GPS`) are inserted with a `NOT EXISTS` guard. Without it, redelivery duplicated them (found by test, fixed, verified on AWS).
- Unknown but well-formed vehicle IDs (`^VH\d{3}$`) are auto-registered; malformed IDs are rejected.

## Lambda error policy

- **Permanent** problems (malformed event, invalid JSON, object missing) are logged and skipped. Retrying cannot fix them.
- **Transient** problems (S3 or database unavailable) are raised, so Lambda retries.

Each file logs a `Done s3://...: total=.. accepted=.. rejected=.. inserted=.. duplicates=.. alerts=..` line, and each invocation ends with a `Summary:` JSON line (`files_processed`, `files_failed`, `records_total`, `records_accepted`, `records_rejected`, `inserted`, `duplicates`, `alerts`).

## Network and cost decisions

- **Default VPC only; no NAT Gateway.** A NAT Gateway bills hourly and by traffic. The VPC Lambda reaches S3 through a free **gateway endpoint** and PostgreSQL inside the VPC. Consequence: the Lambda cannot call any other internet or AWS service. That is acceptable here and must be revisited if the ETL ever needs one.
- **RDS is private**, and its security group admits only the Lambda and API security groups on 5432.
- **One public IPv4** on the API host (about 0.12 USD/day), because without NAT or paid interface endpoints it is the only route to SSM and S3. The security group restricts the API port to one /32 and there is no SSH rule.
- **Region `ap-southeast-2`.** Chosen by the user for Free Plan reasons; do not change it silently.
- **Log retention is 7 days** on pre-created log groups. Lambda would otherwise create groups that never expire.
- **S3 lifecycle:** `raw/` expires after 90 days, non-current versions after 30, stale multipart uploads after 7. There is deliberately no Glacier transition: at this volume the 128 KB minimum billable size and transition fees outweigh the savings.

## Secrets: known trade-offs

- **DB password in the Lambda environment.** It is visible to anyone allowed to read the function configuration, and Terraform state also holds it. Secrets Manager would be better practice, but it adds a monthly fee and, from a VPC without NAT, needs a paid interface endpoint. Accepted for a single-owner portfolio account; use Secrets Manager with a rotation policy for anything shared.
- **API host secrets** live in SSM Parameter Store (`SecureString`, free standard tier, AWS-managed key). The instance reads them at start-up into the process environment; they are never written to disk or user-data.
- The DB password and API key were generated locally and stored only in DPAPI-encrypted files on the owner's Windows profile. They were never shown to the assistant that built this.
- **Managed VPC policy.** `AWSLambdaVPCAccessExecutionRole` grants network-interface actions on `Resource: *`. A custom policy cannot narrow this meaningfully for VPC Lambdas, so the managed policy is used. The Lambda role otherwise has only `s3:GetObject` on `raw/*`.

## IAM summary

| Role | Allowed |
|---|---|
| `telemetry-lambda-role` | AWSLambdaVPCAccessExecutionRole; `s3:GetObject` on `raw/*` |
| `telemetry-api-role` (EC2) | AmazonSSMManagedInstanceCore; `s3:GetObject` on `deploy/*`; `s3:PutObject` on `raw/*`; `ssm:GetParameter` on `/telemetry/*` |

The EC2 role has no `s3:ListBucket`. That is intentional (see troubleshooting: `s3 sync` fails by design; use `s3 cp`).

## API design

Read-only. Pagination returns `{items,total,limit,offset}`. A fresh DB connection per request, with `default_transaction_read_only` and a 10-second `statement_timeout`. Status codes: 404 for a well-formed but unknown vehicle, 422 for invalid input, 503 with a generic message for database errors (details only in logs), 401 for a missing or wrong key. The key check uses a constant-time comparison and is disabled when `API_KEY` is unset (local development); `/health` stays open for monitoring.

## Monitoring

Alarms (Terraform): ETL errors (any in 5 min), ETL duration over 45 s (timeout 60 s), RDS CPU over 80% for 15 min, RDS free storage under 2 GiB, and EC2 status check failure when the host exists. Missing data counts as not breaching. Notifications are optional (`alarm_email` creates an SNS topic). Four of them (everything except the EC2 status check) were created in the live account with `infra/manual/06_create_alarms.ps1` and their configuration verified; the full set exists in Terraform. A forced state change confirmed an alarm can enter `ALARM`; triggering on real metrics was not tested.

## Known limitations

- Single-AZ RDS and a single API host: no high availability.
- No TLS on the API (plain HTTP restricted to one IP). A real deployment needs an ALB or CloudFront with ACM, which is billable.
- No dead-letter queue for the ETL: failed events are retried by Lambda, then dropped. A DLQ or on-failure destination is the next step.
- The ETL processes one S3 object per invocation; very large files would need streaming or batching.
