terraform {
  required_version = ">= 1.13.0"
  required_providers {
    # Exactly the provider version aws-local-lab pins and locks.
    aws = { source = "hashicorp/aws", version = "5.83.1" }
  }
}
