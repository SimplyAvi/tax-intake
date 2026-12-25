#!/bin/bash
# The VPN end-to-end test: five people use both apps over the firm's VPN, in a Docker Compose lab on this Mac, recorded and narrated. From the repository root:
#   deploy/e2e/run.sh [EVIDENCE_DIR]
# One command: it builds the lab, installs the server with deploy/server/install.sh, walks the journey (journey.py), makes the narrated video (video.py) and cleans up.
#   REAL_MODEL=1   the server's Ollama calls go to this Mac's own Ollama (qwen3.8:27b must be pulled) instead of the test's model stand-in
#   REUSE_SERVER=1 keep the installed server as a local Docker image between runs (install.sh runs again for the VPN join), for repeated runs; without it nothing outlives the run
#   KEEP=1         leave the containers and the cache of generated files up, to look around
#   NO_VIDEO=1     skip the video; TTS_PYTHON=PATH the Python with mlx-audio that tools/narrate_kokoro.py needs
#   BREAK=staff-8443|open-firewall|public-disk   damage one guarded thing first; the run must fail
# Real: Headscale 0.29.9, Tailscale 1.106.6 on every laptop and on the server, Caddy, nftables, systemd, Open WebUI, the intake app, Keycloak 26, OpenTofu applying deploy/aws,
# LocalStack 4.14.0, Chromium. Stand-ins, named so a pass is not read as more: Keycloak for the firm's Microsoft or Google sign-in (users, passwords and authenticator codes
# are made up); a test certificate authority for Headscale's and Caddy's HTTPS (browsers ignore certificate errors); the model (model_standin.py); the instance metadata
# service (imds_standin.py); LocalStack for AWS; a Docker network for the internet. Nothing is deployed to AWS.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../.." && pwd)"
EVID="${1:-$ROOT/e2e-evidence}"; mkdir -p "$EVID"; EVID="$(cd "$EVID" && pwd)"
CACHE="${E2E_CACHE:-$HERE/.cache}"; mkdir -p "$CACHE"
WORK="$(mktemp -d)"
export P="${E2E_PROJECT:-firmvpn$$}" ROOT EVID OUT="$WORK/gateway" CA="$WORK/ca"
mkdir -p "$OUT" "$CA"
BREAK="${BREAK:-}"
dc() { docker compose -f "$HERE/compose.yml" "$@"; }
dx() { docker exec -i "$P-server-1" "$@"; }
step() { printf '\n### %s\n' "$*"; }
fail() { printf 'FAIL: %s\n' "$*" >&2; dc logs --no-color --tail 200 > "$EVID/compose-logs.txt" 2>&1 || true; exit 1; }
cleanup() {
  local rc=$?
  if [ -n "${KEEP:-}" ]; then echo "KEEP=1: project $P is still up (docker compose -p $P down -v --rmi local removes it); files in $WORK"; exit $rc; fi
  dc down -v --remove-orphans --rmi local >/dev/null 2>&1 || true
  [ -n "${REUSE_SERVER:-}" ] || docker rmi -f "$P-server" >/dev/null 2>&1 || true
  docker network rm "${P}_lab" >/dev/null 2>&1 || true
  rm -rf "$WORK"
  left="$(docker ps -a --filter "label=com.docker.compose.project=$P" -q | wc -l | tr -d ' ')"
  [ "$left" = 0 ] && echo "cleanup: no container of project $P is left" || echo "cleanup: $left container(s) of project $P are still there" >&2
  exit $rc
}
trap cleanup EXIT

command -v docker >/dev/null && docker info >/dev/null 2>&1 || fail "Docker is not running"
command -v ffmpeg >/dev/null || [ -n "${NO_VIDEO:-}" ] || fail "the video needs ffmpeg"

step "The driver's Python (Playwright 1.66.1 matches the browsers' image) and a W-2 from the bench generator"
VENV="$CACHE/venv"
if [ ! -x "$VENV/bin/python" ]; then python3 -m venv "$VENV"; "$VENV/bin/pip" install -q playwright==1.66.1 pyotp pypdf pypdfium2 pillow numpy jsonschema; fi
if [ ! -f "$CACHE/w2/manifest.jsonl" ]; then
  # Fake people only; the blank IRS form is downloaded once and checked against its published SHA-256.
  (cd "$ROOT" && PYTHONPATH=. "$VENV/bin/python" -m taibench.generate --out "$CACHE/w2" --count 40 --jobs 1 --only w2_2026 >/dev/null 2>&1) || fail "the W-2 generator failed"
