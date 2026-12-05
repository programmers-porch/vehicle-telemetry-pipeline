# Phase 9: CloudWatch alarms. Standard-resolution alarms; notifications only if alarm_email is set.
locals {
  notify       = var.alarm_email != ""
  alarm_action = local.notify ? [aws_sns_topic.alarms[0].arn] : []
}

resource "aws_sns_topic" "alarms" {
  count = local.notify ? 1 : 0
  name  = "telemetry-alarms"
}

resource "aws_sns_topic_subscription" "email" {
  count     = local.notify ? 1 : 0
  topic_arn = aws_sns_topic.alarms[0].arn
  protocol  = "email"
  endpoint  = var.alarm_email
}

# The ETL raised an error (transient DB/S3 failure that Lambda will retry, or a bug).
resource "aws_cloudwatch_metric_alarm" "etl_errors" {
  alarm_name          = "telemetry-etl-errors"
  alarm_description   = "ETL Lambda reported at least one error in 5 minutes"
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = { FunctionName = aws_lambda_function.etl.function_name }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_action
  ok_actions          = local.alarm_action
}

# Approaching the 60 s timeout (45 s = 75 %).
resource "aws_cloudwatch_metric_alarm" "etl_duration" {
  alarm_name          = "telemetry-etl-duration"
  alarm_description   = "ETL Lambda ran longer than 45 s (timeout is 60 s)"
  namespace           = "AWS/Lambda"
  metric_name         = "Duration"
  dimensions          = { FunctionName = aws_lambda_function.etl.function_name }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 45000
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_action
}

resource "aws_cloudwatch_metric_alarm" "rds_cpu" {
  alarm_name          = "telemetry-rds-cpu-high"
  alarm_description   = "RDS CPU above 80 % for 15 minutes"
  namespace           = "AWS/RDS"
  metric_name         = "CPUUtilization"
  dimensions          = { DBInstanceIdentifier = aws_db_instance.this.identifier }
  statistic           = "Average"
  period              = 300
  evaluation_periods  = 3
  threshold           = 80
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_action
}

# 2 GiB left of 20 GiB.
resource "aws_cloudwatch_metric_alarm" "rds_free_storage" {
  alarm_name          = "telemetry-rds-free-storage-low"
  alarm_description   = "RDS free storage below 2 GiB"
  namespace           = "AWS/RDS"
  metric_name         = "FreeStorageSpace"
  dimensions          = { DBInstanceIdentifier = aws_db_instance.this.identifier }
  statistic           = "Minimum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 2147483648
  comparison_operator = "LessThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_action
}

resource "aws_cloudwatch_metric_alarm" "api_status_check" {
  count               = local.ec2_count
  alarm_name          = "telemetry-api-status-check-failed"
  alarm_description   = "API host failed an EC2 status check"
  namespace           = "AWS/EC2"
  metric_name         = "StatusCheckFailed"
  dimensions          = { InstanceId = aws_instance.api[0].id }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 2
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_action
}
