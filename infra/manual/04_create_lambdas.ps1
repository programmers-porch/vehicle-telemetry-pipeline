# Lambda stack (manual, PowerShell): log groups, db-admin function, ETL function, S3 trigger.
# STATUS (2026-12-04): log groups, telemetry-db-admin, schema init, telemetry-etl function and trigger CONFIGURATION VERIFIED by the user (end-to-end write test: see PROJECT_STATE.md).
#                      telemetry-etl function + S3 trigger: written, NOT VERIFIED until the user reports the output.
# Prerequisites in the session: $REGION, $BUCKET, $DBHOST, $DBPASS (loaded from the user's DPAPI file; NEVER typed or printed),
#                               lambda.zip in the current folder (python infra/build_lambda.py).
# Delete path: 97_delete_lambda_stack.ps1

# ---- Log groups with 7-day retention (Lambda would otherwise create groups that never expire) ----
foreach ($fn in "telemetry-db-admin", "telemetry-etl") {
    aws logs create-log-group --log-group-name "/aws/lambda/$fn" --tags Project=vehicle-telemetry --region $REGION
    aws logs put-retention-policy --log-group-name "/aws/lambda/$fn" --retention-in-days 7 --region $REGION
}

# ---- Lookups ----
$VPC = aws ec2 describe-vpcs --region $REGION --filters Name=isDefault,Values=true --query "Vpcs[0].VpcId" --output text
$LAMBDA_SG = aws ec2 describe-security-groups --region $REGION --filters Name=vpc-id,Values=$VPC Name=group-name,Values=telemetry-lambda-sg --query "SecurityGroups[0].GroupId" --output text
$SUBNET_CSV = ((aws ec2 describe-subnets --region $REGION --filters Name=vpc-id,Values=$VPC --query "Subnets[].SubnetId" --output text) -split "\s+" | Where-Object { $_ }) -join ","
$ROLE_ARN = aws iam get-role --role-name telemetry-lambda-role --query "Role.Arn" --output text
$ENVVARS = "Variables={DB_HOST=$DBHOST,DB_PORT=5432,DB_NAME=telemetry,DB_USER=telemetry_admin,DB_PASSWORD=$DBPASS,LOG_LEVEL=INFO}"

# ---- DB admin function (apply schema / status). VERIFIED. ----
aws lambda create-function --function-name telemetry-db-admin --runtime python3.13 --architectures arm64 --handler db_admin.handler --role $ROLE_ARN --zip-file fileb://lambda.zip --timeout 60 --memory-size 256 --vpc-config "SubnetIds=$SUBNET_CSV,SecurityGroupIds=$LAMBDA_SG" --environment $ENVVARS --tags Project=vehicle-telemetry --region $REGION --query "{Name:FunctionName,State:State}"
aws lambda wait function-active-v2 --function-name telemetry-db-admin --region $REGION
'{"action":"init"}' | Set-Content -Encoding ascii payload-init.json
aws lambda invoke --function-name telemetry-db-admin --payload fileb://payload-init.json --region $REGION out-init.json --query "{Status:StatusCode,Error:FunctionError}"
Get-Content out-init.json

# ---- ETL function. NOT VERIFIED. ----
aws lambda create-function --function-name telemetry-etl --runtime python3.13 --architectures arm64 --handler lambda_function.lambda_handler --role $ROLE_ARN --zip-file fileb://lambda.zip --timeout 60 --memory-size 256 --vpc-config "SubnetIds=$SUBNET_CSV,SecurityGroupIds=$LAMBDA_SG" --environment $ENVVARS --tags Project=vehicle-telemetry --region $REGION --query "{Name:FunctionName,State:State}"
aws lambda wait function-active-v2 --function-name telemetry-etl --region $REGION

# ---- S3 trigger (ObjectCreated under raw/, *.json). NOT VERIFIED. ----
$ACCOUNT = aws sts get-caller-identity --query Account --output text
aws lambda add-permission --function-name telemetry-etl --statement-id s3-invoke --action lambda:InvokeFunction --principal s3.amazonaws.com --source-arn "arn:aws:s3:::$BUCKET" --source-account $ACCOUNT --region $REGION --output off
$FN_ARN = aws lambda get-function --function-name telemetry-etl --region $REGION --query "Configuration.FunctionArn" --output text
@"
{ "LambdaFunctionConfigurations": [ { "Id": "raw-json-to-etl", "LambdaFunctionArn": "$FN_ARN", "Events": ["s3:ObjectCreated:*"],
  "Filter": { "Key": { "FilterRules": [ { "Name": "prefix", "Value": "raw/" }, { "Name": "suffix", "Value": ".json" } ] } } } ] }
"@ | Set-Content -Encoding ascii notification.json
aws s3api put-bucket-notification-configuration --bucket $BUCKET --notification-configuration file://notification.json --region $REGION
Remove-Item notification.json
