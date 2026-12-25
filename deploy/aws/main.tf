locals {
  lab = var.lab_endpoint != null

  # The free LocalStack image is missing these services; the lab leaves them out
  # and tests/ checks them against a mocked provider instead.
  real_only = local.lab ? 0 : 1

  # LocalStack's stock image id; on real AWS the images are looked up below.
  lab_ami     = "ami-1e749f67"
  gateway_ami = coalesce(var.gateway_ami, local.lab ? local.lab_ami : data.aws_ami.gateway[0].id)
  gpu_ami     = coalesce(var.gpu_ami, local.lab ? local.lab_ami : data.aws_ami.gpu[0].id)
}

data "aws_caller_identity" "me" {}

data "aws_ami" "gateway" {
  count       = local.real_only
  most_recent = true
  owners      = ["amazon"]
  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-arm64"]
  }
}

data "aws_ami" "gpu" {
  count       = local.real_only
  most_recent = true
  owners      = ["amazon"]
  filter {
    name   = "name"
    values = ["Deep Learning Base OSS Nvidia Driver GPU AMI (Ubuntu 24.04) *"]
  }
}

# ---------- the firm's key and default disk encryption
data "aws_iam_policy_document" "key" {
  statement {
    sid       = "AccountOwnsTheKey"
    actions   = ["kms:*"]
    resources = ["*"]
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${data.aws_caller_identity.me.account_id}:root"]
    }
  }
  statement {
    sid       = "TrailWritesEncrypted"
    actions   = ["kms:GenerateDataKey*"]
    resources = ["*"]
    principals {
      type        = "Service"
      identifiers = ["cloudtrail.amazonaws.com"]
    }
    condition {
      test     = "StringLike"
      variable = "kms:EncryptionContext:aws:cloudtrail:arn"
      values   = ["arn:aws:cloudtrail:*:${data.aws_caller_identity.me.account_id}:trail/*"]
    }
  }
  # DescribeKey requests carry no encryption context, so it cannot sit under the condition above.
  statement {
    sid       = "TrailDescribesKey"
    actions   = ["kms:DescribeKey"]
    resources = ["*"]
    principals {
      type        = "Service"
      identifiers = ["cloudtrail.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.me.account_id]
    }
  }
  statement {
    sid       = "FlowLogsWriteEncrypted"
    actions   = ["kms:GenerateDataKey*", "kms:DescribeKey"]
    resources = ["*"]
    principals {
      type        = "Service"
      identifiers = ["delivery.logs.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.me.account_id]
    }
  }
}

resource "aws_kms_key" "firm" {
  description         = "${var.name} disks, snapshots and logs"
  enable_key_rotation = true
  policy              = data.aws_iam_policy_document.key.json
}

resource "aws_kms_alias" "firm" {
  name          = "alias/${var.name}"
  target_key_id = aws_kms_key.firm.key_id
}

resource "aws_ebs_encryption_by_default" "on" {
  enabled = true
}

resource "aws_ebs_default_kms_key" "firm" {
  count   = local.real_only
  key_arn = aws_kms_key.firm.arn
}

# ---------- network: one VPC, a public and a private subnet
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = var.name }
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, 0)
  availability_zone       = "${var.region}a"
  map_public_ip_on_launch = false
  tags                    = { Name = "${var.name}-public" }
}

resource "aws_subnet" "private" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, 1)
  availability_zone       = "${var.region}a"
  map_public_ip_on_launch = false
  tags                    = { Name = "${var.name}-private" }
}

resource "aws_internet_gateway" "igw" {
  vpc_id = aws_vpc.main.id
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.igw.id
  }
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

# The private subnet's only way out is through the gateway instance (its NAT).
resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id
  route {
    cidr_block           = "0.0.0.0/0"
    network_interface_id = aws_instance.gateway.primary_network_interface_id
  }
}

resource "aws_route_table_association" "private" {
  subnet_id      = aws_subnet.private.id
  route_table_id = aws_route_table.private.id
}

