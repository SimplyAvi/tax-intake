# deploy/gateway: the firm's VPN control server

Headscale 0.29 (BSD licence) is the firm's own VPN control server; Headplane 0.8 (MIT licence) is the page administrators use to manage it. They run on the small gateway machine in the public subnet of [`deploy/aws`](../aws/README.md), next to the NAT that lets the private subnet reach the internet. Nothing here has been run on real AWS.

## What the files do

| File | Does |
|---|---|
| `gateway.conf.example` | the firm's names, sign-in and who may reach what; `render.py` turns it into the files below |
| `templates/headscale-config.yaml` | sign-in only through the firm's Microsoft or Google account, limited to the firm's domain and optionally Entra groups by object ID; only a verified email is accepted; devices ask for sign-in again after `NODE_EXPIRY` (default 90 days; the AI server and gateway are tagged and never expire); the built-in relay replaces Tailscale Inc.'s; MagicDNS gives the AI server's two names |
| `templates/policy.hujson` | staff reach `tag:aiserver` port 443; the admins group also reaches 8443 and the gateway's Headplane port 3000; nothing else is allowed |
| `templates/headplane-config.yaml` | Headplane, reached only through the VPN on the gateway's own address |
| `templates/Caddyfile` | the one public web endpoint (443), certificates by Let's Encrypt over 443 because the network opens no port 80 |
| `templates/docker-compose.yml` | Headscale, Caddy, Headplane and the gateway's own VPN client, with the images pinned |
| `templates/nat.nft`, `99-gateway.conf` | NAT for the private subnet: the gateway passes the subnet's traffic out and lets nothing come in |

## Setting it up

1. Create the sign-in app with the firm's Microsoft Entra tenant (single tenant) or Google: redirect addresses `https://<VPN_NAME>/oidc/callback` for Headscale and `http://gateway.<TAILNET_DOMAIN>:3000/admin/oidc/callback` for Headplane. Keep the client secret in a file.
2. Copy `gateway.conf.example` to `gateway.conf`, fill it in, run `./render.py --config gateway.conf --out /opt/gateway`.
3. Put these in `/opt/gateway/secrets`, each a file of one line: `oidc-client-secret`, `headplane-cookie-secret` (32 characters), then after the first start `headscale-api-key` (`docker compose exec headscale headscale apikeys create`) and `gateway-authkey` (a pre-authentication key for `tag:gateway`).
4. On the gateway: `sudo cp host/99-gateway.conf /etc/sysctl.d/ && sudo sysctl --system && sudo nft -f host/nat.nft`, then `docker compose up -d`.
5. Make a pre-authentication key for the AI server: `docker compose exec headscale headscale preauthkeys create --user <admin> --tags tag:aiserver --expiration 1h`, and give it to [`deploy/server/install.sh`](../server/README.md). After the server joins, read its address (`headscale nodes list`), set `AISERVER_VPN_IP`, run `render.py` again and `docker compose up -d`.
6. To change who may reach what, edit `STAFF_LOGINS` and `ADMIN_LOGINS`, render and reload (`docker compose kill -s HUP headscale`).

## Things that behave differently from what you might expect

- **Microsoft Entra does not send the `email_verified` claim.** With it, `EMAIL_VERIFIED_REQUIRED=true` locks everyone out, so set `false`; the single-tenant app registration, `OIDC_ALLOWED_DOMAINS` and `OIDC_ALLOWED_GROUPS` then carry the check. Google sends the claim; keep `true`.
- **Entra groups gate sign-in, not access.** `allowed_groups` reads the `groups` claim, which Entra fills with group object IDs once the app registration's groups claim is set to security groups. The `staff` and `admins` groups in the policy are lists of logins: Headscale does not turn an Entra group into a policy group.
- Headplane is plain HTTP inside the tunnel, which is already encrypted; its page is only reachable by the admins group because the policy opens `tag:gateway:3000` to them alone.
- The relay's STUN port is UDP 3478 and must be open to the internet; the security group in `deploy/aws` already allows it.

## Test

    deploy/gateway/tests/run.sh [EVIDENCE_DIR]    # needs Docker

Renders the files from `tests/gateway.conf`, starts Headscale 0.29.9 beside a stand-in sign-in provider, and checks that Headscale starts, loads the policy (staff on 443 only, admins also 8443 and the gateway), answers on its health and relay-probe addresses and refuses to start without its sign-in provider. It then starts Headplane 0.8.3 against it. `BREAK=staff-8443` gives staff the 8443 rule and the run must fail. Not covered: real devices joining (TAI-54's lab did, with the same policy shape), Caddy and NAT.
