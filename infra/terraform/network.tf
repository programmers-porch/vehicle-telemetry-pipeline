# Default VPC only: no NAT Gateway, no extra subnets, no extra public IPs.
data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
}

data "aws_route_table" "main" {
  vpc_id = data.aws_vpc.default.id

  filter {
    name   = "association.main"
    values = ["true"]
  }
}

resource "aws_security_group" "lambda" {
  name        = "telemetry-lambda-sg"
  description = "Telemetry ETL Lambda (no inbound)"
  vpc_id      = data.aws_vpc.default.id
}

resource "aws_vpc_security_group_egress_rule" "lambda_all" {
  security_group_id = aws_security_group.lambda.id
  ip_protocol       = "-1"
  cidr_ipv4         = "0.0.0.0/0"
  description       = "Outbound to RDS and the S3 gateway endpoint"
}

resource "aws_security_group" "rds" {
  name        = "telemetry-rds-sg"
  description = "Telemetry RDS: 5432 from Lambda SG only"
  vpc_id      = data.aws_vpc.default.id
}

resource "aws_vpc_security_group_ingress_rule" "rds_from_lambda" {
  security_group_id            = aws_security_group.rds.id
  referenced_security_group_id = aws_security_group.lambda.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "PostgreSQL from the ETL Lambda"
}

resource "aws_db_subnet_group" "this" {
  name        = "telemetry-db-subnets"
  description = "Telemetry RDS subnets (default VPC)"
  subnet_ids  = data.aws_subnets.default.ids
}

# Free gateway endpoint: lets the VPC Lambda read S3 without a NAT Gateway.
resource "aws_vpc_endpoint" "s3" {
  vpc_id            = data.aws_vpc.default.id
  service_name      = "com.amazonaws.${var.region}.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = [data.aws_route_table.main.id]
}
