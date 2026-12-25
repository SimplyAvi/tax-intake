# deploy/e2e: five people use both apps over the firm's VPN

An automated end-to-end test of the private edition, run on one Mac with Docker Desktop. It builds the firm's setup out of containers, walks five people through the intake app and the private chat page the way they would use them, records each person's browser, and makes one narrated video. Nothing is deployed to AWS and nothing leaves the computer except package and image downloads.

    deploy/e2e/run.sh [EVIDENCE_DIR]        # one command; it cleans up after itself

Needs Docker Desktop (about 8 GB of memory for its virtual machine), `ffmpeg`, Python 3.12 or newer, and for the voice a Python with `mlx-audio`, `misaki[en]`, `torch==2.8.0` and spaCy's `en_core_web_sm` (`TTS_PYTHON=PATH`, as in `docs/pilot/training/README.md`). `NO_VIDEO=1` skips the video. The first run downloads several GB (images, Ubuntu packages, Open WebUI) and takes about 20 minutes; `REUSE_SERVER=1` keeps the installed server as a Docker image so later runs take about 8.

## What runs

| Piece | Real or stand-in |
|---|---|
| Headscale 0.29.9 and its policy, made by `deploy/gateway/render.py` from `gateway.conf` | real |
| Tailscale 1.106.6 on the server (joined by `deploy/server/install.sh` with a pre-authentication key) and on four laptops | real |
| The server: Ubuntu 24.04 with systemd, `install.sh`, Caddy, nftables, the intake app, Open WebUI 0.14.3 | real (a privileged container) |
| `deploy/aws` applied by OpenTofu 1.13.13 to LocalStack 4.14.0: the key, the GPU server and its encrypted disk | real code, LocalStack in place of AWS |
| The intake app's disk check: DescribeVolumes against that LocalStack, instance ID from an IMDSv2 stand-in (`imds_standin.py`) | real check, stand-in metadata service |
| Sign-in: Keycloak 26.4.7 (Apache 2.0), a password and a one-time code, for the VPN and the chat page | stand-in for the firm's Microsoft or Google account |
| HTTPS for Headscale and for the server | a test certificate authority (Caddy's own); the browsers ignore certificate errors |
| The model | `model_standin.py` answers the app's Ollama calls (the W-2 fixture's true values; scripted chat answers). `REAL_MODEL=1` forwards to this Mac's own Ollama (qwen3.8:27b must be pulled) |
| Five Chromium browsers (Playwright 1.66.1), one per person, in containers; four share the network of their own VPN client, the outsider has none | real |
| The internet | a Docker network |

Names inside the lab: `vpn.firm.test`, `intake.firm.test`, `chat.firm.test`. The VPN's own resolver (MagicDNS) answers the last two; the test checks that answer and puts it in each browser's hosts file, because the laptops keep Docker's resolver for the lab's other names.

## The journey (`journey.py`)

1. **Join.** Amara (administrator), Pat (preparer), Riley (reviewer) and Morgan (auditor) each start their VPN client, sign in through Keycloak with a password and a code, and confirm the device in Headscale.
2. **Set up.** Amara creates the intake database on port 8443 (the page shows the disk check answered by LocalStack), signs in and adds the other three with their roles.
3. **Work.** Pat and Riley upload a W-2 each at the same time and correct a number; Pat cannot approve; Riley approves; Amara gives Riley access to Pat's client and cannot open a client page herself.
4. **Audit.** Morgan reads the log: who did what, no values; client pages and settings are refused.
5. **Chat.** Amara signs in to the chat page first and is its administrator. Pat and Riley are approved and chat at once (the model's log shows the two answers streaming over the same seconds). Morgan's first sign-in waits for approval. Amara's requests for another person's chats and for a database export are refused.
6. **Limits.** Pat's VPN client reaches 443 and not 8443, 8444 or 11434; Amara's reaches 443 and 8443. Pat's browser gets no answer at the administrator port. The outsider gets no answer on any port and the firm's names do not resolve for them.
7. **Evening.** The server stops (7 PM) and starts (7 AM). Staff see the locked notice naming Amara. She unlocks over the VPN and the disk check runs again. Pat and Riley sign in again and Riley approves Pat's W-2.

## What it leaves in the evidence folder

`journey.log`, `screens/*.png`, `videos/<person>.webm` (one per browser), `narrated-vpn-e2e.mp4` and `.vtt` (the five browsers side by side with the Kokoro voice from `tools/narrate_kokoro.py`; a chapter that ran longer than its narration is sped up and labelled), `chapters.json`, the install logs, the OpenTofu output, the LocalStack volume read-back, the model's request log and the lab's container logs.

## Checking that the test can fail

`BREAK=staff-8443` (the policy lets everyone reach 8443), `BREAK=open-firewall` (the server's firewall accepts 443 and 8443 from any interface) and `BREAK=public-disk` (an unencrypted disk attached to the GPU server) each make the run fail at the matching check.

## Things the test showed about the install

- `install.sh` did not restart a service when it rewrote that service's settings file (the helper that records changes ran in a pipeline's subshell). Fixed in `deploy/server/install.sh`.
- Staff saw an empty model list in the chat page, because Open WebUI shows a model only to its administrator until it is made public. `BYPASS_MODEL_ACCESS_CONTROL=True` in `deploy/server/files/firm-chat.env` lets every signed-in person use the firm's one model.

Not covered: real Microsoft or Google sign-in, Let's Encrypt certificates, a real GPU and model, the AWS network itself (the lab applies the code to LocalStack, which does not enforce security groups), the gateway's Headplane page, and two or more laptops behind one network address.
