# Troubleshooting

Problems actually encountered while building this project, with what fixed them.

## AWS CLI and PowerShell

| Symptom | Cause | Fix |
|---|---|---|
| Inline JSON arguments fail or are mangled | PowerShell strips quotes | Write JSON to a file with a here-string and `Set-Content -Encoding ascii`, pass `file://` (or `fileb://` for binary and user-data) |
| Account IDs printed in output | Some commands echo them | Use `--output off` or a `--query` that selects only the fields you need |
| `'charmap' codec can't encode character` printing SSM command output | Windows console encoding vs a Unicode arrow in the output | `$env:PYTHONIOENCODING = "utf-8"` (or `chcp 65001`) before the command |
| A `--query` field comes back `null` | Wrong field name (`Placement.AZ`) | The field is `Placement.AvailabilityZone` |
| Resources appear in an unexpected region | CLI default differs from the project region | `aws configure get region`; this project uses `ap-southeast-2`; pass `--region` explicitly in scripts |
| `Remove-Variable` then a later command fails | Variables are per session | Reload `$REGION`, `$BUCKET`, `$IID` and friends at the start of each new window |

## Logs and Lambda

| Symptom | Cause | Fix |
|---|---|---|
| `aws logs tail --filter-pattern ...` returned nothing for a run that did happen | The filtered tail missed it | Verify with an **unfiltered** tail. Treat an empty filtered result as inconclusive, not as failure |
| S3 event without `eventName` was silently ignored | The parser tolerated the missing field | `eventName` is now required (`InvalidEventError`); test added |
| Duplicate `INVALID_GPS` alerts after redelivery | Alerts with no reading had no unique key | `NOT EXISTS` guard in the insert; verified locally and on AWS |
| Lambda zip fails to import on a laptop | The zip holds arm64 `psycopg2`, the dev machine is x86 | Expected. Test through an unpacked layout with a local psycopg2; the real check is the deployed function |
| Lambda cannot reach anything but S3 and RDS | No NAT Gateway by design | Add a VPC endpoint for the service, or accept the NAT cost |
| Re-uploading the same file inserts nothing | Idempotency working | Expected: `inserted=0 duplicates=N alerts=0` |

## RDS

| Symptom | Cause | Fix |
|---|---|---|
| Cost continues after you stopped working | RDS bills while available | Stop (restarts after 7 days, storage still bills) or delete per `deployment.md` |
| Lambda times out connecting | Wrong security group or subnets | RDS SG must admit the Lambda SG on 5432; Lambda must be in the same VPC |
| Connection refused from a laptop | RDS is private by design | Use the `telemetry-db-admin` Lambda, not a public endpoint |

## EC2 and the API

| Symptom | Cause | Fix |
|---|---|---|
| `aws s3 sync` fails with `AccessDenied ... ListObjectsV2 ... s3:ListBucket` | The role intentionally lacks ListBucket | Use `aws s3 cp --recursive` (PutObject only). Do not widen the role |
| API unreachable after it worked | Your public IP changed; the security group admits one /32 | Revoke the old rule, authorise the new IP; never open 0.0.0.0/0 |
| `401 Invalid or missing API key` | No or wrong `X-API-Key` header | Send the key from your encrypted file; `/health` needs none |
| `503 Database unavailable` | RDS stopped, SG rule removed, or wrong host | Check RDS status and the `/telemetry/db_host` parameter; details are only in the service log |
| Instance does not appear in Session Manager | Role missing the SSM policy, or no route out | Check the instance profile and that the instance has a public IP |
| Security group delete fails (`DependencyViolation`) right after termination | Instance network interface not yet released | Wait 30 seconds and rerun the delete script |
| `run-instances` fails with an invalid instance profile | IAM propagation delay | Wait about 30 seconds and retry only that command |
| After a reboot the API is down | systemd unit not enabled | `systemctl status telemetry-api`; bootstrap enables it. Re-run `infra/ec2/bootstrap.sh` if needed |

## Local development

| Symptom | Fix |
|---|---|
| `generator/` shadows the module on import | `pytest.ini` sets `pythonpath = generator etl api` |
| DB tests are skipped | Set `TEST_DB_*` to a **scratch** database (the tests truncate tables) |
| Local PostgreSQL fails to start with a stale lock | Remove `postmaster.pid` from the data directory after an unclean stop |