resource "aws_security_group" "gateway" {
  name        = "${var.name}-gateway"
  description = "VPN gateway: HTTPS and STUN from the internet, NAT for the private subnet"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "Headscale sign-in and relay"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress {
    description = "STUN for the relay"
    from_port   = 3478
    to_port     = 3478
    protocol    = "udp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress {
    description = "NAT for the private subnet"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = [aws_subnet.private.cidr_block]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# Staff reach the GPU server through the VPN client it runs itself, so the
# only thing allowed in is the VPN's UDP, from the gateway's subnet. No TCP rule.
resource "aws_security_group" "gpu" {
  name        = "${var.name}-gpu"
  description = "GPU server: VPN UDP from the gateway subnet, nothing over TCP"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "VPN tunnel from the gateway subnet"
    from_port   = 41641
    to_port     = 41641
    protocol    = "udp"
    cidr_blocks = [aws_subnet.public.cidr_block]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# ---------- instance roles: Session Manager for both, the disk check for the GPU server
data "aws_iam_policy_document" "ec2_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "gpu" {
  name               = "${var.name}-gpu"
  assume_role_policy = data.aws_iam_policy_document.ec2_trust.json
}

resource "aws_iam_role_policy_attachment" "gpu_ssm" {
  role       = aws_iam_role.gpu.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# The app's disk check asks EC2 whether its own volume is encrypted. EC2 offers no
# resource-level scope for DescribeVolumes, so the tightest grant is this one action,
# in this region only.
resource "aws_iam_role_policy" "gpu_disk_check" {
  name = "disk-check"
  role = aws_iam_role.gpu.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = ["ec2:DescribeVolumes"]
      Resource  = "*"
      Condition = { StringEquals = { "aws:RequestedRegion" = var.region } }
    }]
  })
}

# Certificates are issued by a DNS challenge in the firm's own zone, so the
# server may change records in that zone and nowhere else.
resource "aws_iam_role_policy" "gpu_certificates" {
  name = "certificate-dns-challenge"
  role = aws_iam_role.gpu.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["route53:ChangeResourceRecordSets", "route53:ListResourceRecordSets"], Resource = aws_route53_zone.ai.arn },
      { Effect = "Allow", Action = ["route53:GetChange"], Resource = "arn:aws:route53:::change/*" },
      { Effect = "Allow", Action = ["route53:ListHostedZonesByName"], Resource = "*" },
    ]
  })
}

resource "aws_iam_instance_profile" "gpu" {
  name = "${var.name}-gpu"
  role = aws_iam_role.gpu.name
}

resource "aws_iam_role" "gateway" {
  name               = "${var.name}-gateway"
  assume_role_policy = data.aws_iam_policy_document.ec2_trust.json
}

resource "aws_iam_role_policy_attachment" "gateway_ssm" {
  role       = aws_iam_role.gateway.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# Headplane's HTTPS name lives in the firm's zone too, and the gateway's Caddy answers the
# certificate challenge for that name. Containers on the gateway can reach this role (hop limit 2),
# so it may only add and remove the challenge's TXT record for that one name, not change any
# other record in the zone.
locals {
  headplane_name = lower(coalesce(var.headplane_name, "vpnadmin.${var.dns_zone}"))
}

resource "aws_iam_role_policy" "gateway_certificates" {
  name = "certificate-dns-challenge"
  role = aws_iam_role.gateway.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["route53:ChangeResourceRecordSets"]
        Resource = aws_route53_zone.ai.arn
        Condition = {
          "ForAllValues:StringEquals" = {
            "route53:ChangeResourceRecordSetsNormalizedRecordNames" = ["_acme-challenge.${local.headplane_name}"]
            "route53:ChangeResourceRecordSetsRecordTypes"           = ["TXT"]
            "route53:ChangeResourceRecordSetsActions"               = ["UPSERT", "DELETE"]
          }
        }
      },
      { Effect = "Allow", Action = ["route53:ListResourceRecordSets"], Resource = aws_route53_zone.ai.arn },
      { Effect = "Allow", Action = ["route53:GetChange"], Resource = "arn:aws:route53:::change/*" },
      { Effect = "Allow", Action = ["route53:ListHostedZonesByName"], Resource = "*" },
    ]
  })
}

resource "aws_iam_instance_profile" "gateway" {
  name = "${var.name}-gateway"
  role = aws_iam_role.gateway.name
}

