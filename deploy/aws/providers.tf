# One provider block serves both targets. With lab_endpoint set, every service
# talks to that LocalStack address with made-up credentials; with it null, the
# provider is plain AWS and uses the caller's own credentials.
provider "aws" {
  region                      = var.region
  access_key                  = local.lab ? "test" : null
  secret_key                  = local.lab ? "test" : null
  s3_use_path_style           = local.lab
  skip_credentials_validation = local.lab
  skip_metadata_api_check     = local.lab
  skip_requesting_account_id  = local.lab

  endpoints {
    ec2        = var.lab_endpoint
    iam        = var.lab_endpoint
    sts        = var.lab_endpoint
    kms        = var.lab_endpoint
    s3         = var.lab_endpoint
    cloudtrail = var.lab_endpoint
    guardduty  = var.lab_endpoint
    backup     = var.lab_endpoint
    scheduler  = var.lab_endpoint
    budgets    = var.lab_endpoint
    route53    = var.lab_endpoint
    ssm        = var.lab_endpoint
  }
}
