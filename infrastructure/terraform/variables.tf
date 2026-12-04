variable "region" {
  description = "AWS region for the reference stack."
  type        = string
  default     = "us-east-1"
}

variable "project" {
  type    = string
  default = "kisanvaani"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,24}$", var.project))
    error_message = "Use 2–25 lowercase characters, digits or hyphens."
  }
}

variable "environment" {
  type    = string
  default = "demo"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,14}$", var.environment))
    error_message = "Use 2–15 lowercase characters, digits or hyphens."
  }
}

variable "instance_type" {
  description = "Intel/AMD EC2 type. Allow 4 GiB RAM for first-time RAG ingestion."
  type        = string
  default     = "t3.medium"
}

variable "disk_gib" {
  type    = number
  default = 40
  validation {
    condition     = var.disk_gib >= 25
    error_message = "Reserve at least 25 GiB for containers, embeddings and volumes."
  }
}

variable "public_web_cidrs" {
  description = "IPv4 CIDRs allowed to reach an operator-configured HTTPS reverse proxy. Empty keeps public ingress closed."
  type        = set(string)
  default     = []
  validation {
    condition     = alltrue([for cidr in var.public_web_cidrs : can(cidrnetmask(cidr))])
    error_message = "Use valid IPv4 CIDR blocks."
  }
}

variable "backup_bucket_name" {
  description = "Optional globally unique S3 bucket for encrypted backups. Leave null for the base demo."
  type        = string
  default     = null
}
