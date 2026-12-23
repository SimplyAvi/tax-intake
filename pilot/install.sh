#!/bin/bash
# Installs the tax intake pilot on the office Mac. Run it once, from this folder:  ./install.sh
# Needs network once (uv, Python packages, the model). Afterwards the app makes no outside connection.
#   --skip-model       do not download the model (it is already pulled)
#   --no-launchagent   do not start the app at login
#   --model NAME       use another Ollama model (default qwen3.8:27b)
set -euo pipefail

MODEL="qwen3.8:27b"
SKIP_MODEL=0
LAUNCHAGENT=1
while [ $# -gt 0 ]; do
  case "$1" in
    --skip-model) SKIP_MODEL=1 ;;
    --no-launchagent) LAUNCHAGENT=0 ;;
    --model) MODEL="$2"; shift ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

SRC="$(cd "$(dirname "$0")" && pwd)"
HOME_DIR="${TAI_HOME:-$HOME/Library/Application Support/TaxIntake}"
APP_DIR="$HOME_DIR/app"
PORT=8765
say() { printf '\n== %s\n' "$*"; }
die() { printf '\nStopped: %s\n' "$*" >&2; exit 1; }

say "1. Checking this Mac"
[ "$(uname -s)" = "Darwin" ] || die "this installer is for macOS."
if [ "${TAI_ALLOW_NO_FILEVAULT:-0}" != "1" ]; then
  fdesetup status 2>/dev/null | grep -q "FileVault is On" \
    || die "FileVault is off. Turn it on in System Settings, Privacy & Security, FileVault. Client documents must sit on an encrypted disk."
fi
echo "FileVault is on."
command -v swiftc >/dev/null 2>&1 || die "the Xcode command line tools are missing (the Mac's text reader is built with them). Run: xcode-select --install, then run this again."

say "2. Tools: uv and Ollama"
if ! command -v uv >/dev/null 2>&1; then
  command -v brew >/dev/null 2>&1 || die "uv is not installed and Homebrew is missing. Install uv (https://docs.astral.sh/uv/) and run this again."
  brew install uv
fi
if ! command -v ollama >/dev/null 2>&1; then
  command -v brew >/dev/null 2>&1 || die "Ollama is not installed. Install it from https://ollama.com/download and run this again."
  brew install ollama
fi
case "${OLLAMA_HOST:-127.0.0.1}" in
  127.0.0.1*|localhost*|"") ;;
  *) die "OLLAMA_HOST is set to ${OLLAMA_HOST}. The model server must listen on 127.0.0.1 only; unset it." ;;
esac
echo "uv $(uv --version | awk '{print $2}'), $(ollama --version 2>/dev/null | tail -1)"

say "3. The model ($MODEL)"
# Ollama must come back after a restart of this Mac. A Homebrew install runs as a login service; the Ollama app starts itself at login.
if command -v brew >/dev/null 2>&1 && brew list ollama >/dev/null 2>&1; then
  # Registered whether or not Ollama already answers (for example from a Terminal "ollama serve"): the service is what returns after a restart.
  brew services start ollama || echo "Could not register the Ollama login service; run: brew services start ollama"
  sleep 4
elif ! curl -fsS --max-time 3 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  echo "Starting Ollama..."
  (nohup ollama serve >/dev/null 2>&1 &)
  echo "Ollama was started for now. It starts again after a restart only if you installed the Ollama app (it opens at login); otherwise run: brew install ollama && brew services start ollama"
  sleep 4
fi
if [ "$SKIP_MODEL" = "1" ]; then
  echo "Skipped."
else
  if ollama list | awk 'NR>1{print $1}' | grep -qx "$MODEL"; then echo "Already pulled."; else ollama pull "$MODEL"; fi
fi

say "4. The app"
mkdir -p "$APP_DIR"
chmod 700 "$HOME_DIR"
# The data folder (database, settings) sits beside app/ and is never touched here.
rsync -a --delete --exclude .venv "$SRC/taipilot" "$SRC/pyproject.toml" "$SRC/uv.lock" "$APP_DIR/" 2>/dev/null || {
  rm -rf "$APP_DIR/taipilot"; cp -R "$SRC/taipilot" "$SRC/pyproject.toml" "$APP_DIR/"; [ -f "$SRC/uv.lock" ] && cp "$SRC/uv.lock" "$APP_DIR/"; }
( cd "$APP_DIR" && if [ -f uv.lock ]; then uv sync --frozen --python 3.12; else uv sync --python 3.12; fi )
"$APP_DIR/.venv/bin/python" -c "import taipilot.web, sqlcipher3; print('App and encrypted database library load.')"

say "5. Start at login"
START="$HOME_DIR/start.sh"
cat > "$START" <<EOS
#!/bin/bash
cd "$APP_DIR" && exec "$APP_DIR/.venv/bin/python" -m taipilot --home "$HOME_DIR" serve
EOS
chmod 700 "$START"
OPEN="$HOME_DIR/Open Tax Intake.command"
printf '#!/bin/bash\nopen http://127.0.0.1:%s/\n' "$PORT" > "$OPEN"
chmod 700 "$OPEN"
if [ "$LAUNCHAGENT" = "1" ]; then
  PLIST="$HOME/Library/LaunchAgents/com.taxintake.pilot.plist"
  mkdir -p "$HOME/Library/LaunchAgents"
  cat > "$PLIST" <<EOP
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.taxintake.pilot</string>
<key>ProgramArguments</key><array><string>$START</string></array>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/>
<key>StandardErrorPath</key><string>$HOME_DIR/app.log</string><key>StandardOutPath</key><string>$HOME_DIR/app.log</string>
</dict></plist>
EOP
  launchctl bootout "gui/$(id -u)/com.taxintake.pilot" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$PLIST"
  echo "The app starts at login."
else
  echo "Not started at login. Start it with: $START"
fi

say "Done"
echo "Open  $OPEN  (or http://127.0.0.1:$PORT/) to create the database and the office administrator."
echo "The page is served to this Mac only. See INSTALL.md to allow one office address."
