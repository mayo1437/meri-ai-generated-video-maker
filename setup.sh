#!/usr/bin/env bash
set -euo pipefail

echo "=== GeetaTalks Environment Setup ==="

# 1. Check required core system binaries (auto-install ffmpeg/ffprobe & Devanagari fonts if apt is available)
if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v ffprobe >/dev/null 2>&1; then
  if command -v apt-get >/dev/null 2>&1; then
    echo "Installing ffmpeg, ffprobe, and Noto Devanagari fonts..."
    sudo apt-get update -qq
    sudo apt-get install -y -qq ffmpeg fonts-noto-core fonts-lohit-deva
    fc-cache -f >/dev/null 2>&1 || true
  fi
fi

missing=0
for cmd in node ffmpeg ffprobe python3; do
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

# 2. Check Devanagari font availability
if fc-list :lang=hi 2>/dev/null | grep -qi "noto"; then
  echo "[OK] Noto Devanagari fonts installed"
elif command -v apt-get >/dev/null 2>&1; then
  echo "Installing Noto Devanagari fonts..."
  sudo apt-get update -qq
  sudo apt-get install -y -qq fonts-noto-core fonts-lohit-deva
  fc-cache -f >/dev/null 2>&1 || true
else
  echo "[WARN] Noto Devanagari font not found; install Noto Serif Devanagari for crisp Sanskrit matras." >&2
fi

# 3. Install Python dependencies for YouTube upload, voiceover, and audio/video tooling
echo "Installing Python dependencies (google-auth, google-api-python-client, edge-tts, numpy, scipy, soundfile, pillow)..."
python3 -m pip install --upgrade google-auth google-api-python-client edge-tts numpy scipy soundfile pillow

# 4. Clone Lemo-Opuscar if not already present
OPUSCAR_DIR="$HOME/lemo-opuscar"
if [ -d "$OPUSCAR_DIR" ]; then
  echo "[OK] Lemo-Opuscar already exists at $OPUSCAR_DIR"
else
  echo "Cloning Lemo-Opuscar (--depth 1) into $OPUSCAR_DIR..."
  git clone --depth 1 https://github.com/lemomo-ai/lemo-opuscar.git "$OPUSCAR_DIR"
fi

echo "=== Setup complete ==="
