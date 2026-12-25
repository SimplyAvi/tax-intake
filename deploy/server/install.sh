#!/bin/bash
# Turns a fresh Ubuntu 24.04 machine into the firm's private AI server: the model server, the intake app, the private chat page, HTTPS and the VPN client.
# Run as root, from this folder, as often as you like: a second run changes no file and restarts nothing. The settings in firm.conf win: every run sets the
# intake app's settings back to them (changes made on its settings page are undone), so run it outside working hours when firm.conf changed.
#
#   sudo ./install.sh --config firm.conf --oidc-secret-file FILE [--tailscale-authkey-file FILE] [--app-dist DIR] [--skip-model]
#
#   --config FILE               the firm's settings (copy firm.conf.example)
#   --oidc-secret-file FILE     the chat page's sign-in secret from the firm's Microsoft or Google app registration (copied to a file only root and the chat page's own user can read)
#   --tailscale-authkey-file F  a one-time VPN join key from the firm's Headscale (needed only until the server has joined)
#   --app-dist DIR              the built intake app folder (python tools/build_dist.py); built from this repository when it is not given
#   --skip-model                do not download the model (it is already pulled)
#   --skip-vpn-join             install the VPN client but do not join (a test machine)
#   --skip-chat-downloads       do not do the chat page's first downloads (a test machine without internet after install)
#
# Secrets are only ever files named on the command line; nothing secret is read from the environment or written to the settings file.
set -euo pipefail

OLLAMA_VERSION="v0.40.25"
CADDY_VERSION="v2.11.9"
OPEN_WEBUI_VERSION="0.14.3"
UV_VERSION="0.9.0"
HERE="$(cd "$(dirname "$0")" && pwd)"
FILES="$HERE/files"
CHANGED=()
# put runs in a pipeline's subshell (render FILE | put ...), where an array change is lost, so the files it writes are also listed in this file.
CHANGED_LOG="$(mktemp)"; trap 'rm -f "$CHANGED_LOG"' EXIT

say() { printf '\n== %s\n' "$*"; }
note() { printf '   %s\n' "$*"; }
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }

CONFIG="" OIDC_SECRET_FILE="" AUTHKEY_FILE="" APP_DIST="" SKIP_MODEL=0 SKIP_JOIN=0 SKIP_CHAT_DL=0
while [ $# -gt 0 ]; do
  case "$1" in
    --config) CONFIG="${2:?}"; shift ;;
    --oidc-secret-file) OIDC_SECRET_FILE="${2:?}"; shift ;;
    --tailscale-authkey-file) AUTHKEY_FILE="${2:?}"; shift ;;
    --app-dist) APP_DIST="${2:?}"; shift ;;
    --skip-model) SKIP_MODEL=1 ;;
    --skip-vpn-join) SKIP_JOIN=1 ;;
    --skip-chat-downloads) SKIP_CHAT_DL=1 ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    *) die "unknown option $1" ;;
  esac
  shift
done

[ "$(id -u)" = 0 ] || die "run as root (sudo ./install.sh ...)"
[ -n "$CONFIG" ] && [ -f "$CONFIG" ] || die "give the firm's settings with --config (copy firm.conf.example)"
. /etc/os-release
[ "${ID:-}" = ubuntu ] && [ "${VERSION_ID:-}" = "24.04" ] || die "this installs on Ubuntu 24.04 only (this is ${PRETTY_NAME:-unknown})"
ARCH="$(dpkg --print-architecture)"
case "$ARCH" in amd64|arm64) ;; *) die "unsupported machine type $ARCH" ;; esac

# --- The firm's settings, read as data (never run) ---------------------------------------------------------------------------------------
declare -A CONF=()
KEYS=" INTAKE_NAME CHAT_NAME ADMIN_LOGINS HEADSCALE_URL TAILSCALE_HOSTNAME OIDC_DISCOVERY_URL OIDC_CLIENT_ID OIDC_PROVIDER_NAME OIDC_ALLOWED_DOMAINS TLS_MODE AWS_REGION MODEL DISK_CHECK KMS_KEY_ARN STAFF_PORT ADMIN_PORT "
while IFS= read -r line || [ -n "$line" ]; do
  line="${line%%#*}"
  [[ "$line" =~ ^[[:space:]]*([A-Z_]+)=(.*)$ ]] || continue
  key="${BASH_REMATCH[1]}"; val="${BASH_REMATCH[2]}"
  val="$(printf '%s' "$val" | sed -e 's/[[:space:]]*$//' -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'\$/\1/")"
  [[ "$KEYS" == *" $key "* ]] || die "$CONFIG: unknown setting $key"
  CONF[$key]="$val"
