# DESTRUCTIVE: removes the S3 trigger, both Lambda functions, their log groups and the IAM role.
# STATUS: written 2026-12-04; NOT VERIFIED. Requires explicit user confirmation before running.
# Order matters: trigger first (so no new invocations), then functions, log groups, role.
# Does NOT touch the S3 bucket (99_delete_s3_bucket.ps1), the RDS instance (delete separately, with confirmation) or the networking (98_delete_network.ps1).

$REGION = "ap-southeast-2"
$BUCKET = if ($env:S3_BUCKET_NAME) { $env:S3_BUCKET_NAME } else { $B }
$answer = Read-Host "Type DELETE to remove the trigger, Lambdas, log groups and IAM role"
if ($answer -ne "DELETE") { throw "Not confirmed; nothing deleted." }

# 1. Remove ALL notification configuration on the bucket (this project's bucket only has the ETL trigger).
aws s3api put-bucket-notification-configuration --bucket $BUCKET --notification-configuration '{}' --region $REGION

# 2. Lambda functions.
foreach ($fn in "telemetry-etl", "telemetry-db-admin") {
    aws lambda delete-function --function-name $fn --region $REGION
}

# 3. Log groups.
foreach ($fn in "telemetry-etl", "telemetry-db-admin") {
    aws logs delete-log-group --log-group-name "/aws/lambda/$fn" --region $REGION
}

# 4. IAM role (detach / delete inline policy first).
aws iam detach-role-policy --role-name telemetry-lambda-role --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole
aws iam delete-role-policy --role-name telemetry-lambda-role --policy-name read-raw-telemetry
aws iam delete-role --role-name telemetry-lambda-role
