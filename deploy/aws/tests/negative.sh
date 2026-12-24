#!/usr/bin/env bash
# Proves the mocked test can fail: gives the GPU server a public address in a
# scratch copy and requires `tofu test` to reject it.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cp -R "$here"/*.tf "$here"/.terraform.lock.hcl "$here/tests" "$work/"
sed -i.bak '/resource "aws_instance" "gpu"/,/^}/ s/associate_public_ip_address = false/associate_public_ip_address = true/' "$work/main.tf"
rm -f "$work/main.tf.bak" "$work/tests/negative.sh"
grep -q 'associate_public_ip_address = true' "$work/main.tf" || { echo "mutation did not apply" >&2; exit 2; }
cd "$work"
tofu init -backend=false -input=false >/dev/null
if out="$(tofu test -no-color 2>&1)"; then
  echo "FAIL: tofu test passed with a public GPU address" >&2; exit 1
fi
echo "$out" | grep -q "the GPU server must have no public address" || { echo "$out" >&2; echo "FAIL: failed for another reason" >&2; exit 1; }
echo "ok: tofu test rejects a GPU server with a public address"
