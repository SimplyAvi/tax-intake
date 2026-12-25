#!/bin/bash
# The server install's test, in an Ubuntu 24.04 container that runs systemd. From the repository root:
#   deploy/server/tests/run.sh [EVIDENCE_DIR]        (BREAK=idempotent or BREAK=firewall damages one guarded thing first, and the run must fail)
# It installs twice, checks the second run left every file and every service as it was, verifies every unit, checks the firewall from three network positions, and then signs
# in to the chat page and the intake app through Caddy in a real browser. The pass line is the last line printed.
# Stand-ins, named so nobody reads more into a pass than it shows: the sign-in provider (oidc_standin.py), the VPN client's "whois" (stubs/tailscale),
# the encrypted-disk answer (stubs/findmnt, stubs/lsblk), a bridge called tailscale0 for the VPN interface, Caddy's own CA instead of Let's Encrypt,
# and --skip-model, --skip-vpn-join. The real parts are install.sh, systemd, Caddy 2.11, nftables, Open WebUI, the intake app and Chromium.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
EVID="${1:-$(mktemp -d)}"; mkdir -p "$EVID"
NAME="firm-ai-test-$$"
IMAGE=firm-ai-test-ubuntu
dx() { docker exec -i "$NAME" "$@"; }
step() { printf '\n### %s\n' "$*"; }
fail() { printf 'FAIL: %s\n' "$*" >&2; docker logs "$NAME" >"$EVID/container.log" 2>&1 || true; exit 1; }
cleanup() { docker rm -f "$NAME" >/dev/null 2>&1 || true; }
[ -n "${KEEP:-}" ] || trap cleanup EXIT   # KEEP=1 leaves the container up to look at

docker build -q -t "$IMAGE" -f "$HERE/Dockerfile" "$HERE" >/dev/null
# privileged: systemd as init, nftables, network namespaces and a bridge all need it; the container is thrown away at the end.
docker run -d --name "$NAME" --privileged --cgroupns=host --tmpfs /run --tmpfs /run/lock \
  -v "$ROOT":/src:ro -v "$EVID":/evidence "$IMAGE" >/dev/null
for _ in $(seq 1 60); do state="$(dx systemctl is-system-running 2>/dev/null || true)"; [[ "$state" == running || "$state" == degraded ]] && break; sleep 1; done
dx systemctl is-system-running || true

step "The network: a bridge called tailscale0 with two staff laptops and the sign-in stand-in on it, and an outsider on another interface"
dx bash -s <<'IN'
set -euo pipefail
# Frames between two laptops on the bridge are not the server's input, but with the bridge filter module they would meet the server's forward rule.
sysctl -qw net.bridge.bridge-nf-call-iptables=0 net.bridge.bridge-nf-call-ip6tables=0 2>/dev/null || true
ip link add tailscale0 type bridge; ip addr add 100.64.0.1/24 dev tailscale0; ip link set tailscale0 up
for pair in "amara 100.64.0.2" "ben 100.64.0.3" "idp 100.64.0.9"; do
  set -- $pair
  ip netns add "$1"; ip link add "v-$1" type veth peer name "p-$1"; ip link set "v-$1" master tailscale0; ip link set "v-$1" up
  ip link set "p-$1" netns "$1"; ip -n "$1" addr add "$2/24" dev "p-$1"; ip -n "$1" link set "p-$1" up; ip -n "$1" link set lo up
  ip -n "$1" route add default via 100.64.0.1 2>/dev/null || true
done
ip netns add outsider; ip link add eth9 type veth peer name p-out; ip addr add 192.168.77.1/24 dev eth9; ip link set eth9 up
ip link set p-out netns outsider; ip -n outsider addr add 192.168.77.2/24 dev p-out; ip -n outsider link set p-out up; ip -n outsider link set lo up
IN
# The VPN client is installed but kept from starting: its daemon would take over the interface name tailscale0 that the bridge below stands in for.
dx systemctl mask tailscaled >/dev/null
dx mkdir -p /opt/test-stubs /etc/systemd/system/taxintake.service.d
docker cp "$HERE/stubs/." "$NAME:/opt/test-stubs/"
docker cp "$HERE/oidc_standin.py" "$NAME:/opt/test-stubs/oidc_standin.py"
# The stand-in sign-in provider runs in its own namespace on the bridge, so the server and both browsers reach it as 100.64.0.9.
dx bash -c 'ip netns exec idp systemd-run --unit=idp-standin --property=NetworkNamespacePath=/run/netns/idp python3 /opt/test-stubs/oidc_standin.py 100.64.0.9 5556 http://100.64.0.9:5556 >/dev/null'
# The intake app asks the VPN client who a caller is, and the disk tools about encryption; on this machine the stubs answer.
dx bash -c 'printf "[Service]\nEnvironment=PATH=/opt/test-stubs:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin\n" > /etc/systemd/system/taxintake.service.d/test-stubs.conf'
dx bash -c 'printf "stand-in-client-secret" > /root/oidc-secret'

