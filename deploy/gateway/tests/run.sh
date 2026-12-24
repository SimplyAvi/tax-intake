#!/bin/bash
# The gateway's test. From the repository root:  deploy/gateway/tests/run.sh [EVIDENCE_DIR]
# Renders the configuration from tests/gateway.conf, starts Headscale 0.29.9 with it next to the sign-in stand-in (deploy/server/tests/oidc_standin.py) and
# checks that Headscale starts only because the provider answered, loads the policy, serves its built-in relay, then starts Headplane against it.
# What it does not do: join real devices (TAI-54's lab did, with this policy's shape: staff on 443, administrators on 443 and 8443), or run Caddy or NAT.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; GW="$HERE/.."; ROOT="$GW/../.."
EVID="${1:-$(mktemp -d)}"; mkdir -p "$EVID"
W="$(mktemp -d)"; ID=$$
NET="gw-test-$ID"; OIDC="oidc"; HS="gw-hs-$ID"; HP="gw-hp-$ID"; OIDC_C="gw-oidc-$ID"
cleanup() { docker rm -f "$HS" "$HP" "$OIDC_C" >/dev/null 2>&1 || true; docker network rm "$NET" >/dev/null 2>&1 || true; rm -rf "$W"; }
trap cleanup EXIT
fail() { echo "FAIL: $*" >&2; docker logs "$HS" > "$EVID/gateway-headscale.log" 2>&1 || true; exit 1; }
HSI=headscale/headscale:v0.29.9; HPI=ghcr.io/tale/headplane:0.8.3

"$GW/render.py" --config "$HERE/gateway.conf" --out "$W/out" >/dev/null
# BREAK=staff-8443 lets staff reach 8443 in the rendered policy, and the run must fail.
[ "${BREAK:-}" != staff-8443 ] || sed -i.bak 's/"src": \["group:admins"\], "dst": \["tag:aiserver:8443"/"src": ["group:staff", "group:admins"], "dst": ["tag:aiserver:8443"/' "$W/out/policy.hujson"
printf 'stand-in-client-secret' > "$W/out/secrets/oidc-client-secret"
docker network create "$NET" >/dev/null
docker run -d --name "$OIDC_C" --network "$NET" --network-alias "$OIDC" -v "$ROOT/deploy/server/tests/oidc_standin.py:/s.py:ro" python:3.12-slim \
  bash -c 'pip install -q pyjwt cryptography && exec python /s.py 0.0.0.0 5556 http://oidc:5556' >/dev/null
for _ in $(seq 1 60); do docker exec "$OIDC_C" python -c "import urllib.request as u;u.urlopen('http://oidc:5556/.well-known/openid-configuration')" >/dev/null 2>&1 && break; sleep 1; done

echo "### Headscale, started with the rendered configuration"
docker run -d --name "$HS" --network "$NET" --network-alias headscale \
  -v "$W/out/headscale-config.yaml:/etc/headscale/config.yaml:ro" -v "$W/out/policy.hujson:/etc/headscale/policy.hujson:ro" \
  -v "$W/out/data/extra-records.json:/var/lib/headscale/extra-records.json" -v "$W/out/secrets/oidc-client-secret:/run/secrets/oidc_client_secret:ro" \
  "$HSI" serve >/dev/null
for _ in $(seq 1 40); do docker exec "$HS" headscale users list >/dev/null 2>&1 && break; sleep 1; done
docker exec "$HS" headscale users list || fail "Headscale did not start"
docker logs "$HS" > "$EVID/gateway-headscale.log" 2>&1
grep -qi "embedded DERP\|derp" "$EVID/gateway-headscale.log" || fail "the built-in relay did not start"

