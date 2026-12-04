# Lambda execution role (manual, PowerShell). IAM is free.
# STATUS: written 2026-12-04; NOT VERIFIED until the user reports the verification output.
# Least privilege: (1) AWS-managed AWSLambdaVPCAccessExecutionRole = CloudWatch Logs + network interfaces for VPC Lambdas,
#                  (2) inline policy: s3:GetObject on THIS bucket's raw/* only. No write, no list, no other buckets.
# Delete path: 97_delete_lambda_stack.ps1

$REGION = "ap-southeast-2"
$BUCKET = if ($env:S3_BUCKET_NAME) { $env:S3_BUCKET_NAME } else { $B }
Write-Host "Bucket: $BUCKET"

@"
{ "Version": "2012-10-17", "Statement": [ { "Effect": "Allow", "Principal": { "Service": "lambda.amazonaws.com" }, "Action": "sts:AssumeRole" } ] }
"@ | Set-Content -Encoding ascii trust.json
aws iam create-role --role-name telemetry-lambda-role --assume-role-policy-document file://trust.json --tags Key=Project,Value=vehicle-telemetry --query "Role.RoleName" --output text

aws iam attach-role-policy --role-name telemetry-lambda-role --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole

@"
{ "Version": "2012-10-17", "Statement": [ { "Sid": "ReadRawTelemetry", "Effect": "Allow", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::$BUCKET/raw/*" } ] }
"@ | Set-Content -Encoding ascii s3-read.json
aws iam put-role-policy --role-name telemetry-lambda-role --policy-name read-raw-telemetry --policy-document file://s3-read.json
Remove-Item trust.json, s3-read.json

# ---- Verification (read-only) ----
aws iam list-attached-role-policies --role-name telemetry-lambda-role --query "AttachedPolicies[].PolicyName" --output json
aws iam get-role-policy --role-name telemetry-lambda-role --policy-name read-raw-telemetry --query "PolicyDocument" --output json
aws iam get-role --role-name telemetry-lambda-role --query "Role.AssumeRolePolicyDocument" --output json
