#!/usr/bin/env bash
# One command: start aws-local-lab's pinned LocalStack on its own port, apply this
# stack to it, read the result back through the API, destroy, and clean up.
# Real AWS is never called: the provider points at the container with made-up credentials.
#
#   deploy/aws/run-lab-test.sh
#
# Needs Docker and OpenTofu 1.13+ (TOFU=/path/to/tofu to choose one).
# LAB_BREAK=public-ip gives the GPU server a public address first, to show the
# readback rejects it and that cleanup still happens.
set -euo pipefail

IMAGE="localstack/localstack:4.14.0" # aws-local-lab's pin, the last image that needs no token
here="$(cd "$(dirname "$0")" && pwd)"
tofu="${TOFU:-tofu}"
name="firm-aws-lab-$$"
work="$(mktemp -d)"
status=1

cleanup() {
  set +e
  if [ -f "$work/applied" ]; then
    (cd "$work/src" && "$tofu" destroy -auto-approve -input=false -no-color -var "lab_endpoint=$endpoint" >"$work/destroy.log" 2>&1) \
      || { echo "destroy failed; log:" >&2; tail -20 "$work/destroy.log" >&2; }
  fi
  docker rm -f "$name" >/dev/null 2>&1
  rm -rf "$work"
  [ "$status" -eq 0 ] && echo "RESULT: lab test passed and cleaned up" || echo "RESULT: lab test failed; container and temp files removed"
  exit "$status"
}
trap cleanup EXIT

command -v "$tofu" >/dev/null || { echo "OpenTofu not found (set TOFU=)" >&2; exit 2; }
docker info >/dev/null 2>&1 || { echo "Docker is not running" >&2; exit 2; }

# Its own port: the first free one from 4577, so a running aws-local-lab on 4566 is untouched.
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
  -e SERVICES=ec2,iam,kms,s3,scheduler,route53,ssm,sts "$IMAGE" >/dev/null
for _ in $(seq 1 60); do
  curl -sf "$endpoint/_localstack/health" >/dev/null 2>&1 && break
  sleep 2
done
curl -sf "$endpoint/_localstack/health" >/dev/null || { echo "LocalStack did not become healthy" >&2; exit 1; }
echo "LocalStack $IMAGE healthy on $endpoint"

# Work on a copy so state and provider downloads never land in the repository.
mkdir "$work/src"
cp "$here"/*.tf "$here/.terraform.lock.hcl" "$work/src/"
if [ "${LAB_BREAK:-}" = "public-ip" ]; then
  sed -i.bak '/resource "aws_instance" "gpu"/,/^}/ s/associate_public_ip_address = false/associate_public_ip_address = true/' "$work/src/main.tf"
  rm -f "$work/src/main.tf.bak"
  echo "LAB_BREAK=public-ip: the GPU server now asks for a public address"
fi
cd "$work/src"
"$tofu" init -input=false -no-color >/dev/null
touch "$work/applied"
"$tofu" apply -auto-approve -input=false -no-color -var "lab_endpoint=$endpoint" >"$work/apply.log" 2>&1 \
  || { tail -30 "$work/apply.log" >&2; exit 1; }
grep -E "^Apply complete" "$work/apply.log"
"$tofu" output -json >"$work/outputs.json"

python3 "$here/tests/lab_readback.py" "$name" "$work/outputs.json"

# Destroy now, and read back that nothing is left; the cleanup trap only covers failures above.
"$tofu" destroy -auto-approve -input=false -no-color -var "lab_endpoint=$endpoint" >"$work/destroy.log" 2>&1 \
  || { tail -30 "$work/destroy.log" >&2; exit 1; }
rm "$work/applied"
grep -E "^Destroy complete" "$work/destroy.log"
left="$(docker exec "$name" awslocal ec2 describe-instances --query 'Reservations[].Instances[?State.Name!=`terminated`][]|length(@)' --output text)"
buckets="$(docker exec "$name" awslocal s3api list-buckets --query 'length(Buckets)' --output text)"
keys_enabled="$(docker exec "$name" awslocal kms list-keys --query 'length(Keys)' --output text)"
echo "after destroy: $left instances, $buckets buckets, $keys_enabled keys listed"
[ "$left" = "0" ] && [ "$buckets" = "0" ] || { echo "FAIL: resources left after destroy" >&2; exit 1; }
status=0
