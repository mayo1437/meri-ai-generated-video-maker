#!/usr/bin/env bash
# GeetaTalks v4 setup.
#
# - Python deps go into a project venv (.venv-geetatalks) from the pinned
#   requirements-geetatalks.txt. Nothing is installed globally.
# - The lemo-opuscar toolkit already lives in this repo (core/, styles/,
#   package.json): `npm ci` installs it here. There is NO second clone.
# - No sudo by default. System packages are only installed when you
#   explicitly pass --install-system-deps (apt-based systems).
#
# Usage: ./setup.sh [--install-system-deps]
set -euo pipefail

cd "$(dirname "$0")"
INSTALL_SYSTEM_DEPS=0
for arg in "$@"; do
  case "$arg" in
    --install-system-deps) INSTALL_SYSTEM_DEPS=1 ;;
    *) echo "Unknown argument: $arg (usage: ./setup.sh [--install-system-deps])" >&2; exit 2 ;;
  esac
done

echo "=== GeetaTalks v4 setup ==="

# --- system tools (checked, not silently installed) -------------------------
missing=0
for cmd in python3 node npm ffmpeg ffprobe; do
  if command -v "$cmd" >/dev/null 2>&1; then
    echo "[OK] $cmd -> $(command -v "$cmd")"
  else
    echo "[MISSING] $cmd is not installed or not on PATH." >&2
    missing=1
  fi
done

# Noto Serif Devanagari specifically (not just any Devanagari font):
# Sanskrit matras must render crisply and consistently.
font_ok=0
if command -v fc-list >/dev/null 2>&1 && fc-list | grep -qi "Noto Serif Devanagari"; then
  echo "[OK] Noto Serif Devanagari font found"
  font_ok=1
else
  echo "[MISSING] Noto Serif Devanagari font not found via fc-list." >&2
  missing=1
fi

if [ "$missing" -ne 0 ]; then
  if [ "$INSTALL_SYSTEM_DEPS" -eq 1 ] && command -v apt-get >/dev/null 2>&1; then
    echo "Installing system packages (explicit --install-system-deps)..."
    sudo apt-get update -qq
    sudo apt-get install -y -qq ffmpeg fonts-noto-core fonts-noto-extra
    fc-cache -f >/dev/null 2>&1 || true
    echo "Re-run ./setup.sh to verify; install python3/node>=20 manually if still missing."
  else
    echo "Install the missing tools above, or re-run with --install-system-deps" >&2
    echo "(apt only; uses sudo) for ffmpeg + Noto fonts. Node >= 20 and" >&2
    echo "Python >= 3.11 must come from your OS/package manager." >&2
  fi
  exit 1
fi
[ "$font_ok" -eq 1 ] || exit 1

# --- version gates -----------------------------------------------------------
python3 - <<'PY'
import sys
if sys.version_info < (3, 11):
    sys.exit(f"Python >= 3.11 required, found {sys.version.split()[0]}")
print(f"[OK] python {sys.version.split()[0]}")
PY

node_major="$(node --version | sed -E 's/^v([0-9]+).*/\1/')"
if [ "$node_major" -lt 20 ]; then
  echo "Node >= 20 required, found $(node --version)." >&2
  exit 1
fi
echo "[OK] node $(node --version)"

# --- Python venv + pinned deps ----------------------------------------------
if [ ! -x .venv-geetatalks/bin/python ]; then
  echo "Creating venv .venv-geetatalks ..."
  python3 -m venv .venv-geetatalks
fi
.venv-geetatalks/bin/python -m pip install --upgrade pip
.venv-geetatalks/bin/python -m pip install -r requirements-geetatalks.txt
echo "[OK] Python deps installed into .venv-geetatalks (pinned)"

# --- Node toolkit (already in this repo; no duplicate clone) -----------------
if [ -f package-lock.json ]; then
  npm ci
else
  echo "[WARN] package-lock.json missing; falling back to npm install." >&2
  npm install
fi
echo "[OK] Node toolkit installed from this repo (no extra clone)"

# --- Playwright Chromium (attempt; system Chrome is an acceptable fallback) --
if npm exec -- playwright-core install chromium; then
  echo "[OK] Playwright Chromium installed"
else
  echo "[WARN] Playwright Chromium install failed; rendering will need a" >&2
  echo "       system Chrome/Chromium. Check before rendering." >&2
fi

echo "=== Setup complete ==="
echo "Activate with: source .venv-geetatalks/bin/activate"
echo "Next: python3 autopilot_preflight.py --dry-run --json"
