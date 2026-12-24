#!/usr/bin/env bash
# One command: start a pinned LocalStack on its own port, apply this
# stack to it, read the result back through the API, destroy, and clean up.
# Real AWS is never called: the provider points at the container with made-up credentials.
#
#   deploy/aws/run-lab-test.sh
#
# Needs Docker and OpenTofu 1.8 or newer (TOFU=/path/to/tofu to choose one).
# LAB_BREAK=public-ip or LAB_BREAK=tcp-ingress first gives the GPU server a public
# address or a TCP rule, to show the readback rejects it and cleanup still happens.
set -euo pipefail

IMAGE="localstack/localstack:4.14.0" # the last LocalStack image that needs no token
here="$(cd "$(dirname "$0")" && pwd)"
tofu="${TOFU:-tofu}"
name="firm-aws-lab-$$"
work="$(mktemp -d)"
status=1

cleanup() {
  local failed=0
  set +e
  if [ -f "$work/applied" ]; then
    (cd "$work/src" && "$tofu" destroy -auto-approve -input=false -no-color -var "lab_endpoint=$endpoint" >"$work/destroy.log" 2>&1) \
      || { echo "destroy failed; log:" >&2; tail -20 "$work/destroy.log" >&2; failed=1; }
  fi
  docker rm -f "$name" >/dev/null 2>&1
  [ -z "$(docker ps -aq --filter "name=^${name}$")" ] || { echo "container $name is still there" >&2; failed=1; }
  rm -rf "$work"
  [ ! -e "$work" ] || { echo "$work is still there" >&2; failed=1; }
  if [ "$failed" -ne 0 ]; then
    echo "RESULT: cleanup did not finish; see above"
    exit 3
  elif [ "$status" -eq 0 ]; then
    echo "RESULT: lab test passed; container and temp files removed"
  else
    echo "RESULT: lab test failed; container and temp files removed"
  fi
  exit "$status"
}
trap cleanup EXIT

command -v "$tofu" >/dev/null || { echo "OpenTofu not found (set TOFU=)" >&2; exit 2; }
docker info >/dev/null 2>&1 || { echo "Docker is not running" >&2; exit 2; }

# Its own port: the first free one from 4577, so a LocalStack already on the usual 4566 is untouched.
port="$(python3 - <<'PY'
import socket
for p in range(4577, 4677):
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", p)); s.close(); print(p); break
    except OSError:
        pass
PY
)"
[ -n "$port" ] || { echo "no free port" >&2; exit 2; }
endpoint="http://127.0.0.1:$port"

docker run -d --name "$name" -p "127.0.0.1:$port:4566" -e LOCALSTACK_AUTH_TOKEN= \
  -e SERVICES=ec2,iam,kms,s3,scheduler,route53,sts "$IMAGE" >/dev/null
for _ in $(seq 1 60); do
  curl -sf "$endpoint/_localstack/health" >/dev/null 2>&1 && break
  sleep 2
done
curl -sf "$endpoint/_localstack/health" >/dev/null || { echo "LocalStack did not become healthy" >&2; exit 1; }
echo "LocalStack $IMAGE healthy on $endpoint"

# Work on a copy so state and provider downloads never land in the repository.
mkdir "$work/src"
cp "$here"/*.tf "$here/.terraform.lock.hcl" "$work/src/"
case "${LAB_BREAK:-}" in
  "") ;;
  public-ip)
    sed -i.bak '/resource "aws_instance" "gpu"/,/^}/ s/associate_public_ip_address = false/associate_public_ip_address = true/' "$work/src/main.tf"
    rm -f "$work/src/main.tf.bak"
    grep -q 'associate_public_ip_address = true' "$work/src/main.tf" || { echo "LAB_BREAK=public-ip did not change the code" >&2; exit 2; }
    ;;
  tcp-ingress)
    cat >"$work/src/lab_break.tf" <<'TF'
resource "aws_security_group_rule" "lab_break_tcp" {
  type              = "ingress"
  security_group_id = aws_security_group.gpu.id
  protocol          = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_blocks       = ["10.40.0.0/16"]
}
TF
    ;;
  *) echo "unknown LAB_BREAK=$LAB_BREAK" >&2; exit 2 ;;
esac
[ -z "${LAB_BREAK:-}" ] || echo "LAB_BREAK=$LAB_BREAK: the GPU server's stack was broken on purpose"
cd "$work/src"
"$tofu" init -input=false -no-color >/dev/null
touch "$work/applied"
"$tofu" apply -auto-approve -input=false -no-color -var "lab_endpoint=$endpoint" >"$work/apply.log" 2>&1 \
  || { tail -30 "$work/apply.log" >&2; exit 1; }
grep -E "^Apply complete" "$work/apply.log"
if [ -n "${LAB_BREAK:-}" ]; then
  resource=aws_instance.gpu
  [ "$LAB_BREAK" = tcp-ingress ] && resource=aws_security_group_rule.lab_break_tcp
  state="$("$tofu" state list)"
  grep -qx "$resource" <<<"$state" || { echo "LAB_BREAK=$LAB_BREAK was not applied" >&2; exit 2; }
fi
"$tofu" output -json >"$work/outputs.json"

python3 "$here/tests/lab_readback.py" "$name" "$work/outputs.json"

# Destroy now, and read back that nothing is left; the cleanup trap only covers failures above.
"$tofu" destroy -auto-approve -input=false -no-color -var "lab_endpoint=$endpoint" >"$work/destroy.log" 2>&1 \
  || { tail -30 "$work/destroy.log" >&2; exit 1; }
rm "$work/applied"
grep -E "^Destroy complete" "$work/destroy.log"
# Read back as gone: instances, VPCs, groups, addresses, volumes, flow logs, buckets,
# roles, schedules, zones and the key alias, plus an empty state list. Subnets and
# instance profiles are covered by the state list; the key itself stays listed while
# it waits out its deletion period. The default VPC and default groups are not ours.
lab_aws() { docker exec "$name" awslocal "$@" --output text; }
leftovers="$(
  lab_aws ec2 describe-instances --query 'Reservations[].Instances[?State.Name!=`terminated`][].InstanceId'
  lab_aws ec2 describe-vpcs --query 'Vpcs[?!IsDefault].VpcId'
  lab_aws ec2 describe-security-groups --query 'SecurityGroups[?GroupName!=`default`].GroupName'
  lab_aws ec2 describe-addresses --query 'Addresses[].PublicIp'
  lab_aws ec2 describe-volumes --query 'Volumes[].VolumeId'
  lab_aws ec2 describe-flow-logs --query 'FlowLogs[].FlowLogId'
  lab_aws s3api list-buckets --query 'Buckets[].Name'
  lab_aws iam list-roles --query 'Roles[].RoleName'
  lab_aws scheduler list-schedules --query 'Schedules[].Name'
  lab_aws route53 list-hosted-zones --query 'HostedZones[].Name'
  lab_aws kms list-aliases --query 'Aliases[?starts_with(AliasName, `alias/firm-ai`)].AliasName'
)"
if [ -n "$(printf '%s' "$leftovers" | tr -d '[:space:]')" ] || [ -n "$("$tofu" state list)" ]; then
  echo "FAIL: left after destroy: $leftovers" >&2
  exit 1
fi
echo "after destroy: no instances, VPCs, groups, addresses, volumes, flow logs, buckets, roles, schedules, zones or key alias are left"
status=0
