# GeetaTalks Autopilot Rules

Permanent production rules for every automated GeetaTalks YouTube Short on `mayo1437/meri-ai-generated-video-maker`, starting with the next pending shloka in `shlokas.json` (after `2.47`).

---

## 1. Environment & Setup (Every Fresh Container)

1. Pull the latest `main` branch from `mayo1437/meri-ai-generated-video-maker`.
2. **Cooldown check (`shlokas.json` → `last_scheduled_at`):**
   - If the last scheduled timestamp is **less than 4.5 hours ago**, OR still **within 3 hours in the future**, print exactly:
     ```
     Skipping — cooldown active.
     ```
     and exit immediately without rendering or uploading.
3. **OAuth token check:**
   - Verify `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, and `YT_REFRESH_TOKEN` exist (never print secret values).
   - Refresh the OAuth token against `https://oauth2.googleapis.com/token`.
   - If DNS/network or authentication fails, **fail loudly** (non-zero exit) and do **NOT** render or mark anything done.
4. **Dependencies check:**
   - Ensure `ffmpeg`, `ffprobe`, `edge-tts`, `google-auth`, and `google-api-python-client` (plus `node`, `python3`, and Devanagari fonts) are installed before rendering. Run `./setup.sh` if any are missing.

Run the automated preflight helper before every cycle:

```bash
python3 autopilot_preflight.py
```

*(Exits `0` after printing `"Skipping — cooldown active."` when cooldown blocks a run, or `0` with `"PREFLIGHT_OK"` + next shloka metadata when clear to render. Exits non-zero on token/network/dependency failure.)*

---

## 2. Format, Length & Clean Branding

- **Video format:** Vertical **1080×1920 (9:16)**, **24 fps**, H.264 `yuv420p`, **50–60 seconds** (target **~55–58s**) so every Short tells a complete, unhurried story with real emotional payoff.
- **Signature style:** `"styles"` is permanently locked to `["impasto"]` in `shlokas.json`.
- **No robotic verse codes on screen or in titles:**
  - **DO NOT** display `BG 2.47`, `BG 2.20`, `Chapter 2, Verse 47`, or similar reference codes on screen or in YouTube titles.
  - Keep internal IDs strictly inside `shlokas.json` to track progress.
  - On screen, show only the poetic **Devanagari Sanskrit shloka** (with an optional tiny subtle `श्रीमद्भगवद्गीता` watermark) and clean emotional Hinglish captions.
  - Write YouTube titles purely around the **story and emotion** (max 95 chars, ending with `#Shorts`), e.g.:
    `Jab Himmat Toot Jaye | Shri Krishna Ki Seekh #Shorts`
  - Put clean hashtags in the YouTube description:
    `#BhagavadGita #ShriKrishna #GeetaTalks #Shorts #Spirituality #HindiMotivation`

---

## 3. Visual Style — Cinematic 5-Scene Impasto Story with Divine Presence

**No static single-backdrop videos.** Every Short must play like a painted mini-film using Lemo-Opuscar's Impasto Oil Painting engine (`styles/impasto/`), with **5 animated scenes**, continuous camera drift/zoom, shifting lighting, and rich palette-knife brushstroke transitions:

| Scene | Time | Beat | Visual Direction |
| --- | --- | --- | --- |
| **Scene 1** | `0–9s` | **The Struggle** | Relatable human moment of stress, fear, or confusion — shadowed silhouette bowing head, swirling storm clouds, heavy rain or dust at dusk. |
| **Scene 2** | `9–21s` | **The Battlefield / Setting** | Build the atmosphere (vast Kurukshetra dawn mist, flickering oil lamps, silent Yamuna riverbank under moonlight, swirling cosmic void) as tension builds. |
| **Scene 3** | `21–35s` | **Divine Presence** | Introduce **Lord Krishna** (and Arjuna where it fits the story) with deep reverence in luminous Impasto oil painting — glowing golden halo, peacock feather crown (*mor-pankh*), flowing *pitambar* saffron-gold robes, *bansuri* flute, grand golden chariot (*rath*) with white horses. Depict deities majestically using painterly chiaroscuro, radiant rim-light, 3/4 or back silhouettes, or glowing cosmic aura — **NO crude or distorted cartoon faces**. |
| **Scene 4** | `35–48s` | **Shloka & Awakening** | Dramatic palette-knife sweep as divine golden rays / Sudarshan mandala / blooming lotus light parts the storm. Display the **Devanagari Sanskrit verse** cleanly inside safe margins (`140px` top, `320px` bottom, `90px` sides) using a proper Devanagari font (`Noto Serif Devanagari`). |
| **Scene 5** | `48–58s` | **Peace & Resolution** | Calm, luminous payoff showing transformation — serene golden sunrise or moonlight, peaceful silhouette standing tall, floating lotus petals and soaring birds, closing with a warm 1-line Hinglish takeaway. |

