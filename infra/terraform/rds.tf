resource "aws_db_instance" "this" {
  identifier = "telemetry-db"

  engine         = "postgres"
  engine_version = var.db_engine_version
  instance_class = "db.t4g.micro"

  allocated_storage = 20
  storage_type      = "gp3"
  storage_encrypted = true

  db_name  = "telemetry"
  username = "telemetry_admin"
  password = var.db_password

  db_subnet_group_name   = aws_db_subnet_group.this.name
  vpc_security_group_ids = [aws_security_group.rds.id]
  publicly_accessible    = false
  multi_az               = false

  backup_retention_period = 1
  skip_final_snapshot     = var.db_skip_final_snapshot
  deletion_protection     = false

  auto_minor_version_upgrade = true
  apply_immediately          = true
}
