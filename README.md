# GeetaTalks

Automated YouTube Shorts pipeline for **GeetaTalks** — rendering dynamic **Impasto Oil Painting** mini-films at **1080×1920, 35 fps** with [Lemo-Opuscar](https://github.com/lemomo-ai/lemo-opuscar.git), narrated in a deep, calm, wise-elder Hindi/Hinglish voice (`hi-IN-MadhurNeural`, `pitch="-8Hz"`, `rate="+2%"`).

Full permanent production rules live in **[`AUTOPILOT_RULES.md`](AUTOPILOT_RULES.md)** (v3).

## Repository Structure

| File | Purpose |
| --- | --- |
| `AUTOPILOT_RULES.md` | Authoritative v3 autopilot spec: preflight/cooldown, natural voice-driven duration (`<= 59.5s`), **35 fps** dynamic 5-beat Impasto storytelling, `hi-IN-MadhurNeural` wise-elder voice + `-15.5 LUFS` mastering, clean branding, QA, and upload rules. |
| `shlokas.json` | Locked style (`["impasto"]`), rotation state (`last_style_index`), `schedule_slots_ist` (`07:00`, `13:00`, `19:00` reference slots), `last_scheduled_at` cooldown timestamp, and all **701** Bhagavad Gita Sanskrit verses with internal IDs and `done` flags. |
| `autopilot_preflight.py` | Runs `git pull`, enforces cooldown (`< 4.5h` ago or `<= 3h` future → `"Skipping — cooldown active."`), validates live OAuth refresh against `oauth2.googleapis.com`, checks dependencies (`ffmpeg`, `ffprobe`, `edge-tts`, `google-api-python-client`), and prints the next pending shloka. |
| `audio_pipeline.py` | Enforces `hi-IN-MadhurNeural` (`pitch="-8Hz"`, `rate="+2%"`, forbidding `hi-IN-SwaraNeural`), applies broadcast EQ + compression + subtle room tail, mixes music bed at `-22 dB`, limits with `alimiter=limit=0.84:level=false`, normalizes to **`-15.5 LUFS`** (`TP <= -1.5 dBTP`), and computes proportional 5-beat timings at **35 fps** (`<= 59.5s`). |
| `upload_youtube.py` | CLI resumable uploader (`youtube.videos().insert` as `private` with scheduled `publishAt`). Refuses robotic verse codes (`BG x.y`, `Chapter x`, `Verse x`, `Gita x.y`) in titles. |
| `setup.sh` | Checks `node`, `ffmpeg`, `ffprobe`, `python3`, installs Python dependencies (`google-auth`, `google-api-python-client`, `edge-tts`, `numpy`, `scipy`, `soundfile`, `pillow`), checks Devanagari fonts, and clones `lemo-opuscar` if missing. |
| `PRIVACY.md` | Privacy policy for the GeetaTalks Google OAuth app (single-owner automation, no third-party data collected). |

*(Based on a fork of `lemomo-ai/lemo-opuscar`, so all `styles/`, `core/`, and `tools/` directories remain available.)*

## v3 Autopilot Workflow

1. **Setup & Preflight:**
   ```bash
   python3 autopilot_preflight.py
   ```
   Pulls `main`, checks `last_scheduled_at` cooldown (`4.5h` past / `3h` future), verifies live OAuth refresh against `oauth2.googleapis.com`, and checks `ffmpeg`, `ffprobe`, `edge-tts`, and `google-api-python-client` (run `./setup.sh` if anything is missing). Fails loudly on network/auth errors.
2. **Natural Duration & Voice (`28–55s` typical, strictly `<= 59.5s`):**
   - Never stretch speech or pad dead air to hit 60s. First **2.5s = immediate hook**.
   - Sanskrit shloka only (no copyrighted translations); fresh, punchy Hinglish storytelling.
   - Voice: **`hi-IN-MadhurNeural`** (`pitch="-8Hz"`, `rate="+2%"`) — `hi-IN-SwaraNeural` is forbidden.
   - Mastering: `highpass=f=70,lowpass=f=8500,equalizer=f=150:t=q:w=1.0:g=2.5,equalizer=f=2800:t=q:w=1.2:g=1.5,equalizer=f=4500:t=q:w=1.8:g=-2.5,acompressor=threshold=-18dB:ratio=2.5:attack=15:release=180` + subtle room tail, bed **`-22 dB`** below narration, `alimiter=limit=0.84:level=false`, two-pass loudnorm **`-15.5 LUFS`** (`TP <= -1.5 dBTP`).
3. **Dynamic 5-Beat Impasto Film (`1080×1920`, `35 fps`, H.264 `yuv420p`):**
   - Map beats proportionally via `python3 audio_pipeline.py beats <audio_duration_s> --tail 1.5`:
     - `0%–18%`: Hook / Struggle
     - `18%–38%`: Setting / Tension
     - `38%–62%`: Divine Presence (majestic Lord Krishna / Arjuna via chiaroscuro & aura — no crude cartoon faces)
     - `62%–82%`: Shloka & Awakening (crisp Devanagari verse inside safe margins)
     - `82%–100%`: Payoff & Stillness (1-line Hinglish takeaway + `~1.5s` gentle tail)
   - **Clean Branding:** No `BG x.y`, `Chapter x`, or `Verse x` codes on screen or in YouTube titles. Always include **`Geeta Adhyay <N>`** (e.g., `Geeta Adhyay 2`) in the **caption/description** (`#GeetaAdhyay #GeetaAdhyay<N> ...`) and **keywords/tags** (`upload_youtube.py` adds `GeetaAdhyay`, `Geeta`, `Geeta Adhyay <N>`, `GeetaAdhyay<N>`, and `BhagavadGitaAdhyay<N>` automatically).
4. **QA & Scheduled Upload (`+90 min` IST):**
   - Verify with `ffprobe` (`<= 59.5s`, `1080×1920`, `35 fps`, H.264 `yuv420p`, AAC audio), `blackdetect`, `ebur128` (`≈ -15.5 LUFS`, `<= -1.5 dBTP`), and inspect an 8-frame contact sheet spanning all 5 beats.
   - Upload via:
     ```bash
     python3 upload_youtube.py <video_path> "<story_title #Shorts>" "<description_with_Geeta_Adhyay_N>" "<YYYY-MM-DDTHH:MM:00+05:30>" --adhyay <N>
     ```
   - Only after upload succeeds: mark `"done": true`, update `"last_scheduled_at"`, and push **only `shlokas.json`** to `origin/main`.

## Required Environment Secrets

| Secret | Description |
| --- | --- |
| `YT_CLIENT_ID` | Google Cloud OAuth 2.0 Client ID |
| `YT_CLIENT_SECRET` | Google Cloud OAuth 2.0 Client Secret |
| `YT_REFRESH_TOKEN` | OAuth 2.0 Refresh Token authorized with the `youtube.upload` scope |

## Privacy Policy

See [`PRIVACY.md`](PRIVACY.md).
