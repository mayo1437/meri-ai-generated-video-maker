#!/bin/sh
# Build stills + silent video. Requires python3 + Pillow + numpy + ffmpeg,
# Noto Serif + Noto Serif Devanagari fonts. No browser needed.
set -e
cd "$(dirname "$0")"
python3 render_film.py --all
ffprobe -v error -show_entries stream=width,height,r_frame_rate,codec_name,pix_fmt \
  -show_entries format=duration -of default=noprint_wrappers=1 out/silent.mp4
