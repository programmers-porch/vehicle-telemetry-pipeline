# Optional, billable API host. Everything here is skipped unless create_ec2 = true.
locals {
  ec2_count = var.create_ec2 ? 1 : 0
}

data "aws_ssm_parameter" "al2023_arm64" {
  count = local.ec2_count
  name  = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64"
}

data "aws_subnet" "api" {
  count             = local.ec2_count
  vpc_id            = data.aws_vpc.default.id
  availability_zone = var.ec2_az
  default_for_az    = true
}

resource "aws_security_group" "api" {
  count       = local.ec2_count
  name        = "telemetry-api-sg"
  description = "Telemetry API: 8000 from owner IP only"
  vpc_id      = data.aws_vpc.default.id

  lifecycle {
    precondition {
      condition     = var.allowed_cidr != ""
      error_message = "Set allowed_cidr (your public IP as a /32) when create_ec2 is true."
    }
  }
}

resource "aws_vpc_security_group_ingress_rule" "api_from_owner" {
  count             = local.ec2_count
  security_group_id = aws_security_group.api[0].id
  cidr_ipv4         = var.allowed_cidr
  ip_protocol       = "tcp"
  from_port         = 8000
  to_port           = 8000
  description       = "API from the owner's IP only (no SSH rule: access is via SSM Session Manager)"
}

resource "aws_vpc_security_group_egress_rule" "api_all" {
  count             = local.ec2_count
  security_group_id = aws_security_group.api[0].id
  ip_protocol       = "-1"
  cidr_ipv4         = "0.0.0.0/0"
  description       = "Outbound to RDS, SSM, S3"
}

resource "aws_vpc_security_group_ingress_rule" "rds_from_api" {
  count                        = local.ec2_count
  security_group_id            = aws_security_group.rds.id
  referenced_security_group_id = aws_security_group.api[0].id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "PostgreSQL from the API host"
}

# ---- Secrets: SSM Parameter Store (standard tier is free). Read by the instance at start-up, never written to disk. ----
resource "aws_ssm_parameter" "db_password" {
  count = local.ec2_count
  name  = "/telemetry/db_password"
  type  = "SecureString"
  value = var.db_password
}

resource "aws_ssm_parameter" "api_key" {
  count = local.ec2_count
  name  = "/telemetry/api_key"
  type  = "SecureString"
  value = var.api_key

  lifecycle {
    precondition {
      condition     = length(var.api_key) >= 24
      error_message = "Set api_key (at least 24 characters) when create_ec2 is true."
    }
  }
}

resource "aws_ssm_parameter" "db_host" {
  count = local.ec2_count
  name  = "/telemetry/db_host"
  type  = "String"
  value = aws_db_instance.this.address
}

resource "aws_ssm_parameter" "bucket" {
  count = local.ec2_count
  name  = "/telemetry/bucket"
  type  = "String"
  value = aws_s3_bucket.raw.bucket
}

# ---- Instance role: SSM Session Manager, read deploy/*, write raw/*, read /telemetry/* parameters ----
data "aws_iam_policy_document" "ec2_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "api" {
  count              = local.ec2_count
  name               = "telemetry-api-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_trust.json
}

resource "aws_iam_role_policy_attachment" "api_ssm" {
  count      = local.ec2_count
  role       = aws_iam_role.api[0].name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

data "aws_iam_policy_document" "api_access" {
  statement {
    sid       = "ReadDeployPackages"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.raw.arn}/deploy/*"]
  }
  statement {
    sid       = "GeneratorWritesRaw"
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.raw.arn}/raw/*"]
  }
  statement {
    sid       = "ReadOwnSecrets"
    actions   = ["ssm:GetParameter"]
    resources = ["arn:aws:ssm:${var.region}:${data.aws_caller_identity.current.account_id}:parameter/telemetry/*"]
  }
}

resource "aws_iam_role_policy" "api_access" {
  count  = local.ec2_count
  name   = "telemetry-api-access"
  role   = aws_iam_role.api[0].id
  policy = data.aws_iam_policy_document.api_access.json
}

resource "aws_iam_instance_profile" "api" {
  count = local.ec2_count
  name  = "telemetry-api-profile"
  role  = aws_iam_role.api[0].name
}

resource "aws_instance" "api" {
  count                       = local.ec2_count
  ami                         = data.aws_ssm_parameter.al2023_arm64[0].value
  instance_type               = "t4g.micro"
  subnet_id                   = data.aws_subnet.api[0].id
  vpc_security_group_ids      = [aws_security_group.api[0].id]
  iam_instance_profile        = aws_iam_instance_profile.api[0].name
  associate_public_ip_address = true
  user_data                   = file("${path.module}/../ec2/bootstrap.sh")
  user_data_replace_on_change = true

  metadata_options {
    http_tokens   = "required" # IMDSv2 only
    http_endpoint = "enabled"
  }

  root_block_device {
    volume_size           = 8
    volume_type           = "gp3"
    encrypted             = true
    delete_on_termination = true
  }

  tags = {
    Name = "telemetry-api"
  }

  depends_on = [
    aws_ssm_parameter.db_password,
    aws_ssm_parameter.api_key,
    aws_ssm_parameter.db_host,
    aws_ssm_parameter.bucket,
    aws_iam_role_policy.api_access,
    aws_vpc_security_group_ingress_rule.rds_from_api,
  ]
}
