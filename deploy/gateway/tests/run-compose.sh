#!/bin/bash
# The whole gateway, started the way README steps 3 to 4 start it and used the way people use it. From the repository root:
#   deploy/gateway/tests/run-compose.sh [EVIDENCE_DIR]
# Renders the files from tests/gateway-e2e.conf, runs the README's start order and key commands with the sign-in stand-in (deploy/server/tests/oidc_standin.py),
# puts Caddy on its own local CA instead of Let's Encrypt, joins two laptops (amara, an administrator; ben, ordinary staff) through that Caddy, and checks that
# amara reaches Headplane over HTTPS on the gateway's VPN address and ben does not, then deletes ben's device. Stand-ins: the sign-in provider, Caddy's local CA, a Docker network for the
# internet. Names are looked up through each laptop's own VPN resolver. The AI server is a client container running install.sh's join command with two plain listeners. Not covered: real certificates, the NAT (deploy/aws), install.sh itself.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; GW="$HERE/.."; ROOT="$GW/../.."
EVID="${1:-$(mktemp -d)}"; mkdir -p "$EVID"
W="$(mktemp -d)"; ID=$$; P="gwe2e$ID"; NET="$P-net"; OUT="$W/out"
OIDC_C="$P-oidc"; AMARA="$P-amara"; BEN="$P-ben"
TSI=tailscale/tailscale:v1.106.6
dc() { (cd "$OUT" && COMPOSE_PROJECT_NAME="$P" docker compose -f docker-compose.yml -f docker-compose.test.yml "$@"); }
cleanup() { dc down -v --rmi local >/dev/null 2>&1 || true; docker rm -f "$OIDC_C" "$AMARA" "$BEN" "$P-ai" >/dev/null 2>&1 || true; docker network rm "$NET" >/dev/null 2>&1 || true; rm -rf "$W"; }
trap cleanup EXIT
fail() { echo "FAIL: $*" >&2; dc logs --no-color > "$EVID/compose-e2e-logs.txt" 2>&1 || true; exit 1; }

CONF="$W/gateway.conf"; cp "$HERE/gateway-e2e.conf" "$CONF"
# BREAK=keep-device skips the leaver's device deletion and BREAK=no-render-again skips the second render; each must fail its own check. BREAK=staff-8443 lets everyone signed in reach 8443; BREAK=staff-headplane lets everyone signed in reach Headplane's HTTPS port. The run must refuse both.
render() {
  "$GW/render.py" --config "$CONF" --out "$OUT" >/dev/null
  BREAK="${BREAK:-}" python3 - "$OUT/policy.hujson" <<'PY'
import os, sys
p = sys.argv[1]; s = open(p).read(); b = os.environ["BREAK"]
if b == "staff-8443":
    s = s.replace('"src": ["group:admins"], "dst": ["tag:aiserver:8443"', '"src": ["autogroup:member"], "dst": ["tag:aiserver:8443"')
elif b == "staff-headplane":
    s = s.replace('  ],\n}', '    {"action": "accept", "src": ["autogroup:member"], "dst": ["tag:gateway:443"]},\n  ],\n}')
open(p, "w").write(s)
PY
}
render
mkdir -p "$OUT/test-ca"; : > "$OUT/test-ca/root.crt"
# Test overrides only: nothing is published on the machine, Caddy uses its own CA for the VPN name (which the compose network answers), and the gateway's VPN
# client trusts that CA. The rendered files are otherwise the ones a firm would run.
printf '{\n\tauto_https disable_redirects\n}\n\nvpn.firm.test {\n\ttls internal\n\treverse_proxy headscale:8080\n}\n' > "$OUT/Caddyfile.test"
cat > "$OUT/docker-compose.test.yml" <<YML
services:
  headscale: {ports: !reset []}
  caddy:
    ports: !reset []
    volumes: ["./Caddyfile.test:/etc/caddy/Caddyfile:ro"]
    networks: {default: {aliases: [vpn.firm.test]}}
  tailscale:
    environment: {SSL_CERT_FILE: /ca/root.crt}
    volumes: ["./test-ca/root.crt:/ca/root.crt:ro"]