# ---------- machines
resource "aws_instance" "gateway" {
  ami                    = local.gateway_ami
  instance_type          = "t4g.small"
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.gateway.id]
  iam_instance_profile   = aws_iam_instance_profile.gateway.name
  source_dest_check      = false # it forwards the private subnet's traffic

  # NAT for the private subnet. The rules go in the file nftables.service loads at
  # boot, so a reboot of the gateway does not leave the private subnet without a way out.
  user_data = <<-EOT
    #!/bin/bash
    set -euo pipefail
    dnf -y install nftables
    echo 'net.ipv4.ip_forward = 1' > /etc/sysctl.d/90-nat.conf
    sysctl --system
    cat > /etc/sysconfig/nftables.conf <<RULES
    table ip nat {
      chain postrouting {
        type nat hook postrouting priority 100;
        ip saddr ${aws_subnet.private.cidr_block} masquerade
      }
    }
    RULES
    systemctl enable --now nftables
  EOT

  metadata_options {
    http_tokens   = "required"
    http_endpoint = "enabled"
    # Two hops: the gateway's Caddy runs in a container and asks for the instance role through the Docker bridge (tokens stay required).
    http_put_response_hop_limit = 2
  }
  root_block_device {
    volume_type = "gp3"
    volume_size = 8
    encrypted   = true
    kms_key_id  = aws_kms_key.firm.arn
  }
  tags = { Name = "${var.name}-gateway", Backup = "nightly" }
}

resource "aws_eip" "gateway" {
  domain   = "vpc"
  instance = aws_instance.gateway.id
  tags     = { Name = "${var.name}-gateway" }
}

resource "aws_instance" "gpu" {
  ami                         = local.gpu_ami
  instance_type               = "g6e.xlarge"
  subnet_id                   = aws_subnet.private.id
  associate_public_ip_address = false
  vpc_security_group_ids      = [aws_security_group.gpu.id]
  iam_instance_profile        = aws_iam_instance_profile.gpu.name

  metadata_options {
    http_tokens   = "required"
    http_endpoint = "enabled"
  }
  root_block_device {
    volume_type = "gp3"
    volume_size = 250
    encrypted   = true
    kms_key_id  = aws_kms_key.firm.arn
  }
  tags = { Name = "${var.name}-gpu", Backup = "nightly" }
}

# ---------- logs: a private bucket under the key, flow logs, trail, detector
resource "aws_s3_bucket" "logs" {
  bucket        = "${var.name}-logs-${data.aws_caller_identity.me.account_id}"
  force_destroy = local.lab # only the throwaway lab bucket may be emptied by destroy
}

resource "aws_s3_bucket_public_access_block" "logs" {
  bucket                  = aws_s3_bucket.logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.firm.arn
    }
  }
}

# CloudTrail and flow logs each need to read the bucket's ACL and write under AWSLogs;
# SourceAccount stops another account's trail or flow log from writing into it.
resource "aws_s3_bucket_policy" "logs" {
  bucket = aws_s3_bucket.logs.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "LogServicesReadAcl"
        Effect    = "Allow"
        Principal = { Service = ["cloudtrail.amazonaws.com", "delivery.logs.amazonaws.com"] }
        Action    = "s3:GetBucketAcl"
        Resource  = aws_s3_bucket.logs.arn
        Condition = { StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.me.account_id } }
      },
      {
        Sid       = "LogServicesWrite"
        Effect    = "Allow"
        Principal = { Service = ["cloudtrail.amazonaws.com", "delivery.logs.amazonaws.com"] }
        Action    = "s3:PutObject"
        Resource  = "${aws_s3_bucket.logs.arn}/AWSLogs/*"
        Condition = { StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.me.account_id, "s3:x-amz-acl" = "bucket-owner-full-control" } }
      },
    ]
  })
  depends_on = [aws_s3_bucket_public_access_block.logs]
}

resource "aws_flow_log" "vpc" {
  vpc_id               = aws_vpc.main.id
  traffic_type         = "ALL"
  log_destination_type = "s3"
  log_destination      = aws_s3_bucket.logs.arn
  depends_on           = [aws_s3_bucket_policy.logs] # the bucket must admit delivery before the flow log is created
}

resource "aws_cloudtrail" "main" {
  count                      = local.real_only
  name                       = var.name
  s3_bucket_name             = aws_s3_bucket.logs.id
  is_multi_region_trail      = true
  enable_log_file_validation = true
  kms_key_id                 = aws_kms_key.firm.arn
  depends_on                 = [aws_s3_bucket_policy.logs]
}

