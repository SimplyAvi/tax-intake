# deploy/aws: the firm's AWS side as OpenTofu code

OpenTofu code (MPL 2.0, proven on 1.13.13; the module needs 1.5.7 and the mocked test needs OpenTofu 1.8 or Terraform 1.7 for `mock_provider`) for the private edition of the intake app: one GPU server in a private subnet that staff reach only over a self-hosted VPN, and a small gateway that runs the VPN's coordination server. Nothing here has been applied to real AWS, and the tests never call it.

| Piece | File |
|---|---|
| Firm's KMS key (rotation on), default disk encryption | `main.tf` |
| One VPC, a public and a private subnet, NAT through the gateway | `main.tf` |
| `t4g.small` gateway: Elastic IP, source/destination check off, only 443/tcp and 3478/udp open to the internet; a role that may change only the TXT challenge record of Headplane's name in the firm's zone (set `headplane_name` to the gateway's `HEADPLANE_NAME`) and instance metadata reachable from containers (two hops, tokens required) | `main.tf` |
| `g6e.xlarge` GPU server: private subnet, no public address, IMDSv2 required, 250 GB gp3 disk under the firm's key, a security group with no TCP rule | `main.tf` |
| Instance roles: Session Manager (both), `ec2:DescribeVolumes` for the app's disk check (GPU) | `main.tf` |
| Private S3 log bucket under the key, VPC flow logs, CloudTrail with log file validation, GuardDuty | `main.tf` |
| AWS Backup nightly, kept 35 days, in a locked vault | `main.tf` |
| EventBridge Scheduler: start 7 AM, stop 7 PM, Monday to Friday, in `time_zone` | `main.tf` |
| Budget alert, Route 53 zone for certificates | `main.tf` |

The provider is `hashicorp/aws` 5.83.1, the version tested against LocalStack 4.14.0. There is one `provider "aws"` block; setting `lab_endpoint` points every service at a LocalStack address with made-up credentials, and leaving it null means real AWS.

## Tests

One command runs the lab test and cleans up:

    deploy/aws/run-lab-test.sh        # needs Docker and OpenTofu 1.8+ (TOFU=/path/to/tofu)

It starts LocalStack 4.14.0 (the last image that needs no token) in its own container on the first free port from 4577, so a LocalStack already on the usual 4566 is untouched. It applies the stack, reads the result back through the API (`tests/lab_readback.py`), destroys it and removes the container. `LAB_BREAK=public-ip` or `LAB_BREAK=tcp-ingress` first gives the GPU server a public address or a TCP rule, to show the readback rejects it and the cleanup still happens.

The free image answers 501 for CloudTrail, GuardDuty, AWS Backup and Budgets and fails the default-key setting, so the lab leaves them out (`local.real_only`). `tofu test` checks them, with everything else, against a mocked provider:

    cd deploy/aws && tofu init -backend=false && tofu test
    deploy/aws/tests/negative.sh      # the mocked test must fail when the GPU server gets a public address

## Before a real deployment

- The backup vault lock becomes permanent after `vault_lock_cooling_days` (default 3). Check the retention first.
- `gpu_ami` and `gateway_ami` default to the newest Deep Learning Base GPU AMI (Ubuntu 24.04) and Amazon Linux 2023 arm64; pin them for production.
- Set `dns_zone`, `budget_email` and `time_zone` for the firm. The GPU server's own VPN client and Headscale are installed on the servers separately, not by this code.
- GPU server quota: new accounts have a zero vCPU quota for G and VT instances; request an increase first.