fi
"$VENV/bin/python" - "$CACHE/w2" "$CACHE/fixture" <<'PY'
import json, shutil, sys
from pathlib import Path
src, dst = Path(sys.argv[1]), Path(sys.argv[2]); dst.mkdir(exist_ok=True)
r = [json.loads(l) for l in open(src / "manifest.jsonl")][0]
truth = json.loads((src / r["truth"]).read_text())["fields"]
(dst / "w2-truth.json").write_text(json.dumps(truth))
shutil.copy(src / r["images"]["clean"][0], dst / "w2.png")
print("fixture:", r["id"] if "id" in r else r["truth"], "-", truth["employee_first_name"], truth["employee_last_name"], "box 1", truth["box1_wages"])
PY
cp "$CACHE/fixture/"* "$EVID/" 2>/dev/null || true

step "The gateway's files, rendered by deploy/gateway/render.py from the test's settings"
"$ROOT/deploy/gateway/render.py" --config "$HERE/gateway.conf" --out "$OUT" >/dev/null
printf 'stand-in-client-secret' > "$OUT/secrets/oidc-client-secret"
if [ "$BREAK" = staff-8443 ]; then  # everyone signed in may reach 8443: the run must fail where a staff member is refused there
  sed -i.bak 's#"src": \["group:admins"\], "dst": \["tag:aiserver:8443"#"src": ["autogroup:member"], "dst": ["tag:aiserver:8443"#' "$OUT/policy.hujson"; rm -f "$OUT/policy.hujson.bak"
  grep -q '"autogroup:member"\], "dst": \["tag:aiserver:8443"' "$OUT/policy.hujson" || fail "BREAK=staff-8443 did not change the policy"
fi

step "Keycloak, Headscale behind a Caddy with a test certificate authority, and LocalStack"
dc up -d keycloak headscale gateway-caddy localstack >/dev/null 2>&1 || fail "the lab did not start"
for _ in $(seq 1 90); do dc exec -T headscale headscale users list >/dev/null 2>&1 && break; sleep 2; done
dc exec -T headscale headscale users list >/dev/null 2>&1 || fail "Headscale did not start (it needs Keycloak first)"
for _ in $(seq 1 60); do dc exec -T gateway-caddy cat /data/caddy/pki/authorities/local/root.crt > "$CA/root.crt" 2>/dev/null && [ -s "$CA/root.crt" ] && break; sleep 1; done
[ -s "$CA/root.crt" ] || fail "Caddy made no test certificate authority"
cp "$CA/root.crt" "$EVID/test-ca-root.crt"
for _ in $(seq 1 60); do dc exec -T localstack curl -sf http://localhost:4566/_localstack/health >/dev/null 2>&1 && break; sleep 2; done