networks: {default: {name: $NET, external: true}}
YML
docker network create "$NET" >/dev/null
docker run -d --name "$OIDC_C" --network "$NET" --network-alias oidc -v "$ROOT/deploy/server/tests/oidc_standin.py:/s.py:ro" python:3.12-slim \
  bash -c 'pip install -q pyjwt cryptography && exec python /s.py 0.0.0.0 5556 http://oidc:5556' >/dev/null
for _ in $(seq 1 60); do docker exec "$OIDC_C" python -c "import urllib.request as u;u.urlopen('http://oidc:5556/.well-known/openid-configuration')" >/dev/null 2>&1 && break; sleep 1; done

echo "### README step 4: the secrets, then headscale and caddy first"
printf 'stand-in-client-secret' > "$OUT/secrets/oidc-client-secret"
printf 'abcdefghijklmnopqrstuvwxyz012345' > "$OUT/secrets/headplane-cookie-secret"
dc up -d headscale caddy >/dev/null 2>&1
for _ in $(seq 1 40); do dc exec -T headscale headscale users list >/dev/null 2>&1 && break; sleep 1; done
dc exec -T headscale headscale users list >/dev/null || fail "Headscale did not start"
for _ in $(seq 1 60); do dc exec -T caddy cat /data/caddy/pki/authorities/local/root.crt > "$OUT/test-ca/root.crt" 2>/dev/null && [ -s "$OUT/test-ca/root.crt" ] && break; sleep 1; done
[ -s "$OUT/test-ca/root.crt" ] || fail "Caddy made no local CA"
echo "### README step 4: the two keys (a tagged key needs no user), then everything"
dc exec -T headscale headscale apikeys create | tail -1 | tr -d '\r\n' > "$OUT/secrets/headscale-api-key"
dc exec -T headscale headscale preauthkeys create --tags tag:gateway --expiration 1h | tail -1 | tr -d '\r\n' > "$OUT/secrets/gateway-authkey"
[ -s "$OUT/secrets/headscale-api-key" ] && [ -s "$OUT/secrets/gateway-authkey" ] || fail "a key was not made"
dc up -d --build > "$EVID/compose-up.txt" 2>&1 || { tail -20 "$EVID/compose-up.txt"; fail "docker compose up failed"; }
nodes() { dc exec -T headscale headscale nodes list -o json 2>/dev/null; }
for _ in $(seq 1 60); do n="$(nodes)"; grep -q '"given_name": *"gateway"' <<<"$n" && break; sleep 2; done
nodes > "$EVID/compose-nodes-gateway.json"; grep -q '"given_name": *"gateway"' "$EVID/compose-nodes-gateway.json" || fail "the gateway's own VPN client did not join"
GWIP="$(python3 - "$EVID/compose-nodes-gateway.json" <<'PY'
import json, sys
n = next(n for n in json.load(open(sys.argv[1])) if n["given_name"] == "gateway")
assert "tag:gateway" in (n.get("tags") or n.get("forced_tags") or []), n
print(next(a for a in n["ip_addresses"] if "." in a))
PY
)"
echo "gateway joined as tag:gateway at $GWIP"

echo "### README step 5: the AI server's key, and the join command install.sh runs, with two plain listeners standing in for its pages"
# Reads install.sh's --accept-dns/--ssh/--reset flags and fails if install.sh passes --advertise-tags; the login server, key file and hostname are this test's own.
JOIN_FLAGS="$(grep -o -e '--accept-dns=[a-z]* --ssh=false --reset' "$ROOT/deploy/server/install.sh" | head -1)"
[ -n "$JOIN_FLAGS" ] || fail "install.sh's join flags were not found"
grep -q -e '--advertise-tags' "$ROOT/deploy/server/install.sh" && fail "install.sh asks for a tag its key already gives" || true
dc exec -T headscale headscale preauthkeys create --tags tag:aiserver --expiration 1h | tail -1 | tr -d '\r\n' > "$OUT/secrets/aiserver-authkey"
AI="$P-ai"
docker run -d --name "$AI" --network "$NET" --cap-add NET_ADMIN --device /dev/net/tun -e TS_USERSPACE=false -e SSL_CERT_FILE=/ca/root.crt -v "$OUT/test-ca/root.crt:/ca/root.crt:ro" \
  -v "$OUT/secrets/aiserver-authkey:/k:ro" -e JOIN_FLAGS="$JOIN_FLAGS" --entrypoint sh "$TSI" -c 'tailscaled --state=mem: & sleep 3
  tailscale up --login-server https://vpn.firm.test --auth-key file:/k --hostname aiserver $JOIN_FLAGS
  for p in 443 8443; do (while true; do printf "HTTP/1.0 200 OK\r\n\r\nport $p\r\n" | nc -l -p $p; done) & done; wait' >/dev/null
