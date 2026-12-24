#!/usr/bin/env python3
"""Reads the applied lab stack back through the AWS API and checks what the firm was promised.

Usage: lab_readback.py <container> <outputs.json>
Every call is `awslocal` run inside the LocalStack container, so the host needs no AWS tooling.
Exits 1 if any check fails; prints one line per check.
"""
import json
import subprocess
import sys

container, outputs_file = sys.argv[1], sys.argv[2]
outputs = {k: v["value"] for k, v in json.load(open(outputs_file)).items()}
failures = []


def aws(*args):
    out = subprocess.run(
        ["docker", "exec", container, "awslocal", *args, "--output", "json"],
        check=True, capture_output=True, text=True,
    ).stdout
    return json.loads(out) if out.strip() else {}


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f" ({detail})" if detail else ""))
    if not ok:
        failures.append(name)


def instance(instance_id):
    return aws("ec2", "describe-instances", "--instance-ids", instance_id)["Reservations"][0]["Instances"][0]


gpu = instance(outputs["gpu_instance_id"])
check("GPU server is a g6e.xlarge", gpu["InstanceType"] == "g6e.xlarge", gpu["InstanceType"])
check("GPU server has no public IP", not gpu.get("PublicIpAddress") and not gpu["NetworkInterfaces"][0].get("Association"),
      str(gpu.get("PublicIpAddress")))
check("GPU server requires IMDSv2", gpu["MetadataOptions"]["HttpTokens"] == "required", gpu["MetadataOptions"]["HttpTokens"])
check("GPU server has an instance profile", "gpu" in gpu.get("IamInstanceProfile", {}).get("Arn", ""))

subnets = {s["SubnetId"]: s for s in aws("ec2", "describe-subnets")["Subnets"]}
check("GPU server is in the private subnet", subnets[gpu["SubnetId"]]["Tags"][0]["Value"].endswith("-private")
      or any(t["Value"].endswith("-private") for t in subnets[gpu["SubnetId"]]["Tags"]))

# Disk: 250 GB gp3, encrypted, under the firm's key
volume_id = next(m["Ebs"]["VolumeId"] for m in gpu["BlockDeviceMappings"])
volume = aws("ec2", "describe-volumes", "--volume-ids", volume_id)["Volumes"][0]
key = aws("kms", "describe-key", "--key-id", outputs["kms_key_id"])["KeyMetadata"]
check("GPU disk is 250 GB gp3", volume["Size"] == 250 and volume["VolumeType"] == "gp3", f'{volume["Size"]} {volume["VolumeType"]}')
check("GPU disk is encrypted under the firm's key", volume["Encrypted"] and volume.get("KmsKeyId") == key["Arn"],
      str(volume.get("KmsKeyId")))
rotation = aws("kms", "get-key-rotation-status", "--key-id", outputs["kms_key_id"])
check("the firm's key rotates", rotation["KeyRotationEnabled"] is True)

# Security group: no TCP in
group_ids = [g["GroupId"] for g in gpu["NetworkInterfaces"][0]["Groups"]]
# LocalStack leaves Instance.SecurityGroups empty and ignores the group-id filter,
# so take the groups from the network interface and select them here.
groups = [g for g in aws("ec2", "describe-security-groups")["SecurityGroups"] if g["GroupId"] in group_ids]
rules = [p for g in groups for p in g["IpPermissions"]]
check("GPU server's group admits no TCP (or any non-UDP protocol)", len(groups) == len(group_ids) and rules and all(p["IpProtocol"] == "udp" for p in rules),
      ",".join(sorted({p["IpProtocol"] for p in rules})) + " in " + ",".join(g["GroupName"] for g in groups))

# Gateway: source/dest check off, only 443/tcp and 3478/udp from the internet, an Elastic IP
vpc_id = gpu["VpcId"]
gateway = next(i for r in aws("ec2", "describe-instances", "--filters", f"Name=vpc-id,Values={vpc_id}",
                             "Name=tag:Name,Values=*-gateway")["Reservations"] for i in r["Instances"])
check("gateway is a t4g.small", gateway["InstanceType"] == "t4g.small", gateway["InstanceType"])
check("gateway has source/destination check off", gateway["SourceDestCheck"] is False)
check("gateway requires IMDSv2", gateway["MetadataOptions"]["HttpTokens"] == "required")
gateway_group_ids = [g["GroupId"] for g in gateway["NetworkInterfaces"][0]["Groups"]]
gateway_groups = [g for g in aws("ec2", "describe-security-groups")["SecurityGroups"] if g["GroupId"] in gateway_group_ids]
open_to_internet = sorted(
    (p["IpProtocol"], p.get("FromPort"), p.get("ToPort"))
    for g in gateway_groups for p in g["IpPermissions"]
    if any(r["CidrIp"] == "0.0.0.0/0" for r in p["IpRanges"])
)
check("only 443/tcp and 3478/udp are open to the internet", open_to_internet == [("tcp", 443, 443), ("udp", 3478, 3478)], str(open_to_internet))
addresses = aws("ec2", "describe-addresses")["Addresses"]
check("gateway has an Elastic IP", any(a.get("InstanceId") == gateway["InstanceId"] for a in addresses))

# Log bucket
bucket = outputs["log_bucket"]
block = aws("s3api", "get-public-access-block", "--bucket", bucket)["PublicAccessBlockConfiguration"]
check("log bucket blocks public access", all(block.values()), str(block))
enc = aws("s3api", "get-bucket-encryption", "--bucket", bucket)["ServerSideEncryptionConfiguration"]["Rules"][0]["ApplyServerSideEncryptionByDefault"]
check("log bucket is encrypted under the firm's key", enc["SSEAlgorithm"] == "aws:kms" and enc["KMSMasterKeyID"] == key["Arn"])
flows = aws("ec2", "describe-flow-logs", "--filter", f"Name=resource-id,Values={vpc_id}")["FlowLogs"]
check("VPC flow logs are on for all traffic", len(flows) == 1 and flows[0]["TrafficType"] == "ALL")

# Instance roles
role = aws("iam", "list-attached-role-policies", "--role-name", "firm-ai-gpu")["AttachedPolicies"]
check("GPU role has Session Manager", any(p["PolicyName"] == "AmazonSSMManagedInstanceCore" for p in role))
disk = aws("iam", "get-role-policy", "--role-name", "firm-ai-gpu", "--policy-name", "disk-check")["PolicyDocument"]["Statement"][0]
check("GPU role can describe volumes", disk["Action"] == ["ec2:DescribeVolumes"] or disk["Action"] == "ec2:DescribeVolumes")

# Schedules: 7 AM and 7 PM on workdays, firm's time zone
for name, cron in (("firm-ai-start", "cron(0 7 ? * MON-FRI *)"), ("firm-ai-stop", "cron(0 19 ? * MON-FRI *)")):
    s = aws("scheduler", "get-schedule", "--name", name)
    check(f"schedule {name} is {cron} in America/New_York",
          s["ScheduleExpression"] == cron and s.get("ScheduleExpressionTimezone") == "America/New_York",
          f'{s["ScheduleExpression"]} {s.get("ScheduleExpressionTimezone")}')
    check(f"schedule {name} targets only the GPU server",
          json.loads(s["Target"]["Input"])["InstanceIds"] == [outputs["gpu_instance_id"]])

zones = aws("route53", "list-hosted-zones")["HostedZones"]
check("DNS zone exists", any(z["Name"] == "ai.example.com." for z in zones))

sys.exit(1 if failures else 0)
