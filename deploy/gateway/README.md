# deploy/gateway: the firm's VPN control server

Headscale 0.29 (BSD licence) is the firm's own VPN control server; Headplane 0.8 (MIT licence) is the page administrators use to manage it. They run on the small gateway machine in the public subnet of [`deploy/aws`](../aws/README.md). That machine's own setup there also gives the private subnet its NAT, so nothing here configures it. Nothing here has been run on real AWS.

## What the files do

| File | Does |
|---|---|
| `gateway.conf.example` | the firm's names, sign-in and who may reach what; `render.py` turns it into the files below |
| `templates/headscale-config.yaml` | sign-in only through the firm's Microsoft or Google account, limited to the firm's domain and optionally Entra groups by object ID; only a verified email is accepted; devices ask for sign-in again after `NODE_EXPIRY` (default 90 days; the AI server and gateway are tagged and never expire); the built-in relay replaces Tailscale Inc.'s; MagicDNS gives the AI server's two names |
| `templates/policy.hujson` | everyone who signed in (`autogroup:member`, past the sign-in limits above) reaches `tag:aiserver` port 443; the admins group (`ADMIN_LOGINS`) also reaches 8443 and the gateway's Headplane on 443; nothing else is allowed |
| `templates/headplane-config.yaml`, `Caddyfile.vpn`, `Dockerfile.caddy` | Headplane, with its own sign-in through the firm account, served over HTTPS on `HEADPLANE_NAME` by a second Caddy (Route 53 module, DNS-01 certificate) that sits in the VPN client's network, so it is never published to the internet; it is reached over the VPN (administrators only, by policy) and from the gateway's own containers |
| `templates/Caddyfile` | the one public web endpoint (443), certificates by Let's Encrypt over 443 because the network opens no port 80 |
| `templates/docker-compose.yml` | Headscale, the public Caddy, Headplane, its Caddy and the gateway's own VPN client, with the images pinned |

## Setting it up

1. Create the sign-in app with the firm's Microsoft Entra tenant (single tenant) or Google: redirect addresses `https://<VPN_NAME>/oidc/callback` for Headscale and `https://<HEADPLANE_NAME>/admin/oidc/callback` for Headplane (HEADPLANE_NAME is a name in the firm's Route 53 zone; no public record is needed, the VPN's own DNS answers it). Keep the client secret in a file.
2. Copy `gateway.conf.example` to `gateway.conf` and fill it in. `render.py` needs only Python 3 and no packages; run it on the gateway itself, or on an administrator's own computer and copy the result over: `./render.py --config gateway.conf --out /opt/gateway`.
3. On the gateway (Amazon Linux 2023, an arm64 machine), open a root shell in Session Manager (`sudo -i`) and install Docker Engine and the pinned Compose and Buildx plugins (Compose needs Buildx to build the Headplane Caddy image):

       dnf -y install docker && systemctl enable --now docker
       mkdir -p /usr/local/lib/docker/cli-plugins
       curl -fsSL -o /usr/local/lib/docker/cli-plugins/docker-compose https://github.com/docker/compose/releases/download/v5.8.1/docker-compose-linux-aarch64
       echo "e169103deb35aa6633a78eca0a2a0658275d573dd689a33c839c71badfa00cce  /usr/local/lib/docker/cli-plugins/docker-compose" | sha256sum -c - && chmod 755 /usr/local/lib/docker/cli-plugins/docker-compose
       curl -fsSL -o /usr/local/lib/docker/cli-plugins/docker-buildx https://github.com/docker/buildx/releases/download/v0.39.1/buildx-v0.39.1.linux-arm64
       echo "05c88e0f9152825e609a1cdb391faf14d5f94d23d071eaecb87bae69d98da8b8  /usr/local/lib/docker/cli-plugins/docker-buildx" | sha256sum -c - && chmod 755 /usr/local/lib/docker/cli-plugins/docker-buildx

   The rest of the steps run in that root shell, in `/opt/gateway` (the folder step 2 wrote).
