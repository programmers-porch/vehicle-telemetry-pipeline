locals {
  lambda_env = {
    DB_HOST     = aws_db_instance.this.address
    DB_PORT     = "5432"
    DB_NAME     = "telemetry"
    DB_USER     = "telemetry_admin"
    DB_PASSWORD = var.db_password # trade-off: see docs/design.md (visible to anyone who can read the function config)
    LOG_LEVEL   = "INFO"
  }
}

# Pre-created so retention applies from the first invocation (Lambda would otherwise create groups that never expire).
resource "aws_cloudwatch_log_group" "etl" {
  name              = "/aws/lambda/telemetry-etl"
  retention_in_days = var.log_retention_days
}

resource "aws_cloudwatch_log_group" "db_admin" {
  name              = "/aws/lambda/telemetry-db-admin"
  retention_in_days = var.log_retention_days
}

resource "aws_lambda_function" "etl" {
  function_name    = "telemetry-etl"
  role             = aws_iam_role.lambda.arn
  runtime          = "python3.13"
  architectures    = ["arm64"]
  handler          = "lambda_function.lambda_handler"
  filename         = var.lambda_zip_path
  source_code_hash = filebase64sha256(var.lambda_zip_path)
  timeout          = 60
  memory_size      = 256

  vpc_config {
    subnet_ids         = data.aws_subnets.default.ids
    security_group_ids = [aws_security_group.lambda.id]
  }

  environment {
    variables = local.lambda_env
  }

  depends_on = [aws_cloudwatch_log_group.etl, aws_iam_role_policy_attachment.lambda_vpc]
}

resource "aws_lambda_function" "db_admin" {
  function_name    = "telemetry-db-admin"
  role             = aws_iam_role.lambda.arn
  runtime          = "python3.13"
  architectures    = ["arm64"]
  handler          = "db_admin.handler"
  filename         = var.lambda_zip_path
  source_code_hash = filebase64sha256(var.lambda_zip_path)
  timeout          = 60
  memory_size      = 256

  vpc_config {
    subnet_ids         = data.aws_subnets.default.ids
    security_group_ids = [aws_security_group.lambda.id]
  }

  environment {
    variables = local.lambda_env
  }

  depends_on = [aws_cloudwatch_log_group.db_admin, aws_iam_role_policy_attachment.lambda_vpc]
}

resource "aws_lambda_permission" "s3_invoke" {
  statement_id   = "s3-invoke"
  action         = "lambda:InvokeFunction"
  function_name  = aws_lambda_function.etl.function_name
  principal      = "s3.amazonaws.com"
  source_arn     = aws_s3_bucket.raw.arn
  source_account = data.aws_caller_identity.current.account_id
}
