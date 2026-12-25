# Plans and applies the whole stack against a mocked AWS provider, so the pieces
# LocalStack's free image answers 501 for (CloudTrail, GuardDuty, AWS Backup,
# Budgets, the default-key setting) are checked too. No AWS API is called.
mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "111122223333" }
  }
  mock_data "aws_ami" {
    defaults = { id = "ami-0123456789abcdef0" }
  }
  mock_data "aws_iam_policy_document" {
    defaults = { json = "{\"Version\":\"2012-10-17\",\"Statement\":[]}" }
  }
  mock_resource "aws_kms_key" {
    defaults = { arn = "arn:aws:kms:us-east-1:111122223333:key/11111111-2222-3333-4444-555555555555" }
  }
  mock_resource "aws_s3_bucket" {
    defaults = { arn = "arn:aws:s3:::firm-ai-logs-111122223333" }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::111122223333:role/mock" }
  }
  mock_resource "aws_instance" {
    defaults = { arn = "arn:aws:ec2:us-east-1:111122223333:instance/i-0123456789abcdef0" }
  }
}

variables {
  lab_endpoint = null
}

run "firm_stack_on_real_aws_settings" {
  command = apply

  assert {
    condition     = aws_instance.gpu.associate_public_ip_address == false
    error_message = "the GPU server must have no public address"
  }
  assert {
    condition     = aws_instance.gpu.instance_type == "g6e.xlarge" && aws_instance.gpu.subnet_id == aws_subnet.private.id
    error_message = "the GPU server is a g6e.xlarge in the private subnet"
  }
  assert {
    condition     = aws_instance.gpu.metadata_options[0].http_tokens == "required" && aws_instance.gateway.metadata_options[0].http_tokens == "required"
    error_message = "both servers must require IMDSv2"
  }
  assert {
    condition = (
      aws_instance.gpu.root_block_device[0].volume_size == 250 &&
      aws_instance.gpu.root_block_device[0].volume_type == "gp3" &&
      aws_instance.gpu.root_block_device[0].encrypted &&
      aws_instance.gpu.root_block_device[0].kms_key_id == aws_kms_key.firm.arn
    )
    error_message = "the GPU disk is 250 GB gp3 under the firm's key"
  }
  assert {
    condition     = length(aws_security_group.gpu.ingress) == 1 && alltrue([for r in aws_security_group.gpu.ingress : r.protocol == "udp"])
    error_message = "the GPU server's group must admit no TCP"
  }
  assert {
    condition     = aws_kms_key.firm.enable_key_rotation && aws_ebs_encryption_by_default.on.enabled && aws_ebs_default_kms_key.firm[0].key_arn == aws_kms_key.firm.arn
    error_message = "the key rotates and is the default for new disks"
  }
  assert {
    condition     = aws_instance.gateway.instance_type == "t4g.small" && aws_instance.gateway.source_dest_check == false
    error_message = "the gateway is a t4g.small with source/destination check off"
  }
  assert {
    condition = (
      length([for r in aws_security_group.gateway.ingress : r if contains(r.cidr_blocks, "0.0.0.0/0")]) == 2 &&
      length([for r in aws_security_group.gateway.ingress : r if contains(r.cidr_blocks, "0.0.0.0/0") && ((r.protocol == "tcp" && r.from_port == 443 && r.to_port == 443) || (r.protocol == "udp" && r.from_port == 3478 && r.to_port == 3478))]) == 2
    )
    error_message = "the internet may reach the gateway only on 443/tcp and 3478/udp"
  }
  assert {
    condition     = aws_s3_bucket_public_access_block.logs.block_public_policy && aws_s3_bucket_public_access_block.logs.restrict_public_buckets && one(aws_s3_bucket_server_side_encryption_configuration.logs.rule).apply_server_side_encryption_by_default[0].kms_master_key_id == aws_kms_key.firm.arn
    error_message = "the log bucket is private and under the firm's key"
  }
  assert {
    condition = (
      length([for s in jsondecode(aws_iam_role_policy.gpu_certificates.policy).Statement : s if contains(s.Action, "route53:ChangeResourceRecordSets")]) == 1 &&
      one([for s in jsondecode(aws_iam_role_policy.gpu_certificates.policy).Statement : s.Resource if contains(s.Action, "route53:ChangeResourceRecordSets")]) == aws_route53_zone.ai.arn
    )
    error_message = "the GPU server may change DNS records only in the firm's own zone"
  }
  assert {
    condition = (
      one([for s in jsondecode(aws_iam_role_policy.gateway_certificates.policy).Statement : s.Resource if contains(s.Action, "route53:ChangeResourceRecordSets")]) == aws_route53_zone.ai.arn &&
      one([for s in jsondecode(aws_iam_role_policy.gateway_certificates.policy).Statement : s.Condition["ForAllValues:StringEquals"]["route53:ChangeResourceRecordSetsNormalizedRecordNames"] if contains(s.Action, "route53:ChangeResourceRecordSets")]) == ["_acme-challenge.vpnadmin.ai.example.com"] &&
      one([for s in jsondecode(aws_iam_role_policy.gateway_certificates.policy).Statement : s.Condition["ForAllValues:StringEquals"]["route53:ChangeResourceRecordSetsRecordTypes"] if contains(s.Action, "route53:ChangeResourceRecordSets")]) == ["TXT"] &&
      aws_instance.gateway.metadata_options[0].http_put_response_hop_limit == 2
    )
    error_message = "the gateway may change only the certificate challenge's TXT record for Headplane's name, and its containers may reach the instance role (two hops, tokens required)"
  }
  assert {
    condition = (
      jsondecode(aws_iam_role_policy.gpu_disk_check.policy).Statement[0].Action == ["ec2:DescribeVolumes"] &&
      jsondecode(aws_iam_role_policy.gpu_disk_check.policy).Statement[0].Condition.StringEquals["aws:RequestedRegion"] == "us-east-1"
    )
    error_message = "the GPU role may only describe volumes, in the firm's region"
  }
  assert {
    condition     = aws_flow_log.vpc.traffic_type == "ALL"
    error_message = "VPC flow logs record all traffic"
  }
  assert {
    condition     = aws_cloudtrail.main[0].enable_log_file_validation
    error_message = "CloudTrail validates its log files"
  }
  assert {
    condition     = aws_guardduty_detector.main[0].enable
    error_message = "GuardDuty is on"
  }
  assert {
    condition     = aws_backup_vault_lock_configuration.main[0].min_retention_days == 35 && aws_backup_vault_lock_configuration.main[0].max_retention_days == 35
    error_message = "snapshots are kept 35 days in a locked vault"
  }
  assert {
    condition     = one(aws_backup_plan.nightly[0].rule).schedule == "cron(0 4 ? * * *)" && one(one(aws_backup_plan.nightly[0].rule).lifecycle).delete_after == 35
    error_message = "backups run nightly and are deleted after 35 days"
  }
  assert {
    condition     = aws_scheduler_schedule.start.schedule_expression == "cron(0 7 ? * MON-FRI *)" && aws_scheduler_schedule.stop.schedule_expression == "cron(0 19 ? * MON-FRI *)" && aws_scheduler_schedule.start.schedule_expression_timezone == "America/New_York" && aws_scheduler_schedule.stop.schedule_expression_timezone == "America/New_York"
    error_message = "the GPU server runs 7 AM to 7 PM on workdays in the firm's time zone"
  }
  assert {
    condition     = aws_budgets_budget.monthly[0].time_unit == "MONTHLY" && aws_budgets_budget.monthly[0].limit_amount == "600"
    error_message = "a monthly budget alert exists"
  }
  assert {
    condition     = aws_route53_zone.ai.name == "ai.example.com"
    error_message = "the DNS zone for certificates exists"
  }
}

run "lab_leaves_out_what_the_free_image_lacks" {
  command = plan

  variables {
    lab_endpoint = "http://127.0.0.1:4566"
  }

  assert {
    condition     = length(aws_cloudtrail.main) == 0 && length(aws_guardduty_detector.main) == 0 && length(aws_backup_vault.main) == 0 && length(aws_budgets_budget.monthly) == 0 && length(aws_ebs_default_kms_key.firm) == 0
    error_message = "with a lab endpoint the 501 services are left out"
  }
}
