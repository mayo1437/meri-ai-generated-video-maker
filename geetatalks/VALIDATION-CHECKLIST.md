# Validation + Preview-Mail Checklist — ALL Channels
**Lenal workflow, 2026-12-23 23:48 IST.** Supersedes "no approval mechanism" only in this way: Muse still decides/generates/validates/uploads (no hook approval, no waiting for a yes), BUT every finished video is mailed to Lenal as a preview **before** publish, and a **"Stop dont post"** reply (with corrections) holds it. **Silence = publish.** Purpose of 2 validations: picture-perfect, ready to post — nothing reaches YouTube with a defect Lenal has to catch.

Pipeline for every video, in order:
`Research/script → Generate (short clips ~10s joined / Blender-scripting background) → VALIDATION 1 → fix+re-validate until pass → VALIDATION 2 (independent re-check) → fix+re-validate until pass → Preview mail to Lenal (≥3h before slot where schedule allows) → Reply check T-30min → No Stop = upload scheduled for slot → Verify live → Report chat+email`

Never skip a step. Never upload unvalidated. Never silent-fail: any block = fix within scope first, then report chat + email to lenalraj9@gmail.com (Gmail "Muse" label best-effort).

---

## VALIDATION 1 — Technical / film quality (builder runs, evidence required)
Pass = every box checked with measured evidence (numbers/frame grabs), not vibes.

- [ ] **Audio clean:** no distortion/clipping/crackle/echo; 0 clipped samples; native clip audio removed if it fights the mix (Natwarlal v2 lesson: loud native audio = distortion).
- [ ] **Voice present full duration:** narration stem actually in final mix; per-5s segment check (RMS + voice presence), no dropout, no silence >0.7s; voice stem duration ≈ film duration.
- [ ] **AV sync beat-matched:** every narration line describes exactly what is on screen at that moment; line-start vs visual-beat table + frame grab at each line midpoint inspected (Natwarlal v4→v5 lesson: assumed beats drift; write lines for exact visible beats).
- [ ] **Loudness:** integrated ≈ −14 LUFS (±1), true peak ≤ −1.5 dBTP, BGM ducked ~20dB under voice, no limiter pumping.
- [ ] **Frames:** contact sheet at 0/25/50/75/100% + scoreboard/prop inserts inspected; characters smooth, perfectly proportioned, never floppy/sloppy; Krishna (Geeta) dignified, never funny; no black frames, no frozen/stretched clips, fully animated 24fps (Geeta shadow format 30fps).
- [ ] **Uniqueness:** contact sheet compared vs previous 2 films of the channel; repeated scenes/poses/compositions/templates = FAIL (banned Geeta templates: Arjun-in-boat, identical Krishna+giant sun halo, footprint hill, Arjun-on-rock ending).
- [ ] **Text rules:** StoriesForNight + UntoldStories = NO captions/title cards/on-screen text (diegetic props only, e.g. SOLD ×3 board). Geeta shadow format = captions on TOP; Geeta animated = no text.
- [ ] **Format:** 1080×1920 vertical, correct duration for channel (Geeta ~25–30s; StoriesForNight ~35–46s/part; UntoldStories ~40–50s), short-clip generation joined cleanly, no generation artefacts at joins.

**Fail any box → fix → re-run Validation 1 in full. Do not proceed on a partial pass.**

## VALIDATION 2 — Independent re-check / publish readiness (fresh eyes, after V1 pass)
Re-check from the finished file itself (not the project stems), as if seeing it first time:

