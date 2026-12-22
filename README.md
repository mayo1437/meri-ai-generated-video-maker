# GeetaTalks

Bhagavad Gita YouTube Shorts, made as directed impasto mini-films:
1080×1920, **24 fps**, narrated in an old man's soothing, weighty Hindi
voice (`hi-IN-MadhurNeural`), mastered to **−14 LUFS**. GeetaTalks exists
to genuinely educate people — quality and reverence over upload volume,
with a **human approval gate before every upload**.

Full production rules: **[`AUTOPILOT_RULES.md`](AUTOPILOT_RULES.md)** (v4).

## Pipeline (v4)

| File | Purpose |
| --- | --- |
| `AUTOPILOT_RULES.md` | Directed workflow: treatment (3 structures), style frames, fresh Devanagari narration, semantic timings, ASR check, contact-sheet QA ×2 + fix round, retained source, human approval, quality cadence. |
| `shlokas.json` | 701 shlokas + state (`status`, `video_id`, `publish_at`, `attempts`, `script_hash`, … migrated in code with defaults). |
| `autopilot_preflight.py` | One scheduling policy (next 07/13/19 IST slot, ≥90 min ahead, ≥4.5h spacing), cooldown, idempotent claim/mark state helpers, safe git (fetch + ff-only, dirty check), OAuth + dependency checks. `--dry-run` / `--json` / `--claim` / `--no-pull`. |
| `audio_pipeline.py` | Reachable TTS CLI (`tts` Devanagari lines file → per-line WAVs + `timings.json`), semantic line timings, single mastering pass (`master`: gentle EQ once, bed loop/trim/fade/duck + gain clamp, loudnorm last to −14 LUFS / TP ≤ −1.5 dBTP, asserted). |
| `geetatalks_qa.py` | ffprobe / blackdetect / ebur128 pass-fail QA + 8-frame contact sheet. |
| `upload_youtube.py` | Validated resumable uploader: ffprobe format gate, future tz-aware `publish_at`, title ≤95 + `#Shorts`, adhyay 1–18 with description correction, `video/mp4`, Hindi language metadata, synthetic-media disclosure, retry backoff, post-upload verify, `--dry-run` with no credentials. |
| `setup.sh` | `.venv-geetatalks` + pinned `requirements-geetatalks.txt`, `npm ci` for the in-repo toolkit (no duplicate clone), Playwright Chromium attempt, Noto Serif Devanagari check, no sudo by default. |
| `tests/test_geetatalks_pipeline.py` | Stdlib unittest suite (no network, no secrets). |
| `geetatalks/films/` | Per-film source, `TREATMENT.md`, poster, `.srt` — retained and tracked; renders/temp/secrets ignored. |

## Quick start

```bash
./setup.sh
source .venv-geetatalks/bin/activate
python3 autopilot_preflight.py --dry-run --json
python3 -m unittest discover -s tests -v
```

Then follow the directed workflow in `AUTOPILOT_RULES.md`: treatment →
style frames → fresh narration → ASR check → film → master → QA ×2 with
a fix round → **human approval** → scheduled upload → mark state.

## Required environment secrets (upload only)

| Secret | Description |
| --- | --- |
| `YT_CLIENT_ID` | Google Cloud OAuth 2.0 Client ID |
| `YT_CLIENT_SECRET` | Google Cloud OAuth 2.0 Client Secret |
| `YT_REFRESH_TOKEN` | OAuth 2.0 refresh token with the `youtube.upload` scope |

See [`PRIVACY.md`](PRIVACY.md). Based on a fork of `lemomo-ai/lemo-opuscar`;
upstream `styles/`, `core/` and `plugin/` remain available untouched.

## Automation roadmap (Sheets-driven)

Planned operating model: hooks approved by Suhani in a Google Sheet
(schema + scheduled-runner design in `AUTOPILOT_RULES.md` §6), automatic
rendering with scripted QA, posting to YouTube + Instagram with
caption/hashtags, analytics reviewed manually. Google Sheets and
Instagram are not connected yet (2026-12-23); YouTube uses per-channel
OAuth secrets via `upload_youtube.py`. No automated posting until the
sample film is approved and connectors are verified.
