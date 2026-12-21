# GeetaTalks

Automated YouTube Shorts pipeline for **GeetaTalks** — rendering cinematic **50–60 second** (target **~55–58s**) vertical **Impasto Oil Painting** mini-films with [Lemo-Opuscar](https://github.com/lemomo-ai/lemo-opuscar.git), narrated in a soft female Hindi/Hinglish storytelling voice (`hi-IN-SwaraNeural`).

Full permanent production rules live in **[`AUTOPILOT_RULES.md`](AUTOPILOT_RULES.md)**.

## Repository Structure

| File | Purpose |
| --- | --- |
| `AUTOPILOT_RULES.md` | Authoritative autopilot spec: cooldown, OAuth checks, clean branding, 5-scene Impasto story arc, `hi-IN-SwaraNeural` voice + `-16 LUFS` mastering, QA, and upload rules. |
| `shlokas.json` | Locked style (`["impasto"]`), rotation state (`last_style_index`), `schedule_slots_ist` (`07:00`, `13:00`, `19:00`), `last_scheduled_at` cooldown timestamp, and all **701** Bhagavad Gita Sanskrit verses with internal IDs, rolling `scheduled_slot_ist`, and `done` flags (14 iconic verses first, then remaining verses in canonical order). |
| `autopilot_preflight.py` | Runs `git pull`, enforces cooldown (`< 4.5h` ago or `<= 3h` future), validates OAuth token refresh against `oauth2.googleapis.com`, checks required dependencies, and prints the next pending shloka + recommended IST slot (`07:00`, `13:00`, or `19:00`). |
| `audio_pipeline.py` | Generates narration via `hi-IN-SwaraNeural` (`rate="-10%"`, `pitch="-2Hz"`), applies warmth/de-harshness EQ + subtle room tail, mixes music bed at `-20 dB`, limits at `0.89`, and normalizes to `-16 LUFS` (`TP <= -1.5 dBTP`). |
| `upload_youtube.py` | CLI resumable uploader (`youtube.videos().insert` as `private` with scheduled `publishAt`). Refuses robotic verse codes (`BG x.y`, `Chapter x`) in titles. |
| `setup.sh` | Checks `node`, `ffmpeg`, `ffprobe`, `python3`, installs Python dependencies (`google-auth`, `google-api-python-client`, `edge-tts`, `numpy`, `scipy`, `soundfile`, `pillow`), checks Devanagari fonts, and clones `lemo-opuscar` if missing. |
| `PRIVACY.md` | Privacy policy for the GeetaTalks Google OAuth app (single-owner automation, no third-party data collected). |

*(Based on a fork of `lemomo-ai/lemo-opuscar`, so all `styles/`, `core/`, and `tools/` directories remain available.)*

## Upgraded Autopilot Workflow

1. **Preflight & Cooldown:**
   ```bash
   python3 autopilot_preflight.py
   ```
   Pulls `main`, checks `last_scheduled_at` cooldown (skips if `< 4.5h` ago or `<= 3h` in the future), verifies OAuth refresh against `oauth2.googleapis.com` (fails loudly on DNS/network/auth errors), verifies `ffmpeg`, `ffprobe`, `edge-tts`, and `google-api-python-client`, and outputs the next shloka + `recommended_publish_at` (`07:00`, `13:00`, or `19:00` IST).
2. **Script & Voice (`50–60s`, target `~55–58s`):**
   - Sanskrit shloka only (no copyrighted translations); original heartfelt Hindi/Hinglish narration.
   - Voice: `hi-IN-SwaraNeural` (`rate="-10%"`, `pitch="-2Hz"`) — never `hi-IN-MadhurNeural`.
   - EQ + subtle room tail, music bed `-20 dB` under voice, `alimiter=limit=0.89`, two-pass loudnorm **`-16 LUFS`**.
3. **5-Scene Impasto Film (`1080×1920`, `24 fps`, H.264 `yuv420p`):**
   - Scene 1 (`0–9s`): The Struggle
   - Scene 2 (`9–21s`): The Battlefield / Setting
   - Scene 3 (`21–35s`): Divine Presence (majestic Lord Krishna / Arjuna in painterly chiaroscuro & aura — no crude cartoon faces)
   - Scene 4 (`35–48s`): Shloka & Awakening (clean Devanagari verse inside safe margins)
   - Scene 5 (`48–58s`): Peace & Resolution (1-line Hinglish takeaway)
   - **Clean Branding:** No `BG x.y` or `Chapter x, Verse y` codes on screen or in YouTube titles!
4. **QA & Scheduled Upload (Daily IST Slots: `07:00`, `13:00`, `19:00`):**
   - Verify with `ffprobe`, `blackdetect`, `ebur128` (`-16 LUFS`, `<= -1.5 dBTP`), and visually inspect an 8-frame contact sheet spanning all 5 scenes.
   - Upload via:
     ```bash
     python3 upload_youtube.py <video_path> "<story_title #Shorts>" "<description>" "<YYYY-MM-DDTHH:MM:00+05:30>"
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