INSTALL="bash /src/deploy/server/install.sh --config /src/deploy/server/tests/firm.conf --oidc-secret-file /root/oidc-secret --skip-model --skip-vpn-join"
step "Install, first run"
dx bash -c "$INSTALL" 2>&1 | tee "$EVID/install-run1.log" | tail -25
step "Wait until every service has finished starting (Open WebUI takes a while on its first start)"
wait_active() { for _ in $(seq 1 150); do dx systemctl is-active --quiet "$1" && return 0; sleep 2; done; dx journalctl -u "$1" --no-pager | tail -30; fail "$1 is not active"; }
for u in ollama taxintake firm-chat caddy nftables; do wait_active "$u"; done
# BREAK=idempotent and BREAK=firewall each damage one thing the test guards, to show the test fails; see README.
[ "${BREAK:-}" != idempotent ] || dx bash -c 'echo "# edited by hand" >> /etc/caddy/Caddyfile'
# What the second run must leave alone: the content, owner, mode and modification time of every file install.sh puts in place (the intake app's own config.json by
# content only, because the app writes it), and each service's InvocationID, which changes whenever a service is restarted.
snapshot() {
  dx bash -c 'cd /; for f in etc/systemd/system/{ollama,ollama-warm,taxintake,firm-chat,caddy}.service etc/caddy/Caddyfile etc/nftables.conf etc/firm-ai/firm-chat.env \
      etc/firm-ai/secrets/* usr/local/libexec/firm-ai/* usr/local/bin/ollama usr/local/bin/caddy opt/taxintake/app.sum; do
      stat -c "%n %Y %U:%G %a" "$f"; sha256sum "$f"; done; sha256sum var/lib/taxintake/config.json
      for u in ollama taxintake firm-chat caddy nftables; do echo "$u InvocationID=$(systemctl show -p InvocationID --value $u)"; done'
}
snapshot > "$EVID/state-before-run2.txt"
step "Install, second run"
dx bash -c "$INSTALL" 2>&1 | tee "$EVID/install-run2.log" | tail -25
snapshot > "$EVID/state-after-run2.txt"
diff "$EVID/state-before-run2.txt" "$EVID/state-after-run2.txt" > "$EVID/state-diff-run2.txt" || { cat "$EVID/state-diff-run2.txt"; fail "the second run changed a file or restarted a service"; }
[ "$(grep -c InvocationID "$EVID/state-after-run2.txt")" = 5 ] && [ "$(wc -l < "$EVID/state-after-run2.txt")" -gt 30 ] || fail "the state snapshot is incomplete"
echo "second run: every file and every service unchanged ($(grep -c . "$EVID/state-after-run2.txt") lines compared)"

step "Every service is active"
dx systemctl is-active ollama taxintake firm-chat caddy nftables | tee "$EVID/services-active.txt"

step "systemd-analyze verify on every unit install.sh wrote"
dx bash -c 'cd /etc/systemd/system && systemd-analyze verify ollama.service ollama-warm.service taxintake.service firm-chat.service caddy.service' 2>&1 | tee "$EVID/systemd-analyze-verify.txt"
[ ! -s "$EVID/systemd-analyze-verify.txt" ] || fail "systemd-analyze verify printed problems"
echo "verify: clean"

step "Ollama listens on 127.0.0.1 only, with the settings the plan names"
for _ in $(seq 1 60); do ports="$(dx bash -c 'ss -ltnH')"; [[ "$ports" == *"127.0.0.1:8080 "* ]] && break; sleep 2; done   # the chat page binds a while after its unit is active
dx bash -c 'ss -ltnH' | tee "$EVID/listening.txt"
dx systemctl show ollama -p Environment | tee "$EVID/ollama-env.txt"
grep -q "OLLAMA_NUM_PARALLEL=4" "$EVID/ollama-env.txt" && grep -q "OLLAMA_HOST=127.0.0.1:11434" "$EVID/ollama-env.txt" && grep -q "OLLAMA_KEEP_ALIVE=12h" "$EVID/ollama-env.txt" || fail "ollama settings"
for port in 11434 8444 8445 8080; do
  grep -qE "^LISTEN +[0-9]+ +[0-9]+ +127\.0\.0\.1:$port " "$EVID/listening.txt" || fail "nothing listens on 127.0.0.1:$port"
  [ -z "$(grep -E "[ :]$port " "$EVID/listening.txt" | grep -v "127\.0\.0\.1:$port ")" ] || fail "port $port also listens beyond 127.0.0.1"
done
echo "11434, 8444, 8445 and 8080 listen on 127.0.0.1 only"