- [ ] **Opening / framing:** hook in first 2 seconds, readable muted. UntoldStories: history framing opening **"Kya aapko pata hai...?"** so viewer knows it's history. StoriesForNight: monster/rule hook frame 1. Geeta: emotion hook + message-first.
- [ ] **Story logic:** role-conflict clear (UntoldStories), cliffhanger Part 1 / second monster + escape Part 2, no rescuer (StoriesForNight), punchline lands, funny word last, closed ending.
- [ ] **Fact check (UntoldStories):** historical claims verified, sensitive topics respectful, no communal angle, no invented "facts".
- [ ] **Title:** Hindi hook, no spoiler, channel SEO (Geeta: `hook | Geeta Adhyay N Shloka M #Shorts` mandatory).
- [ ] **Description + tags:** Hindi description, topic/search keywords, spelling variants (Geeta adhyay+shloka phrases), hashtags.
- [ ] **First comment drafted:** binary question ("X ya Y?") ready to post immediately after publish; reply-to-comments plan for first hours.
- [ ] **File playable:** final MP4 opens/plays start-to-finish, correct codec/resolution/fps/duration/size; compressed preview (~10MB, 720×1280) + download link prepared (large files may not open for Lenal in chat; note link expiry).
- [ ] **Disclosure + state:** synthetic-media/AI disclosure set on upload; local state/dedupe updated only after verified upload; no duplicate of an already-done shloka/story.
- [ ] **Preview mail ready:** subject, preview link, title, slot time, validation summary (V1+V2 numbers) — see below.

**Fail any box → fix → re-run Validation 2 (and Validation 1 if film changed).**

## VALIDATION 3 — Picture-perfect frame check (Lenal 2026-12-24, after V2 pass)
Independent frame-by-frame eye-pleasing check, 100% effort:
- [ ] Extract frames every 2s + every scene midpoint; visually inspect contact sheet frame by frame.
- [ ] Character proportions smooth, perfectly proportioned, never sloppy/floppy/distorted; faces/hands/props clean.
- [ ] Composition, color, lighting eye-pleasing every frame; no frozen/blank/broken frames; scoreboard/diegetic text readable.
- [ ] Uniqueness vs previous films visually confirmed.
**Fail any frame → fix/re-render that scene → re-run V1+V2+V3. Honest BLOCKED if cannot pass — never publish sloppy.**

---

## Preview mail + "Stop dont post" (how Stop works)
1. After V1+V2 pass, **mail preview to lenalraj9@gmail.com** from lenal@muse.ai (display name "Muse"), apply Gmail "Muse" label best-effort. Subject: `[Preview] <Channel> — <title> — publishes <date time IST>`. Body: preview/download link, slot time, one-line story, V1+V2 pass summary, and: *"Reply 'Stop dont post' + corrections if anything is wrong. No reply = publishes as scheduled."*
2. **Timing:** preview mail **≥3 hours before publish slot** (overnight production makes this normal for StoriesForNight/UntoldStories; Geeta bots mail preview immediately after validation, before upload scheduling — its 2h production window is the feasible limit without breaking cadence).
3. **Reply check at T-30min before slot:** check Gmail/Muse Mail replies from Lenal's verified addresses (lenalraj9@gmail.com; email replies count as instructions) + this side chat for "Stop", "dont post", or corrections for that video.
   - **Stop/corrections found → DO NOT upload/publish.** Hold film, apply corrections, re-run V1+V2, mail new preview, confirm receipt+action to Lenal chat+email, reschedule to next slot (or same slot next day) and say so.
   - **No reply → publish as scheduled.** Upload (requests-based uploader only, retry once then report — never httplib2, never loop), post binary first comment, verify live/scheduled via API.
4. After publish: report title/link/validation in side chat + email, Gmail "Muse" label. Watchdogs verify slot + report; never silent.

