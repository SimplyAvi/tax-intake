terraform {
  required_version = ">= 1.5.7"
  required_providers {
    # The provider version the lab test runs against LocalStack 4.14.0.
    aws = { source = "hashicorp/aws", version = "5.83.1" }
  }
}
