# Terraform

Infrastructure as code for the whole pipeline: S3 bucket and trigger, private RDS PostgreSQL, the ETL and db-admin Lambdas in the default VPC, IAM roles, CloudWatch log groups and alarms, and (optionally) the API host.

**Status: IMPLEMENTED, statically checked only.** The files parse and `tests/test_terraform_static.py` asserts the security and cost decisions. They have **not** been run through `terraform validate`, `plan` or `apply`: the build sandbox could not download the Terraform binary. The AWS resources currently running in the account were created by the PowerShell scripts in `infra/manual/`, not by this code.

## What it creates (and what is billable)

| Always created | Cost |
|---|---|
| S3 bucket (private, SSE-S3, versioned, lifecycle) and `raw/*.json` trigger | cents/month |
| Security groups, DB subnet group, S3 gateway endpoint | free |
| RDS `db.t4g.micro`, 20 GB gp3, Single-AZ, private, encrypted | about 0.69 USD/day in Sydney |
| 2 Lambdas, IAM roles, log groups (7-day retention) | pay per use |
| 4 CloudWatch alarms (+ SNS topic only if `alarm_email` is set) | check current pricing |

`create_ec2 = true` additionally creates the API host (t4g.micro, public IPv4, 8 GB gp3, about 0.40 USD/day), its security group (port 8000 from `allowed_cidr` only, no SSH), IAM role and SSM parameters, plus an EC2 status-check alarm. It is **off by default**.

There is no NAT Gateway and no Elastic IP.

## Use

```powershell
python ..\build_lambda.py                      # builds ..\..\build\lambda.zip (required before plan)
cd infra\terraform
Copy-Item terraform.tfvars.example terraform.tfvars   # edit bucket_name (and create_ec2/allowed_cidr if wanted)
$env:TF_VAR_db_password = "<from your password manager>"   # never in a file
terraform init
terraform validate
terraform plan -out tfplan
terraform apply tfplan
```

Destroy when finished (RDS is created without a final snapshot by default):

```powershell
terraform destroy
```

## Coexisting with the manual stack

The resources in `infra/manual/` use the same names, so `apply` against the same account will fail with "already exists". Choose one:

1. **Recreate cleanly (recommended):** delete the manual stack first (`97_delete_lambda_stack.ps1`, RDS delete, `98_delete_network.ps1`, `96_delete_ec2.ps1`; bucket last with `99_delete_s3_bucket.ps1`), then `apply`.
2. **Adopt with `terraform import`:** import each resource, then confirm `plan` shows no changes. This is slower and error-prone for about 30 resources.

## Secrets and state

- `db_password` and `api_key` are `sensitive` variables, supplied through `TF_VAR_*`. They are never defaults and never in `.tfvars`.
- Terraform state **contains** these values in plain text (RDS password, Lambda environment, SSM parameters). State is local and gitignored (`*.tfstate`). If you move to a remote backend, use an encrypted bucket with restricted access.
- The Lambda receives the DB password through its environment: see `docs/design.md` for the trade-off against Secrets Manager.