for _ in $(seq 1 40); do n="$(nodes)"; grep -q '"given_name": *"aiserver"' <<<"$n" && break; sleep 2; done
nodes > "$EVID/compose-nodes-ai.json"
AIIP="$(python3 - "$EVID/compose-nodes-ai.json" <<'PY' || { docker logs "$AI" | tail -15; fail "the AI server did not join with install.sh's flags"; }
import json, sys
n = next(n for n in json.load(open(sys.argv[1])) if n["given_name"] == "aiserver")
assert "tag:aiserver" in (n.get("tags") or n.get("forced_tags") or []), n
print(next(a for a in n["ip_addresses"] if "." in a))
PY
)"
echo "AI server joined as tag:aiserver at $AIIP"

echo "### README steps 4 and 5: set both addresses from the node list, render again into the same folder, then docker compose up -d and restart headscale"
sed -i.bak "s/^GATEWAY_VPN_IP=.*/GATEWAY_VPN_IP=$GWIP/; s/^AISERVER_VPN_IP=.*/AISERVER_VPN_IP=$AIIP/" "$CONF"
[ "${BREAK:-}" = no-render-again ] || render
dc up -d >/dev/null 2>&1 || fail "docker compose up -d failed after rendering again"
dc restart headscale >/dev/null 2>&1
for _ in $(seq 1 40); do dc exec -T headscale headscale users list >/dev/null 2>&1 && break; sleep 1; done

echo "### Two laptops sign in through Caddy with the stand-in provider"
join() { # join NAME WHO
  docker run -d --name "$P-$1" --network "$NET" --cap-add NET_ADMIN --device /dev/net/tun -e TS_USERSPACE=false -e TS_HOSTNAME="laptop-$1" \
    -e TS_EXTRA_ARGS="--login-server=https://vpn.firm.test" -e SSL_CERT_FILE=/ca/root.crt -v "$OUT/test-ca/root.crt:/ca/root.crt:ro" "$TSI" >/dev/null
  local url=""
  for _ in $(seq 1 40); do url="$(docker logs "$P-$1" 2>&1 | grep -o 'https*://[^ ]*/register/[A-Za-z0-9_-]*' | head -1 || true)"; [ -z "$url" ] || break; sleep 1; done
  [ -n "$url" ] || { docker logs "$P-$1" | tail -15; fail "the VPN client for $1 printed no sign-in address"; }
  docker run --rm --network "$NET" -v "$HERE/join_via_standin.py:/j.py:ro" python:3.12-slim python /j.py "$url" "$2" | tee -a "$EVID/compose-joins.txt"
}
: > "$EVID/compose-joins.txt"
join amara amara; join ben ben
for _ in $(seq 1 40); do n="$(nodes)"; grep -q laptop-amara <<<"$n" && grep -q laptop-ben <<<"$n" && break; sleep 2; done
nodes > "$EVID/compose-nodes.json"; grep -q laptop-amara "$EVID/compose-nodes.json" && grep -q laptop-ben "$EVID/compose-nodes.json" || fail "a laptop did not join"