step "deploy/aws applied by OpenTofu 1.13.13 to LocalStack: the firm's key, the GPU server and its disks"
NET="${P}_lab"
rm -rf "$WORK/tofu"; mkdir "$WORK/tofu"; cp "$ROOT"/deploy/aws/*.tf "$ROOT/deploy/aws/.terraform.lock.hcl" "$WORK/tofu/"
tofu() { docker run --rm --network "$NET" -v "$WORK/tofu:/work" -w /work ghcr.io/opentofu/opentofu:1.13.13 "$@"; }
tofu init -input=false -no-color > "$EVID/tofu-init.txt" 2>&1 || { tail -5 "$EVID/tofu-init.txt"; fail "tofu init failed"; }
tofu apply -auto-approve -input=false -no-color -var lab_endpoint=http://localstack:4566 > "$EVID/tofu-apply.txt" 2>&1 || { tail -20 "$EVID/tofu-apply.txt"; fail "tofu apply failed"; }
grep -E "^Apply complete" "$EVID/tofu-apply.txt"
tofu output -json > "$EVID/tofu-outputs.json"
INSTANCE="$(python3 -c "import json;print(json.load(open('$EVID/tofu-outputs.json'))['gpu_instance_id']['value'])")"
KMS_ID="$(python3 -c "import json;print(json.load(open('$EVID/tofu-outputs.json'))['kms_key_id']['value'])")"
KMS_ARN="arn:aws:kms:us-east-1:000000000000:key/$KMS_ID"
echo "GPU server $INSTANCE, key $KMS_ARN"
dc exec -T localstack awslocal ec2 describe-volumes --filters "Name=attachment.instance-id,Values=$INSTANCE" --query 'Volumes[].[VolumeId,Size,Encrypted,KmsKeyId]' --output text > "$EVID/localstack-volumes.txt" 2>&1 || true
cat "$EVID/localstack-volumes.txt"
if [ "$BREAK" = public-disk ]; then  # the server's disk is not encrypted: the disk check must refuse setup, so the journey must fail
  dc exec -T localstack awslocal ec2 create-volume --availability-zone us-east-1a --size 1 --output text --query VolumeId > "$WORK/badvol" 2>&1 || true
  dc exec -T localstack awslocal ec2 attach-volume --volume-id "$(cat "$WORK/badvol")" --instance-id "$INSTANCE" --device /dev/sdz > /dev/null 2>&1 || fail "BREAK=public-disk could not attach"
fi

step "The server: Ubuntu 24.04 with systemd, then deploy/server/install.sh as the README runs it (with the VPN join)"
SERVER_IMAGE="${P}-server"
if [ -n "${REUSE_SERVER:-}" ]; then
  # Everything install.sh downloads (several GB) is kept in an image named after the files that decide what it installs.
  SUM="$(cd "$ROOT" && git ls-files deploy/server taipilot pilot tools/build_dist.py pyproject.toml | sort | xargs shasum | shasum | cut -c1-12)"
  SERVER_IMAGE="firm-ai-e2e-installed:$SUM"
fi
export SERVER_IMAGE
CACHED=""
if [ -n "${REUSE_SERVER:-}" ] && docker image inspect "$SERVER_IMAGE" >/dev/null 2>&1; then CACHED=1; fi
if [ -n "$CACHED" ]; then dc up -d --no-build server > "$EVID/server-build.txt" 2>&1 || fail "the cached server did not start"
else dc up -d --build server > "$EVID/server-build.txt" 2>&1 || { tail -10 "$EVID/server-build.txt"; fail "the server container did not start"; }; fi
for _ in $(seq 1 60); do s="$(dx systemctl is-system-running 2>/dev/null || true)"; [[ "$s" == running || "$s" == degraded ]] && break; sleep 1; done
dx mkdir -p /usr/local/share/ca-certificates /opt/test-stubs /etc/firm-ai-test /var/log
docker cp "$CA/root.crt" "$P-server-1:/usr/local/share/ca-certificates/test-ca.crt"
dx update-ca-certificates >/dev/null 2>&1
docker cp "$HERE/model_standin.py" "$P-server-1:/opt/test-stubs/model_standin.py"; docker cp "$HERE/imds_standin.py" "$P-server-1:/opt/test-stubs/imds_standin.py"
docker cp "$CACHE/fixture/w2-truth.json" "$P-server-1:/opt/test-stubs/w2-truth.json"
sed "s#@KMS_KEY_ARN@#$KMS_ARN#" "$HERE/firm.conf" > "$WORK/firm.conf"; docker cp "$WORK/firm.conf" "$P-server-1:/root/firm.conf"
printf 'stand-in-client-secret' | dx tee /root/oidc-secret >/dev/null
dc exec -T headscale headscale preauthkeys create --tags tag:aiserver --expiration 1h | tail -1 | tr -d '\r\n' | dx tee /root/authkey >/dev/null
printf '%s' "$INSTANCE" | dx tee /etc/firm-ai-test/instance-id >/dev/null
INSTALL="bash /src/deploy/server/install.sh --config /root/firm.conf --oidc-secret-file /root/oidc-secret --skip-model"
if [ -n "${REUSE_SERVER:-}" ] && [ -z "$CACHED" ]; then
  dx $INSTALL --skip-vpn-join > "$EVID/install-cache.log" 2>&1 || { tail -30 "$EVID/install-cache.log"; fail "install.sh failed"; }
  docker commit "$P-server-1" "$SERVER_IMAGE" >/dev/null; echo "the installed server is kept as $SERVER_IMAGE"
fi
dx $INSTALL --tailscale-authkey-file /root/authkey > "$EVID/install-run1.log" 2>&1 || { tail -30 "$EVID/install-run1.log"; fail "install.sh failed"; }
tail -4 "$EVID/install-run1.log"

step "Test-only drop-ins: the model stand-in in Ollama's place, the instance metadata stand-in, and LocalStack's address for the disk check"
MODEL_ARGS="/opt/test-stubs/w2-truth.json"
[ -z "${REAL_MODEL:-}" ] || MODEL_ARGS="$MODEL_ARGS --forward http://host.docker.internal:11434"
dx bash -s <<IN
set -e
mkdir -p /etc/systemd/system/ollama.service.d /etc/systemd/system/taxintake.service.d
printf '[Service]\nUser=root\nGroup=root\nExecStart=\nExecStart=/usr/bin/python3 /opt/test-stubs/model_standin.py $MODEL_ARGS\nReadWritePaths=/var/log\n' > /etc/systemd/system/ollama.service.d/standin.conf
printf '[Service]\nEnvironment=AWS_ENDPOINT_URL=http://localstack:4566 AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test\n' > /etc/systemd/system/taxintake.service.d/lab.conf
cat > /etc/systemd/system/imds-standin.service <<'UNIT'
[Unit]
Description=Instance metadata stand-in (test only)
[Service]
ExecStartPre=/usr/sbin/ip addr replace 169.254.169.254/32 dev lo
ExecStart=/usr/bin/python3 /opt/test-stubs/imds_standin.py /etc/firm-ai-test/instance-id
Restart=always
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload; systemctl enable --now imds-standin >/dev/null 2>&1; systemctl restart ollama taxintake
IN
if [ "$BREAK" = open-firewall ]; then dx bash -c "sed -i 's/iifname \"tailscale0\" tcp dport/tcp dport/' /etc/nftables.conf && nft -f /etc/nftables.conf"; fi
for u in ollama taxintake firm-chat caddy nftables tailscaled imds-standin; do
  for _ in $(seq 1 150); do dx systemctl is-active --quiet "$u" && break; sleep 2; done
  dx systemctl is-active --quiet "$u" || { dx journalctl -u "$u" --no-pager | tail -20; fail "$u is not active"; }
done
dx tailscale status --json | python3 -c "import json,sys; s=json.load(sys.stdin); assert s['BackendState']=='Running' and 'tag:aiserver' in (s['Self'].get('Tags') or []), s['BackendState']; print('server joined the VPN as', s['Self']['HostName'], s['Self']['Tags'], s['Self']['TailscaleIPs'][0])"
dx tailscale ip -4 | tr -d '\r\n' > "$WORK/server-vpn-ip"
SERVER_IP="$(cat "$WORK/server-vpn-ip")"

step "README step 5: the server's VPN address into the gateway's settings, render again, restart Headscale"
sed "s/^HEADPLANE_NAME=.*/&\nAISERVER_VPN_IP=$SERVER_IP/" "$HERE/gateway.conf" > "$WORK/gateway.conf"
"$ROOT/deploy/gateway/render.py" --config "$WORK/gateway.conf" --out "$OUT" >/dev/null
if [ "$BREAK" = staff-8443 ]; then
  sed -i.bak 's#"src": \["group:admins"\], "dst": \["tag:aiserver:8443"#"src": ["autogroup:member"], "dst": ["tag:aiserver:8443"#' "$OUT/policy.hujson"; rm -f "$OUT/policy.hujson.bak"