done < "$CONFIG"
CONF[TAILSCALE_HOSTNAME]="${CONF[TAILSCALE_HOSTNAME]:-aiserver}"
CONF[TLS_MODE]="${CONF[TLS_MODE]:-dns}"
CONF[AWS_REGION]="${CONF[AWS_REGION]:-us-east-1}"
CONF[MODEL]="${CONF[MODEL]:-qwen3.8:27b}"
CONF[DISK_CHECK]="${CONF[DISK_CHECK]:-aws-ebs}"
CONF[STAFF_PORT]="${CONF[STAFF_PORT]:-8444}"
CONF[ADMIN_PORT]="${CONF[ADMIN_PORT]:-8445}"
CONF[OIDC_PROVIDER_NAME]="${CONF[OIDC_PROVIDER_NAME]:-the firm account}"
for k in INTAKE_NAME CHAT_NAME ADMIN_LOGINS HEADSCALE_URL OIDC_DISCOVERY_URL OIDC_CLIENT_ID OIDC_ALLOWED_DOMAINS; do
  [ -n "${CONF[$k]:-}" ] || die "$CONFIG: $k is empty"
done
[[ "${CONF[TLS_MODE]}" =~ ^(dns|local-ca)$ ]] || die "TLS_MODE is dns or local-ca"
[[ "${CONF[DISK_CHECK]}" =~ ^(aws-ebs|luks)$ ]] || die "DISK_CHECK is aws-ebs or luks"
if [ "${CONF[DISK_CHECK]}" = aws-ebs ]; then [ -n "${CONF[KMS_KEY_ARN]:-}" ] || die "DISK_CHECK=aws-ebs needs KMS_KEY_ARN"; fi
# These values go into other programs' settings files; refuse anything that could end a line or a quote.
for k in "${!CONF[@]}"; do
  [[ "${CONF[$k]}" =~ ^[A-Za-z0-9._:/@=+,\ -]*$ ]] || die "$CONFIG: $k holds a character that is not allowed"
done