resource "aws_guardduty_detector" "main" {
  count  = local.real_only
  enable = true
}

# ---------- nightly backups, kept 35 days in a locked vault
resource "aws_backup_vault" "main" {
  count       = local.real_only
  name        = var.name
  kms_key_arn = aws_kms_key.firm.arn
}

resource "aws_backup_vault_lock_configuration" "main" {
  count               = local.real_only
  backup_vault_name   = aws_backup_vault.main[0].name
  min_retention_days  = 35
  max_retention_days  = 35
  changeable_for_days = var.vault_lock_cooling_days
}

resource "aws_backup_plan" "nightly" {
  count = local.real_only
  name  = "${var.name}-nightly"
  rule {
    rule_name         = "nightly"
    target_vault_name = aws_backup_vault.main[0].name
    schedule          = "cron(0 4 ? * * *)"
    lifecycle {
      delete_after = 35
    }
  }
}

data "aws_iam_policy_document" "backup_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["backup.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "backup" {
  name               = "${var.name}-backup"
  assume_role_policy = data.aws_iam_policy_document.backup_trust.json
}

resource "aws_iam_role_policy_attachment" "backup" {
  role       = aws_iam_role.backup.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSBackupServiceRolePolicyForBackup"
}

resource "aws_iam_role_policy" "backup_key" {
  name = "firm-key"
  role = aws_iam_role.backup.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["kms:CreateGrant", "kms:Decrypt", "kms:DescribeKey", "kms:GenerateDataKey*", "kms:ReEncrypt*"]
      Resource = aws_kms_key.firm.arn
    }]
  })
}

resource "aws_backup_selection" "tagged" {
  count        = local.real_only
  name         = "tagged"
  plan_id      = aws_backup_plan.nightly[0].id
  iam_role_arn = aws_iam_role.backup.arn
  selection_tag {
    type  = "STRINGEQUALS"
    key   = "Backup"
    value = "nightly"
  }
}

# ---------- start 7 AM, stop 7 PM on workdays in the firm's time zone
data "aws_iam_policy_document" "scheduler_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "scheduler" {
  name               = "${var.name}-scheduler"
  assume_role_policy = data.aws_iam_policy_document.scheduler_trust.json
}

# Starting an instance whose disk is under a customer key also needs the key.
resource "aws_iam_role_policy" "scheduler" {
  name = "start-stop-gpu"
  role = aws_iam_role.scheduler.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["ec2:StartInstances", "ec2:StopInstances"], Resource = aws_instance.gpu.arn },
      { Effect = "Allow", Action = ["kms:CreateGrant", "kms:Decrypt", "kms:DescribeKey", "kms:GenerateDataKeyWithoutPlaintext", "kms:ReEncrypt*"], Resource = aws_kms_key.firm.arn },
    ]
  })
}

resource "aws_scheduler_schedule" "start" {
  name                         = "${var.name}-start"
  schedule_expression          = "cron(0 7 ? * MON-FRI *)"
  schedule_expression_timezone = var.time_zone
  flexible_time_window { mode = "OFF" }
  target {
    arn      = "arn:aws:scheduler:::aws-sdk:ec2:startInstances"
    role_arn = aws_iam_role.scheduler.arn
    input    = jsonencode({ InstanceIds = [aws_instance.gpu.id] })
  }
}

resource "aws_scheduler_schedule" "stop" {
  name                         = "${var.name}-stop"
  schedule_expression          = "cron(0 19 ? * MON-FRI *)"
  schedule_expression_timezone = var.time_zone
  flexible_time_window { mode = "OFF" }
  target {
    arn      = "arn:aws:scheduler:::aws-sdk:ec2:stopInstances"
    role_arn = aws_iam_role.scheduler.arn
    input    = jsonencode({ InstanceIds = [aws_instance.gpu.id] })
  }
}

# ---------- budget alert and the DNS zone certificates are issued from
resource "aws_budgets_budget" "monthly" {
  count        = local.real_only
  name         = "${var.name}-monthly"
  budget_type  = "COST"
  limit_amount = tostring(var.budget_limit_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.budget_email]
  }
}

resource "aws_route53_zone" "ai" {
  name = var.dns_zone
}
