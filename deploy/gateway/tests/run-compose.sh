#!/bin/bash
# The whole gateway, started the way README steps 3 to 4 start it and used the way people use it. From the repository root:
#   deploy/gateway/tests/run-compose.sh [EVIDENCE_DIR]
# Renders the files from tests/gateway-e2e.conf, runs the README's start order and key commands with the sign-in stand-in (deploy/server/tests/oidc_standin.py),
# puts Caddy on its own local CA instead of Let's Encrypt, joins two laptops (amara, an administrator; ben, ordinary staff) through that Caddy, and checks that
# amara reaches Headplane over HTTPS on the gateway's VPN address and ben does not. Stand-ins: the sign-in provider, Caddy's local CA, a Docker network for the
# internet, and --resolve for the name that MagicDNS answers. Not covered: real certificates, the NAT (deploy/aws), the AI server joining.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; GW="$HERE/.."; ROOT="$GW/../.."
EVID="${1:-$(mktemp -d)}"; mkdir -p "$EVID"
W="$(mktemp -d)"; ID=$$; P="gwe2e$ID"; NET="$P-net"; OUT="$W/out"
OIDC_C="$P-oidc"; AMARA="$P-amara"; BEN="$P-ben"
TSI=tailscale/tailscale:v1.106.6
dc() { (cd "$OUT" && COMPOSE_PROJECT_NAME="$P" docker compose -f docker-compose.yml -f docker-compose.test.yml "$@"); }
cleanup() { dc down -v --rmi local >/dev/null 2>&1 || true; docker rm -f "$OIDC_C" "$AMARA" "$BEN" >/dev/null 2>&1 || true; docker network rm "$NET" >/dev/null 2>&1 || true; rm -rf "$W"; }
trap cleanup EXIT
fail() { echo "FAIL: $*" >&2; dc logs --no-color > "$EVID/compose-e2e-logs.txt" 2>&1 || true; exit 1; }

"$GW/render.py" --config "$HERE/gateway-e2e.conf" --out "$OUT" >/dev/null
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

echo "### Over the VPN: the administrator reaches Headplane on the gateway's HTTPS port; ordinary staff do not"
reach() { docker run --rm --network "container:$P-$1" curlimages/curl -sk -m 8 --resolve "vpnadmin.firm.test:443:$GWIP" -o /dev/null -w "%{http_code}" https://vpnadmin.firm.test/admin/ 2>/dev/null || true; }
a=""; for _ in $(seq 1 20); do a="$(reach amara)"; [[ "$a" == 30* ]] && break; sleep 3; done
b="$(reach ben)"
{ echo "amara (administrator) -> https://vpnadmin.firm.test/admin/ at $GWIP: ${a:-none}"; echo "ben (staff)           -> https://vpnadmin.firm.test/admin/ at $GWIP: ${b:-none}"; } | tee "$EVID/compose-reach.txt"
[[ "$a" == 30* ]] || fail "the administrator could not reach Headplane over the VPN"
[ -z "$b" ] || [ "$b" = 000 ] || fail "ordinary staff reached Headplane (status $b)"
echo "gateway-compose: ok"