4. Put `oidc-client-secret` and `headplane-cookie-secret` (32 characters) in `/opt/gateway/secrets`, each a file of one line. Start the two programs that need no other key: `docker compose up -d headscale caddy`. Then make the other two files, each a file of one line: `headscale-api-key` (`docker compose exec headscale headscale apikeys create`) and `gateway-authkey` (`docker compose exec headscale headscale preauthkeys create --tags tag:gateway --expiration 1h`; a tagged key needs no user). Then `docker compose up -d --build`. When the gateway has joined, read its address (`docker compose exec headscale headscale nodes list`), set `GATEWAY_VPN_IP`, run `render.py` again with the same `--out /opt/gateway`, then `docker compose up -d` and `docker compose restart headscale` (the restart makes sure Headscale has the new name records): administrators then open `https://<HEADPLANE_NAME>/admin/` over the VPN and sign in with their own firm account. The first certificate takes a minute.
5. Make a pre-authentication key for the AI server: `docker compose exec headscale headscale preauthkeys create --tags tag:aiserver --expiration 1h`, and give it to [`deploy/server/install.sh`](../server/README.md). After the server joins, read its address (`docker compose exec headscale headscale nodes list`), set `AISERVER_VPN_IP`, run `render.py` again with the same `--out /opt/gateway`, then `docker compose up -d` and `docker compose restart headscale`.
6. To change which administrators reach 8443 and Headplane, edit `ADMIN_LOGINS`, render and reload (`docker compose kill -s HUP headscale`). Staff need no list: a new person only needs a firm account (and, on Entra, a place in the allowed group).
7. **Every 90 days** (put it in the calendar): Headscale's API keys expire after 90 days, and Headplane stops working when its key does. Make a new one (`docker compose exec headscale headscale apikeys create`), write it to `secrets/headscale-api-key`, run `docker compose restart headplane`, then expire the old key (`docker compose exec headscale headscale apikeys list`, then `... apikeys expire --prefix <the old key's prefix>`).

## Things that behave differently from what you might expect

- **Microsoft Entra does not send the `email_verified` claim.** With it, `EMAIL_VERIFIED_REQUIRED=true` locks everyone out, so set `false`; the single-tenant app registration, `OIDC_ALLOWED_DOMAINS` and `OIDC_ALLOWED_GROUPS` then carry the check. Google sends the claim; keep `true`.
- **Entra groups gate sign-in, not access.** `allowed_groups` reads the `groups` claim, which Entra fills with group object IDs once the app registration's groups claim is set to security groups. The `admins` group in the policy is a list of logins. Headscale cannot use that group in policy rules, so port 443 is open to everyone who passed the sign-in limits (the domain and, if set, the group). Each app still needs its own account or approval.
- Headplane's HTTPS port is only reachable by the admins group because the policy opens `tag:gateway:443` to them alone, and the Caddy that serves it is not published to the internet. The gateway's Route 53 permission and its two-hop instance metadata setting for that Caddy are in `deploy/aws`.
- A device that is signed in keeps working until its key expires (`NODE_EXPIRY`) unless an administrator deletes it in Headplane.
- The relay's STUN port is UDP 3478 and must be open to the internet; the security group in `deploy/aws` already allows it.

## Test

    deploy/gateway/tests/run.sh [EVIDENCE_DIR]    # needs Docker

Renders the files from `tests/gateway.conf`, starts Headscale 0.29.9 beside a stand-in sign-in provider, and checks that Headscale starts, loads the policy (everyone signed in on 443 only, admins also 8443, and only admins on the gateway's Headplane HTTPS port), answers on its health and relay-probe addresses and refuses to start without its sign-in provider. It starts Headplane 0.8.3 against it and serves it over HTTPS through the second Caddy built with the Route 53 module (Caddy's own CA instead of Let's Encrypt), checking its sign-in return address is the HTTPS name, and lets three VPN clients try to join through the stand-in: a person in the allowed group is admitted, a person from another domain and a person outside the group are refused. `BREAK=staff-8443` gives staff the 8443 rule and `BREAK=any-group` drops the group limit; each run must fail. The compose file is parsed and checked to publish only 443 and 3478/udp and to mount no Docker socket. Not covered: a real DNS-01 certificate from Route 53, running the public Caddy and the whole compose project, the NAT (it lives in `deploy/aws`), and a real Microsoft or Google sign-in.
