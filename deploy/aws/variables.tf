variable "lab_endpoint" {
  description = "Address of a LocalStack 4.14.0 container, such as http://127.0.0.1:4577. Null means real AWS."
  type        = string
  default     = null
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "name" {
  description = "Prefix for every resource the firm owns."
  type        = string
  default     = "firm-ai"
}

variable "vpc_cidr" {
  type    = string
  default = "10.40.0.0/16"
}

variable "time_zone" {
  description = "The firm's time zone; the GPU server runs 7 AM to 7 PM on workdays in it."
  type        = string
  default     = "America/New_York"
}

variable "headplane_name" {
  description = "Headplane's HTTPS name (HEADPLANE_NAME in the gateway settings). The gateway may answer the certificate challenge for this name only. Empty means vpnadmin plus the zone."
  type        = string
  default     = ""
}

variable "dns_zone" {
  description = "Zone the firm's certificates are issued for (DNS challenge)."
  type        = string
  default     = "ai.example.com"
}

variable "budget_email" {
  description = "Where the budget alert goes."
  type        = string
  default     = "it@example.com"
}

variable "budget_limit_usd" {
  type    = number
  default = 600
}

variable "gateway_ami" {
  description = "Arm64 image for the VPN gateway. Null looks up the newest Amazon Linux 2023."
  type        = string
  default     = null
}

variable "gpu_ami" {
  description = "Image for the GPU server. Null looks up the newest Deep Learning Base GPU AMI (Ubuntu 24.04)."
  type        = string
  default     = null
}

variable "vault_lock_cooling_days" {
  description = "Days the backup vault lock can still be removed; after that it is permanent."
  type        = number
  default     = 3
}