### Palette & Composition Rotation (Avoid Repetitive Content)

Vary palette, lighting mood, and deity composition per shloka:

- **Courage / Duty:** Kurukshetra sunrise, saffron-gold & bronze, Krishna–Arjuna chariot (*rath*).
- **Mind / Peace:** Vrindavan moonlight, deep indigo-silver & peacock teal, Krishna with *bansuri* beside Yamuna.
- **Devotion / Cosmic Awe:** Crimson-gold & royal violet Vishwaroop cosmic glow, radiant mandala rays & starfield.
- **Balance / Stillness:** Emerald-ochre twilight, sacred temple arch, glowing lotus & warm golden aura.

*(Note: On CPU-only SwiftShader containers, bake each scene's static palette-knife stroke plate once into offscreen WebGL2 colour+height FBOs, then composite moving camera, raking light, knife-faceted transitions, and live dynamic strokes every frame to maintain full impasto physics at practical render speed.)*

---

## 4. Script & Voice — Sweet, Soothing Female Storyteller

- **Source integrity:** Pull **ONLY the original Sanskrit shloka** from `The_Bhagavad_Gita.pdf` / `shlokas.json`. Write **ALL Hindi/Hinglish storytelling freshly** in original words — warm, heartfelt narrative:
  1. Relatable opening moment (*"Jab Arjun ka man dar se bhar gaya, tab Shri Krishna muskuraye aur bole..."*)
  2. Natural reflective pause
  3. Gentle shloka recitation & simple heartfelt meaning
  4. Relatable real-life takeaway for today
- **Voice lock:**
  - **NEVER** use `hi-IN-MadhurNeural` (male).
  - **ALWAYS** use the soft female voice **`hi-IN-SwaraNeural`** with:
    - `rate="+5%"` *(natural, warm, engaging pace — not sluggish)*
    - `pitch="-2Hz"`
- **Audio processing & mastering** (implemented in `audio_pipeline.py`):
  - Process narration before mixing to eliminate harshness/crackling:
    ```
    highpass=f=80,lowpass=f=6800,equalizer=f=220:t=q:w=1.2:g=1.5,equalizer=f=3500:t=q:w=1.5:g=-2.0
    ```
    plus a very subtle warm room tail (`aecho` / gentle early-reflection ambience).
  - Keep soft tanpura / flute pad and gentle chimes **`-20 dB` below the narration** so the voice always stays silky, warm, and crisp.
  - Apply `alimiter=limit=0.89` (true peak `<= -1.5 dBTP`).
  - Normalize the final mix with two-pass `loudnorm` to **`-16 LUFS`** (NOT `-13.9 LUFS`).

---

## 5. QA, Upload & Commit

1. **Automated checks on the final MP4:**
   - `ffprobe`: duration `50–60s`, `1080×1920`, H.264 `yuv420p`, `24 fps`, AAC stereo audio present.
   - `ffmpeg blackdetect`: zero unintended blank frames.
   - `ffmpeg ebur128`: integrated loudness `≈ -16.0 LUFS`, true peak `<= -1.5 dBTP`.
2. **Visual QA contact sheet:**
   - Generate and visually inspect an **8-frame contact sheet** spanning all 5 scenes.
   - Verify: Lord Krishna / divine presence rendered respectfully, crisp Devanagari matras, zero `BG x.y` / `Chapter x` codes on screen, safe margins respected (`140px` top, `320px` bottom, `90px` sides).
   - Fix issues and re-render if needed before uploading.
3. **Upload & state update (3× Daily IST Posting Slots):**
   - Daily posting slots in `Asia/Kolkata` (`+05:30`):
     - **Morning:** `07:00` IST (`07:00 AM`)
     - **Afternoon:** `13:00` IST (`1:00 PM`)
     - **Evening:** `19:00` IST (`7:00 PM`)
     - Then rolls to `07:00` IST the next day.
   - Use `recommended_publish_at` from `autopilot_preflight.py` (or the shloka's pre-assigned `scheduled_slot_ist` if still in the future; otherwise the next upcoming `07:00`, `13:00`, or `19:00` IST slot).
   - Upload via `python3 upload_youtube.py <video.mp4> "<title>" "<desc>" "<publish_at>"`.
   - Update `shlokas.json` **only after upload succeeds**: mark `"done": true`, update `"last_style_index": 0`, and set `"last_scheduled_at": "<publish_at>"`.
   - Commit and push **ONLY `shlokas.json`** to `origin/main` (never commit `.mp4` or temp files).
   - If any step fails before upload completes, do **NOT** mark `"done": true`.
