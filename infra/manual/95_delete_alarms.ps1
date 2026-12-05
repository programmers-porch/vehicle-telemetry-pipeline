# Deletes the 4 CloudWatch alarms created by 06_create_alarms.ps1. Requires typing DELETE.
$REGION = "ap-southeast-2"
if ((Read-Host "Type DELETE to remove the telemetry alarms") -ne "DELETE") { Write-Host "Cancelled."; return }
aws cloudwatch delete-alarms --region $REGION --alarm-names telemetry-etl-errors telemetry-etl-duration telemetry-rds-cpu-high telemetry-rds-free-storage-low
aws cloudwatch describe-alarms --region $REGION --alarm-name-prefix telemetry- --query "MetricAlarms[].AlarmName" --output json