## Cadence (Lenal 2026-12-23 23:51 IST) — 7 uploads/day total
- **GeetaTalks 3/day** publish 07:00/13:00/19:00 IST.
- **UntoldStories 2 history/day** publish 13:30 + 19:30 IST; both produced overnight, one preview mail 09:00 with both links, reply checks 13:00 + 19:00 (T-30 each; a Stop naming one video holds only that video).
- **StoriesForNight 2 uploads/day** publish 20:00 Part 1 + 21:00 Part 2 IST. ⚠️ Interpretation flagged: Lenal said "2 ghost stories in a single day"; implemented as 2 uploads = ONE complete story (Part 1 cliffhanger + Part 2 escape, per locked format), NOT 2 complete stories (=4 uploads). If she meant 2 complete stories, cadence becomes 9/day and slots/production must be re-planned.
- Validation 1 + Validation 2 + preview-mail Stop workflow applies to every one of the 7, unchanged.

## Overnight production (work late night, ready for the day)
Research, scripts, fact-checks, image/clip generation, Blender/scripting renders (background only on Lenal's HP PC — no live GUI while she uses it; weak-PC settings, resumable PNG sequences, measure s/frame first, retry failed clip once then report) run overnight so films are validated + preview-mailed well before slots.

| Channel | Overnight production (IST) | Preview mail by | Reply check (T-30) | Publish |
|---|---|---|---|---|
| UntoldStories (2/day) | 00:30 daily (both videos) | 09:00 (one mail, both previews) | 13:00 + 19:00 | 13:30 + 19:30 |
| StoriesForNight (2 uploads/day = 1 story Part 1+Part 2) | 03:00 daily | 10:00 | 19:30 | 20:00 Part 1 + 21:00 Part 2 |
| GeetaTalks (3/day) | existing bots 05:00/11:00/17:00 | immediately after V1+V2, before upload | before upload scheduling in bot run | 07:00/13:00/19:00 |

Known constraint: scheduled (cron) AI video generation returned 403 on 2026-12-23 (needs Muse subscription or linked Facebook/Instagram). Overnight bots therefore use Blender/scripting/code pipelines, image+voice+ffmpeg assembly, and any generation route that works from scheduled runs; if a generation step is blocked, bot completes research/script/assets/Blender prep, reports the exact blocker chat+email, and never silently skips the slot — chat-originated generation fills the gap next session.

## Channel rules that still apply
- Every story/video unique, nothing matching; quality/reverence over volume; ~1h render fine, do not rush.
- Stylized 3D fully animated, NOT Roblox, NOT photoreal (StoriesForNight/UntoldStories); Hindi multi-voice; dark humor; concept borrowing = idea only.
- Geeta: message-first, Krishna dignified only when dialogue calls, old-man Hindi voice, never ElevenLabs, SEO adhyay+shloka, no repeats (701), local state authoritative, GitHub finals-only backup on Lenal's "update GitHub".
- Secrets/tokens never printed/committed; separate workspace/repo per channel; VS format stays stopped.

## 3D-ONLY RULE — ALL channels (Lenal 2026-12-24: "create it on 3d only for all")
Supersedes any 2D/flat/Shadow-Puppetry/PIL fallback above for GeetaTalks, UntoldStories, and StoriesForNight.

- [ ] **True 3D only:** modeled 3D characters/scenes with depth, camera movement/parallax, lighting/shadows. NO PIL/2D drawn scenes, no flat/plate-only fallback publishing, no 2D cutout/puppet substitute.
- [ ] **Working cloud 3D route:** ModernGL headless xvfb llvmpipe renderer `~/workspace/darkhistory/code-pipeline/render3d.py` (venv `/tmp/venv3d`, moderngl) + Blender on Lenal's HP PC in background.
- [ ] **Validation 3 must verify true 3D modeled** (not flat plates/drawn shapes) frame by frame, in addition to the V3 checks above. Flat/2D look = V3 FAIL.
- [ ] **If true 3D unavailable or fails validation:** mark manifest/day-manifest status `HOLD_3D_ONLY` (or BLOCKED), report chat + email, NEVER publish 2D to fill the slot.
- [ ] **HOLD check before any upload:** if manifest/entry status is `HOLD_3D_ONLY` (or BLOCKED), do NOT upload — report HOLD chat + email and stop that slot (other slots unaffected unless under the same hold).