step "The chat page's offline mode and audit level, read from the running page"
pid="$(dx systemctl show -p MainPID --value firm-chat)"
dx bash -c "tr '\\0' '\\n' < /proc/$pid/environ | sed -E 's/^(OAUTH_CLIENT_SECRET|WEBUI_SECRET_KEY)=.*/\\1=(hidden)/'" > "$EVID/firm-chat-process-env.txt"
grep -qx "OFFLINE_MODE=True" "$EVID/firm-chat-process-env.txt" && grep -qx "HF_HUB_OFFLINE=1" "$EVID/firm-chat-process-env.txt" && grep -qx "AUDIT_LOG_LEVEL=METADATA" "$EVID/firm-chat-process-env.txt" \
  || fail "the chat page is not running in offline mode at metadata audit level"
echo "firm-chat process: OFFLINE_MODE=True, HF_HUB_OFFLINE=1, AUDIT_LOG_LEVEL=METADATA"

step "Firewall: 443 and 8443 only from tailscale0"
[ "${BREAK:-}" != firewall ] || dx bash -c "sed -i 's/iifname \"tailscale0\" tcp dport/tcp dport/' /etc/nftables.conf && nft -f /etc/nftables.conf"
dx nft list table inet firm_ai | tee "$EVID/nft-ruleset.txt" >/dev/null
probe() { dx ip netns exec "$1" bash -c "timeout 4 bash -c 'exec 3<>/dev/tcp/$2/$3' 2>/dev/null && echo open || echo blocked"; }
{
  echo "amara (VPN) -> 100.64.0.1:443   $(probe amara 100.64.0.1 443)"
  echo "amara (VPN) -> 100.64.0.1:8443  $(probe amara 100.64.0.1 8443)"
  echo "amara (VPN) -> 100.64.0.1:8444  $(probe amara 100.64.0.1 8444)"
  echo "amara (VPN) -> 100.64.0.1:11434 $(probe amara 100.64.0.1 11434)"
  echo "outsider    -> 192.168.77.1:443 $(probe outsider 192.168.77.1 443)"
  echo "outsider    -> 192.168.77.1:8443 $(probe outsider 192.168.77.1 8443)"
} | tee "$EVID/firewall-probes.txt"
grep -q "amara (VPN) -> 100.64.0.1:443   open" "$EVID/firewall-probes.txt" && grep -q "100.64.0.1:8443  open" "$EVID/firewall-probes.txt" || fail "VPN side blocked"
[ "$(grep -c ' blocked$' "$EVID/firewall-probes.txt")" = 4 ] || fail "a port that should be closed answered"

step "The Caddy certificate comes from Caddy's local CA"
dx bash -c 'cat /var/lib/caddy/caddy/pki/authorities/local/root.crt' > "$EVID/caddy-local-root.crt"
dx bash -c 'ip netns exec amara curl -sS --resolve intake.firm.test:443:100.64.0.1 --cacert /var/lib/caddy/caddy/pki/authorities/local/root.crt -o /dev/null -w "intake over TLS: %{http_code} verify=%{ssl_verify_result}\n" https://intake.firm.test/' | tee "$EVID/tls-check.txt"
grep -q "verify=0" "$EVID/tls-check.txt" || fail "the certificate does not verify against Caddy's CA"

step "Browser: both apps through Caddy"
dx bash -c 'python3.12 -m venv /opt/test-venv && /opt/test-venv/bin/pip install -q playwright pyotp && /opt/test-venv/bin/playwright install --with-deps chromium >/dev/null 2>&1' || fail "could not install the test browser"
dx bash -c 'cd /tmp && EVIDENCE=/evidence /opt/test-venv/bin/python /src/deploy/server/tests/browser_test.py' 2>&1 | tee "$EVID/browser-test.log"
step "The chat page's audit log (checked after the browser walk-through): the changes people made are recorded with who and what, and no request or response body"
dx cat /var/lib/firm-chat/audit.log > "$EVID/chat-audit.log"
grep -q "ben@firm.test" "$EVID/chat-audit.log" || fail "the audit log has no entry for ben's changes"
python3 - "$EVID/chat-audit.log" <<'PY' || fail "the audit log holds request or response bodies"
import json, sys
entries = [json.loads(line) for line in open(sys.argv[1])]
assert entries, "no entries"
missing = [e.get("request_uri") for e in entries if not (e.get("user") or {}).get("email") or not e.get("request_uri")]
assert not missing, f"entries without a person or a request: {missing}"
# At metadata level the entry names the person, request and answer; the two body fields exist and stay empty.
bodies = [e["request_uri"] for e in entries if e.get("request_object") or e.get("response_object")]
assert not bodies, f"bodies recorded for {bodies}"
print(f"audit log: {len(entries)} entries (changing requests only at this level), each with the person's email and the request, none with a request or response body")
PY
echo "PASS: install twice, units verified, firewall and both apps through Caddy"
