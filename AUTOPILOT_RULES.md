# GeetaTalks Autopilot Rules (v3)

Permanent production rules for every automated GeetaTalks YouTube Short on `mayo1437/meri-ai-generated-video-maker`.

---

## 1. Setup & Preflight (Every Fresh Container)

1. Pull the latest `main` branch from `mayo1437/meri-ai-generated-video-maker`.
2. **Cooldown check (`shlokas.json` → `last_scheduled_at`):**
   - If the last scheduled timestamp is **less than 4.5 hours ago**, OR still **within 3 hours in the future**, print exactly:
     ```
     Skipping — cooldown active.
     ```
     and exit immediately without rendering or uploading.
3. **Run `autopilot_preflight.py`:**
   - Verifies `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, and `YT_REFRESH_TOKEN` refresh against `https://oauth2.googleapis.com/token` (never prints secret values).
   - Verifies required dependencies: `ffmpeg`, `ffprobe`, `edge-tts`, `google-auth`, and `google-api-python-client`. Run `./setup.sh` if anything is missing.
   - **Fail loudly** on network/DNS/auth errors — never render or mark `"done": true` if preflight fails.

```bash
python3 autopilot_preflight.py
```

---

## 2. Natural Duration (NEVER Hardcode 60s!)

- **NEVER** stretch narration, slow down speech, or pad dead air to hit 60 seconds.
- Let the voiceover drive the video length naturally: tight, gripping, zero filler.
- Target **natural storytelling length** (typically **28–55 seconds**), **strictly under 59.5 seconds** (NEVER exceed 60s).
- Map all 5 visual story beats proportionally to the **actual audio duration**, plus only a **~1.5s gentle ending tail**:
  - Beat 1: `0%–18%`
  - Beat 2: `18%–38%`
  - Beat 3: `38%–62%`
  - Beat 4: `62%–82%`
  - Beat 5: `82%–100%`
  - Ending tail: `~1.5s` (total duration strictly `<= 59.5s`)

Use the built-in helper to compute exact beat timings and frame counts at **35 fps**:

```bash
python3 audio_pipeline.py beats <audio_duration_s> --tail 1.5
```

---

## 3. Voice — Deep, Soothing, Weighty Wise Old Man

- **Voice lock (v3):**
  - **REMOVE / FORBID** `hi-IN-SwaraNeural` (female).
  - **ALWAYS** use **`hi-IN-MadhurNeural`** tuned as a **calm, deep, authoritative wise elder** — clear, weighty, soothing, and natural (NOT slow or dragging):
    - `voice = "hi-IN-MadhurNeural"`
    - `pitch = "-8Hz"` *(deeper, mature wise-man resonance)*
    - `rate = "+2%"` *(crisp, natural speaking rhythm — NEVER `-10%`)*
- **Broadcast-clean mastering chain** (implemented in `audio_pipeline.py`):
  - Warm chest weight + crisp clarity + ZERO crackling/harshness:
    ```
    highpass=f=70,lowpass=f=8500,equalizer=f=150:t=q:w=1.0:g=2.5,equalizer=f=2800:t=q:w=1.2:g=1.5,equalizer=f=4500:t=q:w=1.8:g=-2.5,acompressor=threshold=-18dB:ratio=2.5:attack=15:release=180
    ```
    plus a very subtle warm room tail (`aecho`).
  - Keep deep tanpura / soft flute pad gently at **`-22 dB` below narration** so every word cuts through cleanly with weight.
  - Master with `alimiter=limit=0.84:level=false` (true peak `<= -1.5 dBTP`).
  - Normalize the final mix with two-pass `loudnorm` to **`-15.5 LUFS`**.

---

## 4. Scroll-Stopping Script & Clean Branding

- **First 2.5 seconds = immediate hook:** bold relatable human question or truth — zero silent intro, zero slow fade-in.
- **Source integrity:** Pull **ONLY the Sanskrit shloka** from `The_Bhagavad_Gita.pdf` / `shlokas.json`. Write **ALL Hinglish narration freshly** in short, punchy, soulful sentences that feel like a wise guru speaking straight to the viewer's heart.
- **No robotic verse codes on screen or in titles — use `Geeta Adhyay <N>` in captions & keywords:**
  - **DO NOT** display `BG 2.47`, `BG 2.20`, `Chapter 2`, or `Verse 20` on screen or in YouTube titles (keep internal IDs strictly inside `shlokas.json`).
  - On screen, show only the poetic **Devanagari Sanskrit shloka** (optional subtle `श्रीमद्भगवद्गीता` / `Geeta Adhyay <N>` caption) and clean Hinglish captions.
  - Keep YouTube titles purely emotional and curiosity-driven (max 95 chars, ending with `#Shorts`), e.g.:
    `Jab Sab Khatam Lage | Shri Krishna Ki Seekh #Shorts`
  - **Always include `Geeta Adhyay <N>`** (e.g., `Geeta Adhyay 2`, `Geeta Adhyay 18`) in:
    - **Caption / Description** (e.g., `Geeta Adhyay 2` + `#GeetaAdhyay #GeetaAdhyay2 #BhagavadGita #ShriKrishna #GeetaTalks #Shorts #Spirituality #HindiMotivation`).
    - **YouTube Keywords / Tags:** `upload_youtube.py` automatically includes `GeetaAdhyay`, `Geeta`, `Geeta Adhyay <N>`, `GeetaAdhyay<N>`, and `BhagavadGitaAdhyay<N>` (detected from the description or passed via `--adhyay <N>`).