: > "$EVID/compose-reach.txt"
echo "### The names people type, answered by the VPN's own resolver (MagicDNS) on each laptop"
lookup() { local a=""; for _ in $(seq 1 15); do a="$(docker exec "$P-$1" nslookup "$2" 100.100.100.100 2>/dev/null | awk '/^Address/ && !/100\.100\.100\.100/ {print $NF}' | tail -1)"; [ -z "$a" ] || break; sleep 2; done; echo "$a"; }
: > "$EVID/compose-names.txt"
for who in amara ben; do
  for pair in "vpnadmin.firm.test $GWIP" "intake.firm.test $AIIP" "chat.firm.test $AIIP"; do
    set -- $pair; got="$(lookup $who "$1")"; echo "$who: $1 -> ${got:-none}" | tee -a "$EVID/compose-names.txt"
    [ "$got" = "$2" ] || fail "$who's resolver answered ${got:-nothing} for $1, expected $2"
  done
done
HPN="$(lookup amara vpnadmin.firm.test)"

echo "### Over the VPN: both reach the AI server's 443"
page() { docker run --rm --network "container:$P-$1" curlimages/curl -s -m 6 "http://$AIIP:$2/" 2>/dev/null || true; }
for who in amara ben; do r=""; for _ in $(seq 1 10); do r="$(page $who 443)"; [[ "$r" == *"port 443"* ]] && break; sleep 2; done; echo "$who -> AI server 443: ${r:-none}" | tee -a "$EVID/compose-reach.txt"; [[ "$r" == *"port 443"* ]] || fail "$who could not reach the AI server's 443"; done

echo "### Over the VPN: the administrator reaches Headplane on the gateway's HTTPS port; ordinary staff do not (ben's tunnel works, shown above)"
reach() { docker run --rm --network "container:$P-$1" curlimages/curl -sk -m 8 --resolve "vpnadmin.firm.test:443:$HPN" -o /dev/null -w "%{http_code}" https://vpnadmin.firm.test/admin/ 2>/dev/null || true; }
a=""; for _ in $(seq 1 20); do a="$(reach amara)"; [[ "$a" == 30* ]] && break; sleep 3; done
b=""; for _ in $(seq 1 5); do b="$(reach ben)"; [ -z "$b" ] || [ "$b" = 000 ] || break; sleep 3; done
{ echo "amara (administrator) -> https://vpnadmin.firm.test/admin/ at $HPN: ${a:-none}"; echo "ben (staff)           -> https://vpnadmin.firm.test/admin/ at $HPN: ${b:-none}"; } | tee -a "$EVID/compose-reach.txt"
[[ "$a" == 30* ]] || fail "the administrator could not reach Headplane over the VPN"
[ -z "$b" ] || [ "$b" = 000 ] || fail "ordinary staff reached Headplane (status $b)"

echo "### Over the VPN: only the administrator reaches 8443"
a8="$(page amara 8443)"; b8="$(page ben 8443)"
echo "amara -> AI server 8443: ${a8:-none}" | tee -a "$EVID/compose-reach.txt"; echo "ben   -> AI server 8443: ${b8:-none}" | tee -a "$EVID/compose-reach.txt"
[[ "$a8" == *"port 8443"* ]] || fail "the administrator could not reach 8443"
[ -z "$b8" ] || fail "ordinary staff reached 8443"

echo "### Someone leaves: an administrator deletes ben's device (Headplane's delete is this Headscale call) and his access to 443 stops"
BID="$(nodes | python3 -c "import json,sys; print(next(n['id'] for n in json.load(sys.stdin) if n['given_name']=='laptop-ben'))")"
[ "${BREAK:-}" = keep-device ] || dc exec -T headscale headscale nodes delete --identifier "$BID" --force >/dev/null 2>&1 || fail "ben's device was not deleted"
# Three empty answers in a row, so one dropped request cannot pass for a refusal.
r="still"; n=0; for _ in $(seq 1 30); do r="$(page ben 443)"; if [ -z "$r" ]; then n=$((n+1)); [ "$n" -ge 3 ] && break; else n=0; fi; sleep 2; done
echo "ben -> AI server 443 after deletion: ${r:-none}" | tee -a "$EVID/compose-reach.txt"
[ "$n" -ge 3 ] || fail "a deleted device still reached the AI server"
echo "gateway-compose: ok"
