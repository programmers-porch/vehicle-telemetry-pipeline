# Deployment

The account in this project was built **manually with the AWS CLI** (PowerShell), one small batch at a time, with every command run and verified by the owner. Terraform covers the same resources as code but has not been applied. Use either path, not both at once.

Prerequisites: AWS CLI v2, PowerShell, Python 3.10+, an account on the Free Plan (or any account; costs are in the README), region `ap-southeast-2`.

## Before you start

1. Confirm identity: `aws sts get-caller-identity` (use a role or SSO user, not root).
2. Confirm plan and credit: `aws freetier get-account-plan-state`.
3. Create a budget alarm. This project used a 10 USD/month gross-usage budget with alerts at 50% and 100%.
4. Never paste passwords, keys or MFA codes into chats or Git. Generate the DB password locally and keep it in a DPAPI-encrypted file; the same for the API key.

## Path A: manual scripts (verified)

Run these from a scratch folder; each script says whether it was run and verified.

| Order | Script | Creates | Billable |
|---|---|---|---|
| 1 | `infra/manual/01_create_s3_bucket.ps1` | private, encrypted, versioned bucket with lifecycle rules | cents |
| 2 | `infra/manual/02_create_network.ps1` | Lambda and RDS security groups, DB subnet group, S3 gateway endpoint | free |
| 3 | RDS create (see below) | `telemetry-db` | yes |
| 4 | `infra/manual/03_create_iam_role.ps1` | Lambda role | free |
| 5 | `python infra/build_lambda.py` then `infra/manual/04_create_lambdas.ps1` | log groups, two Lambdas, S3 trigger | pay per use |
| 6 | `infra/manual/05_create_ec2_iam.ps1`, security group, SSM parameters, `run-instances` with `infra/ec2/bootstrap.sh` | API host | yes |
| 7 | `infra/manual/06_create_alarms.ps1` | 4 CloudWatch alarms (ETL errors/duration, RDS CPU/free storage) | 0.10 USD each per month |

**RDS** (run each as its own command; the password comes from your encrypted file, never typed or echoed): `aws rds create-db-instance` with `--db-instance-identifier telemetry-db --engine postgres --engine-version 16.16 --db-instance-class db.t4g.micro --allocated-storage 20 --storage-type gp3 --storage-encrypted --no-publicly-accessible --no-multi-az --backup-retention-period 1 --db-name telemetry --master-username telemetry_admin --db-subnet-group-name telemetry-db-subnets --vpc-security-group-ids <rds sg>`. Then `aws rds wait db-instance-available`.

**Apply the schema** from inside the VPC with the admin Lambda (no bastion needed): invoke `telemetry-db-admin` with `{"action":"init"}`, then `{"action":"status"}`.

**API host.** Build and upload the packages, then launch:

```powershell
python infra\build_deploy.py                                  # build\api.zip, build\generator.zip
aws s3 cp build\api.zip       "s3://$BUCKET/deploy/api.zip"
aws s3 cp build\generator.zip "s3://$BUCKET/deploy/generator.zip"
```

The instance runs `infra/ec2/bootstrap.sh` as user-data. It contains no secrets and no bucket name: it reads `/telemetry/bucket`, `/telemetry/db_host`, `/telemetry/db_password` and `/telemetry/api_key` from SSM Parameter Store with the instance role. Use IMDSv2 (`HttpTokens=required`), an encrypted 8 GB gp3 volume that is deleted on termination, and a security group that allows port 8000 from your /32 only.

## Path B: Terraform (not yet applied)

See [infra/terraform/README.md](../infra/terraform/README.md). It cannot coexist with the manual stack: names collide.

## Verification checklist

Each item was verified on AWS from user-run output unless noted.

| Check | Command or evidence |
|---|---|
| Bucket private, encrypted, versioned, lifecycle | `get-public-access-block`, `get-bucket-encryption`, `get-bucket-versioning`, `get-bucket-lifecycle-configuration` |
| RDS private and encrypted | `describe-db-instances`: `PubliclyAccessible=false`, `StorageEncrypted=true` |
| Lambda reaches private RDS | invoke `telemetry-db-admin` with `status` |
| End-to-end write | upload a file to `raw/`; read the unfiltered `aws logs tail /aws/lambda/telemetry-etl` summary; compare with `status` row counts |
| Idempotency | re-upload the same file: expect `inserted=0 duplicates=N alerts=0` |
| API health and auth | `GET /health` is ok; `/api/vehicles` is 401 without a key and data with it |
| Full chain | run the generator on the host, then read counts back through the API |

Not verified: Terraform plan/apply, alarms firing on real metrics (configuration and a forced state change were verified), `s3_uploader.py` against real S3.

## Cleanup

Delete in this order. All scripts require typing `DELETE`.

0. `infra/manual/95_delete_alarms.ps1`: the 4 alarms.
1. `infra/manual/96_delete_ec2.ps1`: instance, API security group (and its RDS rule), instance profile and role, `/telemetry/*` parameters.
2. `infra/manual/97_delete_lambda_stack.ps1`: S3 trigger, both Lambdas, log groups, role.
3. **RDS:** `aws rds delete-db-instance --db-instance-identifier telemetry-db --skip-final-snapshot` (or `--final-db-snapshot-identifier` to keep a snapshot; snapshots bill storage). Then `aws rds wait db-instance-deleted`.
4. `infra/manual/98_delete_network.ps1`: security groups, DB subnet group, S3 endpoint (only after RDS and Lambdas are gone).
5. `infra/manual/99_delete_s3_bucket.ps1`: empties and deletes the bucket (versioned objects included).
6. Locally: delete the DPAPI files, the `S3_BUCKET_NAME` user environment variable, and any `output` folders.

Afterwards, check Billing and Cost Explorer for leftovers, and run `aws ec2 describe-instances`, `aws rds describe-db-instances` and `aws ec2 describe-volumes` for stragglers. If you only want to pause: stopping RDS saves compute but AWS restarts it after 7 days and storage keeps billing.

Status of these scripts: `96` has been run once and completed without errors; `97`, `98` and `99` are **written but not yet run**, so treat them as unverified until you have run each once.
