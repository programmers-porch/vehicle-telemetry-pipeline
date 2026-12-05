output "bucket_name" {
  value = aws_s3_bucket.raw.bucket
}

output "rds_endpoint" {
  description = "Private endpoint (not reachable from the internet)."
  value       = aws_db_instance.this.address
}

output "etl_function" {
  value = aws_lambda_function.etl.function_name
}

output "db_admin_function" {
  value = aws_lambda_function.db_admin.function_name
}

output "api_public_ip" {
  description = "Only set when create_ec2 = true."
  value       = var.create_ec2 ? aws_instance.api[0].public_ip : null
}

output "alarm_names" {
  value = concat(
    [
      aws_cloudwatch_metric_alarm.etl_errors.alarm_name,
      aws_cloudwatch_metric_alarm.etl_duration.alarm_name,
      aws_cloudwatch_metric_alarm.rds_cpu.alarm_name,
      aws_cloudwatch_metric_alarm.rds_free_storage.alarm_name,
    ],
    aws_cloudwatch_metric_alarm.api_status_check[*].alarm_name
  )
}
