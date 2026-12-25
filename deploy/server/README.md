# deploy/server: the firm's private AI server

`install.sh` turns a fresh Ubuntu 24.04 machine (x86-64 or arm64) into the server staff reach only over the firm's VPN. The same files serve a test machine and the AWS GPU server in [`deploy/aws`](../aws/README.md). It is safe to run again: a second run changes no file and restarts nothing. `firm.conf` wins: each run sets the intake app's settings (administrator logins, names, ports, model, disk check) back to it, so a change made on the app's settings page is undone; change `firm.conf` instead, and run `install.sh` outside working hours, because a changed setting restarts the app and locks its database until an administrator unlocks it. Nothing here has been run on real AWS.

Daily tasks for the firm are on one page: [`../daily-tasks.html`](../daily-tasks.html). The VPN's control server is in [`../gateway`](../gateway/README.md).

## What it sets up

| Piece | How | Where staff meet it |
|---|---|---|
| NVIDIA driver | Ubuntu's own packages (`ubuntu-drivers install --gpgpu`), only when a GPU is found; reboot once, then run again | nothing |
| Ollama 0.40.25 | the release tarball, checked against its published checksum; listens on `127.0.0.1:11434`; `OLLAMA_NUM_PARALLEL=4`; the model stays loaded 12 hours (`OLLAMA_KEEP_ALIVE`), and `ollama-warm.service` loads it at boot | nothing; the two apps call it |
| Tailscale client | Tailscale's apt repository; joins the firm's Headscale with a one-time key file and the tag `tag:aiserver` | the server's VPN address |
| Caddy 2.11.9 | a build with the Route 53 DNS module; certificates by Let's Encrypt DNS-01 (`TLS_MODE=dns`) or Caddy's own CA for a test machine (`local-ca`) | `https://intake…` and `https://chat…` on 443; `https://intake…:8443` for administrators |
| nftables | `files/nftables.conf`: default drop; TCP 443 and 8443 in only from `tailscale0`; UDP 41641 for the tunnel; nothing else, not even SSH | |
| Intake app | built from this repository (`tools/build_dist.py`), locked dependencies (`uv sync --frozen`; RapidOCR, onnxruntime and boto3 pinned in `install.sh`), server mode, RapidOCR and Tesseract as the Linux text reader; `taxintake.service` | the firm's intake pages |
| Chat page | Open WebUI 0.14.3 from PyPI in a Python 3.12 virtual environment; `firm-chat.service`; settings in `files/firm-chat.env` | the private chat page |

Both apps listen on `127.0.0.1` only (intake 8444 and 8445, chat 8080). Caddy replaces any `X-Forwarded-For` a caller sent with the address it saw, so the intake app and the chat page see each person's own VPN address.

## The chat page's settings

All in `files/firm-chat.env`. `ENABLE_PERSISTENT_CONFIG=False` makes the file win at every start of the chat page. A change an administrator makes in the chat page's Admin Panel (attachments, outside connections, the default role) still applies to the running page until its next restart, then the file's values apply again, so treat the Admin Panel's settings as read-only. Its Users page is not covered by the file: that is where the administrator approves and removes people.

- Sign-in only through the firm's Microsoft or Google account; the login form, password sign-up and API keys are off; only addresses at `OIDC_ALLOWED_DOMAINS` may sign in; accounts are never merged by email.
- A new person is `pending` until the chat page's administrator approves them. The administrator is the first person to sign in, so that person should do it before announcing the page.
- Administrator chat reading and export, community sharing, OpenAI-style services, direct connections, web search, image generation and code execution are off. Ollama on this machine is the only model source.
- Every signed-in person sees the model Ollama serves (`BYPASS_MODEL_ACCESS_CONTROL=True`); without it Open WebUI 0.14.3 shows an approved person an empty model list. Who may sign in is still decided by approval.
- Attachments are off (`USER_PERMISSIONS_CHAT_FILE_UPLOAD=False`): client documents stay in the intake app's encrypted, logged database.
- The audit log is at metadata level (`/var/lib/firm-chat/audit.log`): who did what, not what was said.
- Offline mode starts after install has done the chat page's first downloads (its token table and embedding model). Until then it needs the internet once.

Open WebUI keeps its own name and logo: its licence requires it, and the page reads "Private chat (Open WebUI)".

## Installing

1. Copy `firm.conf.example` to `firm.conf` and fill it in. It holds names and ids, no secrets.
2. Put the chat page's sign-in secret (from the firm's Microsoft Entra app registration or Google OAuth client, with the redirect address `https://<CHAT_NAME>/oauth/oidc/callback`) in a file only you can read.
3. On the new machine, as root:

       ./install.sh --config firm.conf --oidc-secret-file /root/oidc-secret --tailscale-authkey-file /root/authkey

   The join key is a pre-authentication key made in the gateway for `tag:aiserver`. Once the server has joined, later runs need no key. Options: `--app-dist DIR` (a folder from `tools/build_dist.py`), `--skip-model`, `--skip-vpn-join`, `--skip-chat-downloads`.
4. The secret files are copied to `/etc/firm-ai/secrets` (readable by root and the chat page's user only); delete your copies.
5. The firm's administrator signs in to the chat page first, then opens `https://<INTAKE_NAME>:8443/setup` to create the intake database.

Secrets are only ever files named on the command line. Nothing secret is read from the environment or written to `firm.conf`.

## Where things live

| What | Where |
|---|---|
| Settings the installer wrote | `/etc/caddy/Caddyfile`, `/etc/nftables.conf`, `/etc/firm-ai/firm-chat.env`, `/etc/systemd/system/{ollama,ollama-warm,taxintake,firm-chat,caddy}.service` |
| Intake data (encrypted) | `/var/lib/taxintake`; the disk check is `aws-ebs` or `luks` |
| Chat data | `/var/lib/firm-chat` |
| Models | `/var/lib/ollama/models` |
| Logs | `journalctl -u taxintake`, `-u firm-chat`, `-u caddy`, `-u ollama` |

## Tests

    deploy/server/tests/run.sh [EVIDENCE_DIR]      # needs Docker; first run downloads about 3 GB

An Ubuntu 24.04 container runs systemd. The test installs twice and fails if the second run changed a file's content, owner, mode or time, or restarted a service (it compares those before and after), runs `systemd-analyze verify` on every unit, checks Ollama's settings and that each app port listens on `127.0.0.1` and nowhere else, that the chat page runs offline at metadata audit level and its audit log holds no request bodies, probes the firewall from a VPN address and an outside address, and then walks both apps in Chromium through Caddy: chat sign-in with no login form, a pending person approved by the administrator, a person from another domain refused, the settings read back, the intake database set up on 8443, staff shown the locked notice and refused on 8443, and the administrator signed in on 443.

`BREAK=idempotent` (edit a file between the two installs) or `BREAK=firewall` (open 443 and 8443 on every interface) makes the run fail, which shows those checks can fail.

Stand-ins, so a pass is not read as more: a small sign-in provider (`oidc_standin.py`) for Microsoft or Google; a bridge named `tailscale0` and two network namespaces for the VPN, with a stand-in for the VPN client's `whois` answer; stand-in `findmnt`/`lsblk` for the encrypted disk; Caddy's own CA instead of Let's Encrypt; `--skip-model` and `--skip-vpn-join`. The VPN itself was proved with real Headscale and Tailscale in TAI-54's lab; the NVIDIA driver step needs a machine with a GPU and has not run.

The whole thing, with five people over the VPN and a narrated video, is `deploy/e2e/` ([README](../e2e/README.md)).
