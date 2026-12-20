#!/usr/bin/env bash
set -euo pipefail

echo "=== GeetaTalks Environment Setup ==="

# 1. Check required system binaries
missing=0
for cmd in node ffmpeg python3; do
  if command -v "$cmd" >/dev/null 2>&1; then
    echo "[OK] $cmd -> $(command -v "$cmd")"
  else
    echo "[MISSING] $cmd is not installed or not on PATH." >&2
    missing=1
  fi
done

if [ "$missing" -ne 0 ]; then
  echo "Error: Please install the missing tools listed above and re-run setup.sh." >&2
  exit 1
fi

# 2. Install Python dependencies for YouTube upload
echo "Installing Python dependencies (google-auth, google-api-python-client)..."
python3 -m pip install --upgrade google-auth google-api-python-client

# 3. Clone Lemo-Opuscar if not already present
OPUSCAR_DIR="$HOME/lemo-opuscar"
if [ -d "$OPUSCAR_DIR" ]; then
  echo "[OK] Lemo-Opuscar already exists at $OPUSCAR_DIR"
else
  echo "Cloning Lemo-Opuscar (--depth 1) into $OPUSCAR_DIR..."
  git clone --depth 1 https://github.com/lemomo-ai/lemo-opuscar.git "$OPUSCAR_DIR"
fi

echo "=== Setup complete ==="
