# CloudWatch alarms (manual, PowerShell). Mirrors infra/terraform/monitoring.tf (without SNS notifications).
# Cost: 0.10 USD per standard alarm per month in Sydney (verified from the Price List API) => 0.40 USD/month for these 4.
# STATUS: executed by the user and configuration VERIFIED on 2026-12-05 (4 alarms; forced set-alarm-state test changed state to ALARM). Not triggered by a real metric.
# Delete path: 95_delete_alarms.ps1
$REGION = "ap-southeast-2"
$TAG = "Key=Project,Value=vehicle-telemetry"

# 1. ETL raised at least one error in 5 minutes
aws cloudwatch put-metric-alarm --region $REGION --alarm-name telemetry-etl-errors --alarm-description "ETL Lambda reported at least one error in 5 minutes" `
  --namespace AWS/Lambda --metric-name Errors --dimensions Name=FunctionName,Value=telemetry-etl --statistic Sum --period 300 --evaluation-periods 1 `
  --threshold 1 --comparison-operator GreaterThanOrEqualToThreshold --treat-missing-data notBreaching --tags $TAG

# 2. ETL ran longer than 45 s (timeout is 60 s)
aws cloudwatch put-metric-alarm --region $REGION --alarm-name telemetry-etl-duration --alarm-description "ETL Lambda ran longer than 45 s (timeout is 60 s)" `
  --namespace AWS/Lambda --metric-name Duration --dimensions Name=FunctionName,Value=telemetry-etl --statistic Maximum --period 300 --evaluation-periods 1 `
  --threshold 45000 --comparison-operator GreaterThanThreshold --treat-missing-data notBreaching --tags $TAG

# 3. RDS CPU above 80 % for 15 minutes
aws cloudwatch put-metric-alarm --region $REGION --alarm-name telemetry-rds-cpu-high --alarm-description "RDS CPU above 80 percent for 15 minutes" `
  --namespace AWS/RDS --metric-name CPUUtilization --dimensions Name=DBInstanceIdentifier,Value=telemetry-db --statistic Average --period 300 --evaluation-periods 3 `
  --threshold 80 --comparison-operator GreaterThanThreshold --treat-missing-data notBreaching --tags $TAG

# 4. RDS free storage below 2 GiB (of 20 GiB)
aws cloudwatch put-metric-alarm --region $REGION --alarm-name telemetry-rds-free-storage-low --alarm-description "RDS free storage below 2 GiB" `
  --namespace AWS/RDS --metric-name FreeStorageSpace --dimensions Name=DBInstanceIdentifier,Value=telemetry-db --statistic Minimum --period 300 --evaluation-periods 1 `
  --threshold 2147483648 --comparison-operator LessThanThreshold --treat-missing-data notBreaching --tags $TAG

# ---- Verification (read-only) ----
aws cloudwatch describe-alarms --region $REGION --alarm-name-prefix telemetry- --query "MetricAlarms[].{Name:AlarmName,State:StateValue,Metric:MetricName,Threshold:Threshold,Op:ComparisonOperator}" --output table