---

## 5. Visuals — Dynamic 5-Beat Impasto Story (1080×1920, 35 fps, `["impasto"]`)

- **Format:** Vertical **1080×1920 (9:16)**, **35 fps** *(for smoother camera drifts, particles, and text motion on mobile screens)*, H.264 `yuv420p`, style permanently locked to `["impasto"]` in `shlokas.json`.
- **No static backdrops:** Continuous camera drift/push, drifting embers/lotus petals, shifting lighting, and palette-knife brushstroke transitions across 5 proportional story beats:

| Beat | Share of Audio | Stage | Visual Direction |
| --- | --- | --- | --- |
| **Beat 1** | `0%–18%` | **Hook / Struggle** | Dramatic shadowed human moment in dusk or storm. |
| **Beat 2** | `18%–38%` | **Setting / Tension** | Kurukshetra mist, Yamuna moonlight, temple lamps, or cosmic void. |
| **Beat 3** | `38%–62%` | **Divine Presence** | Majestic **Lord Krishna** (and Arjuna when fitting) — golden halo, *mor-pankh* crown, *pitambar* robes, *bansuri* flute, glowing golden *rath* — via painterly chiaroscuro, rim-light, 3/4 or back silhouettes (**NO crude cartoon faces**). |
| **Beat 4** | `62%–82%` | **Shloka & Awakening** | Luminous golden sweep / Sudarshan mandala / lotus light parting the dark; crisp Devanagari Sanskrit verse inside safe margins (`140px` top, `320px` bottom, `90px` sides) using `Noto Serif Devanagari`. |
| **Beat 5** | `82%–100%` | **Payoff & Stillness** | Serene sunrise/moonlight, confident silhouette standing tall, soaring birds, crisp 1-line Hinglish takeaway + `~1.5s` gentle ending tail. |

- **Palette & composition rotation:** Vary palette, lighting mood, and deity composition per shloka (Courage/Duty: Kurukshetra sunrise saffron-gold & bronze; Mind/Peace: Yamuna indigo-silver & peacock teal; Devotion/Cosmic Awe: crimson-gold & royal violet Vishwaroop glow; Balance/Stillness: emerald-ochre twilight & temple arch).

*(Tip: On CPU-only SwiftShader containers, bake each scene's static palette-knife stroke plate once into offscreen WebGL2 colour+height FBOs, then composite moving camera, raking light, knife-faceted transitions, and live dynamic strokes at 35 fps.)*

---

## 6. QA, Upload & Commit

1. **Automated QA checks on the final MP4:**
   - `ffprobe`: duration `<= 59.5s` (typical `28–55s` + `~1.5s` tail), `1080×1920`, **35 fps**, H.264 `yuv420p`, AAC stereo audio present.
   - `ffmpeg blackdetect`: zero unintended blank frames.
   - `ffmpeg ebur128`: integrated loudness near **`-15.5 LUFS`**, true peak **`<= -1.5 dBTP`**.
2. **Visual QA contact sheet:**
   - Generate and visually inspect an **8-frame contact sheet** spanning all 5 beats.
   - Confirm: divine presence rendered respectfully, crisp Devanagari matras, zero verse codes (`BG x.y`, `Chapter x`, `Verse x`), safe margins (`140px` top, `320px` bottom, `90px` sides).
   - Fix and re-render before uploading if any defect is found.
3. **Upload & state update:**
   - Upload via `python3 upload_youtube.py <video.mp4> "<title>" "<desc>" "<publish_at>"` scheduled for **`+90 min` IST (`+05:30`)** (`YYYY-MM-DDTHH:MM:00+05:30`). *(Note: `shlokas.json` also tracks suggested `07:00`/`13:00`/`19:00` IST slots for reference.)*
   - Only after upload succeeds: mark `"done": true` and update `"last_scheduled_at"` in `shlokas.json`.
   - Commit and push **ONLY `shlokas.json`** to `origin/main` (never commit `.mp4` or temp files).
   - Never mark `"done": true` if any step fails before upload completes.
