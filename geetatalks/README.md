# GeetaTalks — film visuals

Code-drawn impasto films for GeetaTalks (Shrimad Bhagavad Gita, one shloka
per Short; chapter credited in description metadata, no verse code on
screen). Style invariants: `../styles/impasto/STYLE.md`.

- `engine/impasto.py` — reusable deterministic palette-knife renderer
  (Python/PIL/numpy, no browser): value-first plates, strokes confined to
  shape regions, underpainting, ridge highlight/shadow lip, fixed seeds
  (static paint never boils), grey↔colour stroke versions, raking light.
- `films/mann-thaharta-hai/` — sample film (Adhyay 6, restless mind):
  `TREATMENT.md`, `timeline.json`, `render_film.py --stills|--video|--all`,
  `build.sh`, `captions.srt`, `poster.jpg`, `contact-sheet.jpg`, `stills/`,
  `out/silent.mp4` (1080×1920, 24 fps, H.264 yuv420p, CRF 15, silent —
  voice/music added by coordinator).

Retime a film to real voice durations by editing `lines[].duration` in its
`timeline.json` only; shots and captions follow.