echo "### The policy loads and names the two groups"
docker exec "$HS" headscale policy check -f /etc/headscale/policy.hujson | tee "$EVID/gateway-policy-check.txt"
docker exec "$HS" headscale policy get > "$EVID/gateway-policy-loaded.json"
grep -q '"tag:aiserver:8443"' "$EVID/gateway-policy-loaded.json" || fail "the loaded policy has no 8443 rule"
python3 - "$EVID/gateway-policy-loaded.json" <<'PY'
import json, re, sys
raw = open(sys.argv[1]).read()
rules = json.loads(re.sub(r",(\s*[}\]])", r"\1", re.sub(r"^\s*//.*$", "", raw, flags=re.M)))["acls"]
by_dst = {}
for r in rules:
    for d in r["dst"]:
        by_dst.setdefault(d, set()).update(r["src"])
assert by_dst["tag:aiserver:443"] == {"group:staff", "group:admins"}, by_dst
assert by_dst["tag:aiserver:8443"] == {"group:admins"}, by_dst
assert not [d for d in by_dst if d.startswith("tag:aiserver") and d not in ("tag:aiserver:443", "tag:aiserver:8443")], by_dst
print("policy: staff reach tag:aiserver:443 only; administrators also 8443 and the gateway's Headplane port")
PY

echo "### The relay and the control server answer inside the gateway's network"
docker run --rm --network "$NET" curlimages/curl -fsS http://headscale:8080/health | tee "$EVID/gateway-health.txt"; echo
docker run --rm --network "$NET" curlimages/curl -fsS -o /dev/null -w "relay probe: %{http_code}\n" http://headscale:8080/derp/probe | tee -a "$EVID/gateway-health.txt"

echo "### Headplane starts against this Headscale with the rendered configuration"
docker exec "$HS" headscale apikeys create --expiration 1h 2>/dev/null | tail -1 | tr -d '\r\n' > "$W/out/secrets/headscale-api-key"
printf 'abcdefghijklmnopqrstuvwxyz012345' > "$W/out/secrets/headplane-cookie-secret"
docker run -d --name "$HP" --network "$NET" --network-alias headplane \
  -v "$W/out/headplane-config.yaml:/etc/headplane/config.yaml:ro" -v "$W/out/headscale-config.yaml:/etc/headscale/config.yaml:ro" \
  -v "$W/out/secrets/oidc-client-secret:/run/secrets/oidc_client_secret:ro" -v "$W/out/secrets/headplane-cookie-secret:/run/secrets/headplane_cookie_secret:ro" \
  -v "$W/out/secrets/headscale-api-key:/run/secrets/headscale_api_key:ro" -v /var/run/docker.sock:/var/run/docker.sock:ro "$HPI" >/dev/null
for _ in $(seq 1 40); do docker run --rm --network "$NET" curlimages/curl -s -o /dev/null http://headplane:3000/admin/ 2>/dev/null && break; sleep 2; done
docker run --rm --network "$NET" curlimages/curl -s -o /dev/null -w "headplane /admin/: %{http_code}\n" http://headplane:3000/admin/ | tee "$EVID/gateway-headplane.txt"
grep -q "headplane /admin/: [23]" "$EVID/gateway-headplane.txt" || { docker logs "$HP" | tail -20; fail "Headplane did not answer"; }

echo "### Headscale refuses to start without its sign-in provider (the OIDC check is real)"
docker stop "$OIDC_C" >/dev/null; docker rm -f "$HS" >/dev/null
set +e
docker run --rm --name "$HS" --network "$NET" -v "$W/out/headscale-config.yaml:/etc/headscale/config.yaml:ro" -v "$W/out/policy.hujson:/etc/headscale/policy.hujson:ro" \
  -v "$W/out/data/extra-records.json:/var/lib/headscale/extra-records.json" -v "$W/out/secrets/oidc-client-secret:/run/secrets/oidc_client_secret:ro" "$HSI" serve > "$EVID/gateway-no-oidc.log" 2>&1
code=$?; set -e
[ "$code" != 0 ] || fail "Headscale started although its sign-in provider was down"
grep -i "oidc" "$EVID/gateway-no-oidc.log" | head -3
echo "gateway: ok"