# --- Helpers that make every step safe to repeat ----------------------------------------------------------------------------------------
render() { # render FILE: the file with @NAME@ replaced by the firm's value
  local out; out="$(cat "$1")"
  local k
  for k in "${!CONF[@]}"; do out="${out//@$k@/${CONF[$k]}}"; done
  if [[ "$out" == *@TLS_BLOCK@* ]]; then out="${out//@TLS_BLOCK@/$TLS_BLOCK}"; fi
  printf '%s\n' "$out"
}
put() { # put MODE OWNER:GROUP DEST, content on stdin; writes only when it differs
  local mode="$1" owner="$2" dest="$3" tmp; tmp="$(mktemp)"
  cat > "$tmp"
  if [ -f "$dest" ] && cmp -s "$tmp" "$dest" && [ "$(stat -c '%a %U:%G' "$dest")" = "$mode $owner" ]; then rm -f "$tmp"; return 0; fi
  install -D -m "$mode" -o "${owner%%:*}" -g "${owner##*:}" "$tmp" "$dest"; rm -f "$tmp"
  CHANGED+=("$dest"); printf '%s\n' "$dest" >> "$CHANGED_LOG"; note "wrote $dest"
}
changed() { local f; for f in "${CHANGED[@]:-}"; do [ "$f" = "$1" ] && return 0; done; grep -qxF -- "$1" "$CHANGED_LOG"; }
sysuser() { id "$1" >/dev/null 2>&1 || { useradd --system --user-group --home-dir "$2" --shell /usr/sbin/nologin "$1"; note "created user $1"; }; }
apt_need() { # install only what is missing
  local missing=() p
  for p in "$@"; do dpkg -s "$p" >/dev/null 2>&1 || missing+=("$p"); done
  [ ${#missing[@]} -eq 0 ] || { DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${missing[@]}"; note "installed ${missing[*]}"; }
}
has() { local out; out="$("${@:2}" 2>/dev/null)" || true; grep -q -- "$1" <<<"$out"; }  # not "cmd | grep -q": under pipefail grep's early exit can fail the pipe
fetch() { curl -fsSL --retry 3 --connect-timeout 20 -o "$2" "$1"; }

# --- 1. Packages ------------------------------------------------------------------------------------------------------------------------
say "1. Packages"
if [ ! -e /var/lib/firm-ai/apt-updated ] || [ -n "$(find /var/lib/firm-ai/apt-updated -mmin +1440 2>/dev/null)" ]; then
  apt-get update -qq; mkdir -p /var/lib/firm-ai; touch /var/lib/firm-ai/apt-updated
fi
apt_need ca-certificates curl gnupg zstd jq nftables iproute2 pciutils python3.12 python3.12-venv python3-pip tesseract-ocr libgl1 libglib2.0-0t64
mkdir -p /var/lib/firm-ai /etc/firm-ai /usr/local/libexec/firm-ai

# --- 2. NVIDIA driver (only when a GPU is present) --------------------------------------------------------------------------------------
say "2. NVIDIA driver"
if has '[Nn][Vv][Ii][Dd][Ii][Aa]' lspci -nn; then
  if nvidia-smi >/dev/null 2>&1; then
    note "driver already works: $(nvidia-smi --query-gpu=name,driver_version --format=csv,noheader | head -1)"
  else
    apt_need ubuntu-drivers-common
    ubuntu-drivers install --gpgpu   # Ubuntu's own server driver packages, signed by Ubuntu
    note "NVIDIA driver installed; reboot once and run install.sh again to finish"
    REBOOT_NEEDED=1
  fi
else
  note "no NVIDIA GPU found; the model will run on the processor"
fi

# --- 3. Ollama on 127.0.0.1 ---------------------------------------------------------------------------------------------------------------
say "3. Ollama"
sysuser ollama /var/lib/ollama
usermod -aG video,render ollama 2>/dev/null || true
if ! has "${OLLAMA_VERSION#v}" /usr/local/bin/ollama --version; then
  d="$(mktemp -d)"; base="https://github.com/ollama/ollama/releases/download/$OLLAMA_VERSION"
  fetch "$base/ollama-linux-$ARCH.tar.zst" "$d/ollama.tar.zst"; fetch "$base/sha256sum.txt" "$d/sums"
  (cd "$d" && awk -v f="./ollama-linux-$ARCH.tar.zst" '$2 == f {print $1 "  ollama.tar.zst"}' sums | sha256sum -c - >/dev/null) || die "the Ollama download does not match its published checksum"
  rm -rf /usr/local/lib/ollama   # Ollama's install notes: remove the old libraries before extracting a new version over them
  zstd -dc "$d/ollama.tar.zst" | tar -x -C /usr/local; rm -rf "$d"; CHANGED+=(ollama-binary); note "installed Ollama $OLLAMA_VERSION"
fi
render "$FILES/ollama.service" | put 644 root:root /etc/systemd/system/ollama.service
put 755 root:root /usr/local/libexec/firm-ai/warm-model < "$FILES/warm-model"
render "$FILES/ollama-warm.service" | put 644 root:root /etc/systemd/system/ollama-warm.service

# --- 4. VPN client -----------------------------------------------------------------------------------------------------------------------
say "4. Tailscale client"
if [ ! -f /usr/share/keyrings/tailscale-archive-keyring.gpg ]; then
  fetch https://pkgs.tailscale.com/stable/ubuntu/noble.noarmor.gpg /usr/share/keyrings/tailscale-archive-keyring.gpg
  fetch https://pkgs.tailscale.com/stable/ubuntu/noble.tailscale-keyring.list /etc/apt/sources.list.d/tailscale.list
  apt-get update -qq
fi
apt_need tailscale
systemctl enable --now tailscaled >/dev/null 2>&1 || true
if [ "$SKIP_JOIN" = 1 ]; then
  note "not joining the VPN (--skip-vpn-join)"
elif tailscale status --json 2>/dev/null | jq -e '.BackendState=="Running"' >/dev/null 2>&1; then
  note "already on the firm's VPN as $(tailscale status --json | jq -r .Self.HostName)"
else
  [ -n "$AUTHKEY_FILE" ] && [ -f "$AUTHKEY_FILE" ] || die "this server is not on the VPN yet; give a one-time join key file with --tailscale-authkey-file"
  tailscale up --login-server "${CONF[HEADSCALE_URL]}" --auth-key "file:$AUTHKEY_FILE" --hostname "${CONF[TAILSCALE_HOSTNAME]}" \
    --accept-dns=true --ssh=false --reset
  note "joined the VPN"
fi

# --- 5. Caddy 2.11 with a DNS module for Let's Encrypt ------------------------------------------------------------------------------------------
say "5. Caddy"
sysuser caddy /var/lib/caddy
want_mod=dns.providers.route53
if ! has "^$CADDY_VERSION" /usr/local/bin/caddy version || ! has "^$want_mod\$" /usr/local/bin/caddy list-modules; then
  tmp="$(mktemp)"
  fetch "https://caddyserver.com/api/download?os=linux&arch=$ARCH&p=github.com/caddy-dns/route53&version=$CADDY_VERSION" "$tmp"
  install -m 755 "$tmp" /usr/local/bin/caddy.new; rm -f "$tmp"
  has "^$CADDY_VERSION" /usr/local/bin/caddy.new version || { rm -f /usr/local/bin/caddy.new; die "the Caddy download is not $CADDY_VERSION"; }
  mv /usr/local/bin/caddy.new /usr/local/bin/caddy; CHANGED+=(caddy-binary); note "installed Caddy $CADDY_VERSION with the Route 53 module"
fi
if [ "${CONF[TLS_MODE]}" = dns ]; then
  TLS_BLOCK=$'\ttls {\n\t\tdns route53\n\t}'   # certificates by DNS-01: the server's AWS role answers the challenge, so no port 80 and no stored key
else
  TLS_BLOCK=$'\ttls internal'                   # Caddy's own CA: for a test machine only
fi
render "$FILES/Caddyfile" | put 644 root:root /etc/caddy/Caddyfile
render "$FILES/caddy.service" | put 644 root:root /etc/systemd/system/caddy.service

# --- 6. Firewall --------------------------------------------------------------------------------------------------------------------------
say "6. Firewall"
render "$FILES/nftables.conf" | put 644 root:root /etc/nftables.conf
nft -c -f /etc/nftables.conf

# --- 7. The intake app, in server mode ---------------------------------------------------------------------------------------------------------
say "7. Intake app"
sysuser taxintake /var/lib/taxintake
ROOT="$(cd "$HERE/../.." && pwd)"
if [ -z "$APP_DIST" ]; then
  [ -f "$ROOT/tools/build_dist.py" ] || die "no built intake app: give --app-dist DIR (python tools/build_dist.py builds it)"
  APP_DIST="$(mktemp -d)/pilot"; python3.12 "$ROOT/tools/build_dist.py" --out "$APP_DIST" >/dev/null
fi
[ -f "$APP_DIST/pyproject.toml" ] || die "$APP_DIST is not a built intake app folder"
mkdir -p /opt/firm-ai/tools /opt/taxintake
if ! has " $UV_VERSION" /opt/firm-ai/tools/bin/uv --version; then
  python3.12 -m venv /opt/firm-ai/tools; /opt/firm-ai/tools/bin/pip install -q "uv==$UV_VERSION"
fi
UV=/opt/firm-ai/tools/bin/uv
# The app is copied only when its files changed, so a second run leaves the running app alone.
sum_new="$(cd "$APP_DIST" && find . -type f -not -path './.venv/*' -not -name '*.pyc' -print0 | sort -z | xargs -0 sha256sum | sha256sum)"
if [ "$(cat /opt/taxintake/app.sum 2>/dev/null)" != "$sum_new" ] || [ ! -x /opt/taxintake/app/.venv/bin/python ]; then
  mkdir -p /opt/taxintake/app
  find /opt/taxintake/app -mindepth 1 -maxdepth 1 -not -name .venv -exec rm -rf {} +
  (cd "$APP_DIST" && tar --exclude=.venv --exclude=__pycache__ -c .) | tar -x -C /opt/taxintake/app
  (cd /opt/taxintake/app && "$UV" sync --frozen --no-editable --python /usr/bin/python3.12 --quiet)
  # RapidOCR is the Linux page-text reader (the app's text_reader default, auto, picks it, and Tesseract from the operating system when it is missing); boto3 is for the
  # aws-ebs disk check. Pinned: a new server must get the versions this was tested with, which the lock file does not cover.
  "$UV" pip install --quiet --python /opt/taxintake/app/.venv/bin/python rapidocr==3.10.1 onnxruntime==1.32.0 boto3==1.45.8
  chown -R root:root /opt/taxintake/app; printf '%s\n' "$sum_new" > /opt/taxintake/app.sum; CHANGED+=(taxintake-app); note "installed the intake app"
fi
install -d -m 700 -o taxintake -g taxintake /var/lib/taxintake
ADMINS=(); for a in ${CONF[ADMIN_LOGINS]}; do ADMINS+=(--admin-login "$a"); done
KMS=(); [ -n "${CONF[KMS_KEY_ARN]:-}" ] && KMS=(--kms-key "${CONF[KMS_KEY_ARN]}")
before="$(cat /var/lib/taxintake/config.json 2>/dev/null || true)"
runuser -u taxintake -- /opt/taxintake/app/.venv/bin/python -m taipilot --home /var/lib/taxintake settings \
  --network-mode server --server-name "${CONF[INTAKE_NAME]}" "${ADMINS[@]}" --staff-port "${CONF[STAFF_PORT]}" --admin-port "${CONF[ADMIN_PORT]}" \
  --disk-check "${CONF[DISK_CHECK]}" "${KMS[@]}" --model "${CONF[MODEL]}" >/dev/null
[ "$before" = "$(cat /var/lib/taxintake/config.json)" ] || { CHANGED+=(/var/lib/taxintake/config.json); note "saved the intake app's settings"; }
render "$FILES/taxintake.service" | put 644 root:root /etc/systemd/system/taxintake.service

# --- 8. The private chat page ----------------------------------------------------------------------------------------------------------------
say "8. Chat page"
sysuser firm-chat /var/lib/firm-chat
install -d -m 750 -o root -g firm-chat /etc/firm-ai/secrets
[ -n "$OIDC_SECRET_FILE" ] && [ -f "$OIDC_SECRET_FILE" ] || [ -s /etc/firm-ai/secrets/oidc-client-secret ] || die "give the chat page's sign-in secret with --oidc-secret-file"
if [ -n "$OIDC_SECRET_FILE" ]; then
  tr -d '\r\n' < "$OIDC_SECRET_FILE" | put 640 root:firm-chat /etc/firm-ai/secrets/oidc-client-secret
fi
[ -s /etc/firm-ai/secrets/webui-secret-key ] || { (umask 077; head -c 48 /dev/urandom | base64 -w0 > /etc/firm-ai/secrets/webui-secret-key); chown root:firm-chat /etc/firm-ai/secrets/webui-secret-key; chmod 640 /etc/firm-ai/secrets/webui-secret-key; note "made the chat page's session key"; }
if [ ! -x /opt/firm-chat/venv/bin/python ] || ! has "^Version: $OPEN_WEBUI_VERSION\$" /opt/firm-chat/venv/bin/pip show open-webui; then
  mkdir -p /opt/firm-chat; python3.12 -m venv /opt/firm-chat/venv
  /opt/firm-chat/venv/bin/pip install -q --upgrade pip
  /opt/firm-chat/venv/bin/pip install -q "open-webui==$OPEN_WEBUI_VERSION"; CHANGED+=(open-webui); note "installed Open WebUI $OPEN_WEBUI_VERSION"
fi
install -d -m 700 -o firm-chat -g firm-chat /var/lib/firm-chat /var/lib/firm-chat/data
render "$FILES/firm-chat.env" | put 644 root:root /etc/firm-ai/firm-chat.env
put 755 root:root /usr/local/libexec/firm-ai/firm-chat-start < "$FILES/firm-chat-start"
render "$FILES/firm-chat.service" | put 644 root:root /etc/systemd/system/firm-chat.service
if [ ! -e /var/lib/firm-chat/first-downloads-done ] && [ "$SKIP_CHAT_DL" = 0 ]; then
  # What the chat page fetches from the internet once (its text-splitting table and embedding model); after this it runs offline.
  runuser -u firm-chat -- env HF_HUB_DISABLE_PROGRESS_BARS=1 HOME=/var/lib/firm-chat DATA_DIR=/var/lib/firm-chat/data TIKTOKEN_CACHE_DIR=/var/lib/firm-chat/data/cache/tiktoken /opt/firm-chat/venv/bin/python - <<'PY'
import tiktoken
tiktoken.get_encoding("cl100k_base")
from huggingface_hub import snapshot_download
snapshot_download("sentence-transformers/all-MiniLM-L6-v2")
PY
  touch /var/lib/firm-chat/first-downloads-done; chown firm-chat:firm-chat /var/lib/firm-chat/first-downloads-done; CHANGED+=(chat-downloads); note "first downloads done; the chat page now starts in offline mode"
fi

# --- 9. Start everything ----------------------------------------------------------------------------------------------------------------------------
say "9. Services"
if changed /etc/systemd/system/ollama.service || changed /etc/systemd/system/ollama-warm.service || changed /etc/systemd/system/taxintake.service \
   || changed /etc/systemd/system/firm-chat.service || changed /etc/systemd/system/caddy.service; then systemctl daemon-reload; fi
if changed /etc/nftables.conf || ! nft list table inet firm_ai >/dev/null 2>&1; then nft -f /etc/nftables.conf; fi
systemctl enable nftables >/dev/null 2>&1; systemctl is-active --quiet nftables || systemctl start nftables
restart() { # restart UNIT WHAT-CHANGED...: restart when one of them changed, otherwise only make sure it is enabled and running
  local u="$1"; shift; local c
  systemctl enable "$u" >/dev/null 2>&1
  for c in "$@"; do if changed "$c"; then systemctl restart "$u"; note "restarted $u"; return; fi; done
  systemctl is-active --quiet "$u" || { systemctl start "$u"; note "started $u"; }
}
restart ollama /etc/systemd/system/ollama.service ollama-binary
if [ "$SKIP_MODEL" = 0 ]; then
  for _ in $(seq 1 30); do curl -fsS http://127.0.0.1:11434/api/version >/dev/null 2>&1 && break; sleep 1; done
  have="$(runuser -u ollama -- env HOME=/var/lib/ollama OLLAMA_HOST=127.0.0.1:11434 /usr/local/bin/ollama list 2>/dev/null | awk 'NR>1{print $1}' | grep -Fx "${CONF[MODEL]}" || true)"
  [ -n "$have" ] || { runuser -u ollama -- env HOME=/var/lib/ollama OLLAMA_HOST=127.0.0.1:11434 /usr/local/bin/ollama pull "${CONF[MODEL]}"; note "pulled ${CONF[MODEL]}"; }
  printf '%s\n' "${CONF[MODEL]}" | put 644 root:root /var/lib/firm-ai/model-ready
  systemctl enable ollama-warm >/dev/null 2>&1; systemctl is-active --quiet ollama-warm || systemctl start --no-block ollama-warm
fi
restart taxintake /etc/systemd/system/taxintake.service taxintake-app /var/lib/taxintake/config.json
restart firm-chat /etc/systemd/system/firm-chat.service /usr/local/libexec/firm-ai/firm-chat-start /etc/firm-ai/firm-chat.env /etc/firm-ai/secrets/oidc-client-secret open-webui chat-downloads
if changed caddy-binary || changed /etc/systemd/system/caddy.service || ! systemctl is-active --quiet caddy; then
  systemctl enable caddy >/dev/null 2>&1; systemctl restart caddy; note "restarted caddy"
elif changed /etc/caddy/Caddyfile; then systemctl reload caddy; note "reloaded caddy"; fi

say "Done"
if [ -n "${REBOOT_NEEDED:-}" ]; then echo "Reboot this machine now, then run install.sh again: the NVIDIA driver loads at boot."; fi
echo "Next: the firm's administrator signs in to https://${CONF[CHAT_NAME]} first (that person becomes the chat page's administrator),"
echo "then opens https://${CONF[INTAKE_NAME]}:8443/setup to create the intake database. Every day's tasks are in deploy/daily-tasks.html."
