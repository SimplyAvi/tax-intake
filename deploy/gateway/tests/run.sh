#!/bin/bash
# The gateway's test. From the repository root:  deploy/gateway/tests/run.sh [EVIDENCE_DIR]
# Renders the configuration from tests/gateway.conf, starts Headscale 0.29.9 with it next to the sign-in stand-in (deploy/server/tests/oidc_standin.py) and
# checks that Headscale starts only because the provider answered, loads the policy, serves its built-in relay, then starts Headplane against it.
# It also lets three VPN clients try to join through the stand-in: only the person in the allowed group and domain is admitted.
# What it does not do: run the public Caddy or the compose project as a whole (the second Caddy is run in Headplane's network), the NAT (deploy/aws), or reach a real Microsoft or Google sign-in.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; GW="$HERE/.."; ROOT="$GW/../.."
EVID="${1:-$(mktemp -d)}"; mkdir -p "$EVID"
W="$(mktemp -d)"; ID=$$
NET="gw-test-$ID"; OIDC="oidc"; HS="gw-hs-$ID"; HP="gw-hp-$ID"; OIDC_C="gw-oidc-$ID"; TS="gw-ts-$ID"; CV="gw-caddyvpn-$ID"; CIMG="gw-caddy-test-$ID"
cleanup() { docker rm -f "$CV" "$HS" "$HP" "$OIDC_C" "$TS-amara" "$TS-ben" "$TS-mallory" >/dev/null 2>&1 || true; docker network rm "$NET" >/dev/null 2>&1 || true; docker rmi -f "$CIMG" >/dev/null 2>&1 || true; rm -rf "$W"; }
trap cleanup EXIT
fail() { echo "FAIL: $*" >&2; docker logs "$HS" > "$EVID/gateway-headscale.log" 2>&1 || true; exit 1; }
HSI=headscale/headscale:v0.29.9; HPI=ghcr.io/tale/headplane:0.8.3

"$GW/render.py" --config "$HERE/gateway.conf" --out "$W/out" >/dev/null
echo "### The compose project parses, publishes only 443 and 3478/udp, and mounts no Docker socket"
(cd "$W/out" && docker compose config --format json) > "$EVID/gateway-compose.json"
python3 - "$EVID/gateway-compose.json" <<'PY'
import json, sys
c = json.load(open(sys.argv[1]))
assert sorted(c["services"]) == ["caddy", "caddy-vpn", "headplane", "headscale", "tailscale"], sorted(c["services"])
published = sorted(f'{p["published"]}/{p["protocol"]}' for svc in c["services"].values() for p in svc.get("ports", []))
assert published == ["3478/udp", "443/tcp"], published
mounts = [v["source"] for svc in c["services"].values() for v in svc.get("volumes", []) if "docker.sock" in v.get("source", "")]
assert not mounts, mounts
print("compose: services", sorted(c["services"]), "published", published, "no Docker socket")
PY

# BREAK=staff-8443 lets every signed-in person reach 8443 in the rendered policy, and the run must fail.
[ "${BREAK:-}" != staff-8443 ] || sed -i.bak 's/"src": \["group:admins"\], "dst": \["tag:aiserver:8443"/"src": ["autogroup:member"], "dst": ["tag:aiserver:8443"/' "$W/out/policy.hujson"
# BREAK=any-group takes the group limit out of the rendered configuration, and the run must fail because ben joins.
[ "${BREAK:-}" != any-group ] || sed -i.bak '/allowed_groups:/,/^    - /d' "$W/out/headscale-config.yaml"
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
assert by_dst["tag:aiserver:443"] == {"autogroup:member"}, by_dst
assert by_dst["tag:aiserver:8443"] == {"group:admins"}, by_dst
assert by_dst["tag:gateway:443"] == {"group:admins"}, by_dst
assert "tag:gateway:3000" not in by_dst, by_dst
assert not [d for d in by_dst if d.startswith("tag:aiserver") and d not in ("tag:aiserver:443", "tag:aiserver:8443")], by_dst
print("policy: everyone signed in reaches tag:aiserver:443 only; administrators also 8443 and the gateway's Headplane HTTPS port")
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
  -v "$W/out/secrets/headscale-api-key:/run/secrets/headscale_api_key:ro" "$HPI" >/dev/null
for _ in $(seq 1 40); do docker run --rm --network "container:$HP" curlimages/curl -s -o /dev/null http://127.0.0.1:3000/admin/ 2>/dev/null && break; sleep 2; done
docker run --rm --network "container:$HP" curlimages/curl -s -o /dev/null -w "headplane /admin/: %{http_code}\n" http://127.0.0.1:3000/admin/ | tee "$EVID/gateway-headplane.txt"
grep -q "headplane /admin/: [23]" "$EVID/gateway-headplane.txt" || { docker logs "$HP" | tail -20; fail "Headplane did not answer"; }

