variable "region" {
  description = "AWS region. The project is deployed in Sydney."
  type        = string
  default     = "ap-southeast-2"
}

variable "project" {
  description = "Value of the Project tag applied to every resource."
  type        = string
  default     = "vehicle-telemetry"
}

variable "bucket_name" {
  description = "Globally unique name for the raw telemetry bucket."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", var.bucket_name))
    error_message = "bucket_name must be a valid lowercase S3 bucket name."
  }
}

variable "db_password" {
  description = "RDS master password. Supply with TF_VAR_db_password; never put it in a .tfvars file or Git."
  type        = string
  sensitive   = true

  validation {
    condition     = length(var.db_password) >= 16
    error_message = "db_password must be at least 16 characters."
  }
}

variable "db_engine_version" {
  type    = string
  default = "16.16"
}

variable "db_skip_final_snapshot" {
  description = "Portfolio default: no final snapshot on destroy (avoids snapshot storage charges). Set false for real data."
  type        = bool
  default     = true
}

variable "lambda_zip_path" {
  description = "Path to the Lambda package built by infra/build_lambda.py."
  type        = string
  default     = "../../build/lambda.zip"
}

variable "force_destroy" {
  description = "Let `terraform destroy` empty and delete the (versioned) bucket. Convenient for a portfolio stack; leave false for real data."
  type        = bool
  default     = false
}

variable "log_retention_days" {
  type    = number
  default = 7
}

variable "create_ec2" {
  description = "Create the API instance (a billable resource, roughly 0.40 USD/day in Sydney). Off by default."
  type        = bool
  default     = false
}

variable "allowed_cidr" {
  description = "Your public IP as a /32 CIDR. The only source allowed to reach the API on port 8000. Required when create_ec2 is true."
  type        = string
  default     = ""

  validation {
    condition     = var.allowed_cidr == "" || (can(cidrhost(var.allowed_cidr, 0)) && var.allowed_cidr != "0.0.0.0/0")
    error_message = "allowed_cidr must be a valid CIDR and must not be 0.0.0.0/0."
  }
}

variable "api_key" {
  description = "Shared secret for the API's X-API-Key header. Supply with TF_VAR_api_key. Required when create_ec2 is true."
  type        = string
  default     = ""
  sensitive   = true
}

variable "ec2_az" {
  description = "Availability zone for the instance (same AZ as RDS avoids cross-AZ traffic)."
  type        = string
  default     = "ap-southeast-2c"
}

variable "alarm_email" {
  description = "Optional e-mail address for alarm notifications (creates an SNS topic; you must confirm the subscription)."
  type        = string
  default     = ""
}