fi
dc restart headscale >/dev/null 2>&1
for _ in $(seq 1 40); do dc exec -T headscale headscale users list >/dev/null 2>&1 && break; sleep 1; done

step "Four laptops with their own VPN clients, each with a browser in the same network namespace, and an outsider's browser with none"
dc up -d ts-amara ts-pat ts-riley ts-morgan pw-amara pw-pat pw-riley pw-morgan pw-outsider >/dev/null 2>&1 || fail "the laptops did not start"
for _ in $(seq 1 90); do  # Docker accepts the published ports at once; the browser server prints its address when it is really listening
  ok=1; for b in amara pat riley morgan outsider; do docker logs "$P-pw-$b-1" 2>&1 | grep -q "Listening on ws" || ok=0; done
  [ "$ok" = 1 ] && break; sleep 2
done
[ "$ok" = 1 ] || fail "a browser server did not come up"

step "The journey"
export E2E_PROJECT="$P" E2E_SERVER_VPN_IP="$SERVER_IP" E2E_SERVER_LAB_IP=172.29.77.10 E2E_FIXTURE="$CACHE/fixture/w2.png" E2E_EVIDENCE="$EVID" E2E_REAL_MODEL="${REAL_MODEL:-}"
set +e; "$VENV/bin/python" "$HERE/journey.py" 2>&1 | tee "$EVID/journey.log"; rc=${PIPESTATUS[0]}; set -e
dc logs --no-color > "$EVID/compose-logs.txt" 2>&1 || true
dx cat /var/log/model-standin.jsonl > "$EVID/model-standin.jsonl" 2>/dev/null || true
[ "$rc" = 0 ] || fail "the journey failed (see $EVID/journey.log)"

if [ -z "${NO_VIDEO:-}" ]; then
  step "The narrated video"
  "$VENV/bin/python" "$HERE/video.py" --evidence "$EVID" --tts-python "${TTS_PYTHON:-$CACHE/tts/bin/python}" || fail "the video failed"
fi
echo "PASS: five people used both apps over the VPN (evidence in $EVID)"