echo "### Headplane over HTTPS: the second Caddy (built with the Route 53 module) in Headplane's network answers on 443; its sign-in return address is https"
docker build -q -t "$CIMG" -f "$W/out/Dockerfile.caddy" "$W/out" >/dev/null
docker run -d --name "$CV" --network "container:$HP" -v "$W/out/Caddyfile.vpn:/etc/caddy/Caddyfile:ro" "$CIMG" >/dev/null
HPIP="$(docker inspect -f "{{(index .NetworkSettings.Networks \"$NET\").IPAddress}}" "$HP")"
for _ in $(seq 1 30); do docker run --rm --network "$NET" curlimages/curl -sk --resolve "vpnadmin.firm.test:443:$HPIP" -o /dev/null https://vpnadmin.firm.test/admin/ 2>/dev/null && break; sleep 2; done
docker run --rm --network "$NET" curlimages/curl -sk --resolve "vpnadmin.firm.test:443:$HPIP" -o /dev/null -w "headplane over https /admin/: %{http_code}\n" https://vpnadmin.firm.test/admin/ | tee "$EVID/gateway-headplane-https.txt"
grep -q "https /admin/: [23]" "$EVID/gateway-headplane-https.txt" || { docker logs "$CV" | tail; fail "Headplane did not answer over HTTPS"; }
docker run --rm --network "$NET" curlimages/curl -sk --resolve "vpnadmin.firm.test:443:$HPIP" -o /dev/null -w "%{redirect_url}\n" https://vpnadmin.firm.test/admin/oidc/start | tee -a "$EVID/gateway-headplane-https.txt"
grep -q "redirect_uri=https%3A%2F%2Fvpnadmin.firm.test%2Fadmin%2Foidc%2Fcallback" "$EVID/gateway-headplane-https.txt" || fail "Headplane's sign-in return address is not the HTTPS name"
docker run --rm --network "$NET" -e BREAK="${BREAK:-}" -v "$HERE/headplane_signin.py:/h.py:ro" python:3.12-slim python -I /h.py "$HPIP" vpnadmin.firm.test "$([ "${BREAK:-}" = signin-unknown ] && echo nobody || echo amara)" 2>&1 | tee "$EVID/gateway-headplane-signin.txt" || { docker logs "$HP" | tail -20; fail "an administrator could not sign in to Headplane"; }
# The real setting: the same settings with TLS_MODE=dns must make a Caddyfile the Route 53 module's Caddy accepts.
sed "s/^TLS_MODE=.*/TLS_MODE=$([ "${BREAK:-}" = no-route53 ] && echo local-ca || echo dns)/" "$HERE/gateway.conf" > "$W/gateway-dns.conf"
"$GW/render.py" --config "$W/gateway-dns.conf" --out "$W/out-dns" >/dev/null
docker run --rm -v "$W/out-dns/Caddyfile.vpn:/c:ro" "$CIMG" caddy adapt --config /c --adapter caddyfile > "$EVID/gateway-caddyvpn-dns.json"
grep -q '"provider":{"mode":"dns"\|route53' "$EVID/gateway-caddyvpn-dns.json" || fail "the DNS setting's Caddyfile does not use the Route 53 module"
echo "TLS_MODE=dns: Caddyfile.vpn parses and names route53"
docker rm -f "$CV" >/dev/null

echo "### Who may join: the allowed group and domain only (three VPN clients sign in through the stand-in)"
TSI=tailscale/tailscale:v1.106.6
: > "$EVID/gateway-joins.txt"
for who in amara ben mallory; do
  docker run -d --name "$TS-$who" --network "$NET" -e TS_USERSPACE=true -e TS_HOSTNAME="laptop-$who" -e TS_EXTRA_ARGS="--login-server=http://headscale:8080" "$TSI" >/dev/null
  url=""
  for _ in $(seq 1 30); do url="$(docker logs "$TS-$who" 2>&1 | grep -o 'https*://[^ ]*/register/[A-Za-z0-9_-]*' | head -1 || true)"; [ -z "$url" ] || break; sleep 1; done
  [ -n "$url" ] || { docker logs "$TS-$who" | tail -20; fail "the VPN client for $who printed no sign-in address"; }
  docker run --rm --network "$NET" -v "$HERE/join_via_standin.py:/j.py:ro" python:3.12-slim python /j.py "$url" "$who" | tee -a "$EVID/gateway-joins.txt"
done
for _ in $(seq 1 20); do   # amara's client finishes its registration a moment after the callback
  docker exec "$HS" headscale nodes list -o json > "$EVID/gateway-nodes.json"
  grep -q laptop-amara "$EVID/gateway-nodes.json" && break; sleep 1
done
docker logs "$TS-amara" > "$EVID/gateway-client-amara.log" 2>&1; docker logs "$HS" > "$EVID/gateway-headscale.log" 2>&1
python3 - "$EVID/gateway-nodes.json" <<'PY' | tee -a "$EVID/gateway-joins.txt"
import json, sys
nodes = json.load(open(sys.argv[1])) or []
names = sorted(n["given_name"] for n in nodes)
assert names == ["laptop-amara"], f"only amara may join, nodes are {names}"
print("joined:", names, "(ben is outside the allowed group, mallory outside the domain)")
PY

echo "### Headscale refuses to start without its sign-in provider (the OIDC check is real)"
docker stop "$OIDC_C" >/dev/null; docker rm -f "$HS" >/dev/null
set +e
docker run --rm --name "$HS" --network "$NET" -v "$W/out/headscale-config.yaml:/etc/headscale/config.yaml:ro" -v "$W/out/policy.hujson:/etc/headscale/policy.hujson:ro" \
  -v "$W/out/data/extra-records.json:/var/lib/headscale/extra-records.json" -v "$W/out/secrets/oidc-client-secret:/run/secrets/oidc_client_secret:ro" "$HSI" serve > "$EVID/gateway-no-oidc.log" 2>&1
code=$?; set -e
[ "$code" != 0 ] || fail "Headscale started although its sign-in provider was down"
grep -i "oidc" "$EVID/gateway-no-oidc.log" | head -3
echo "gateway: ok"
