# GeetaTalks Rules (v6)

Permanent production rules for every GeetaTalks YouTube Short in
`mayo1437/meri-ai-generated-video-maker`. GeetaTalks exists to genuinely
educate people about the Bhagavad Gita: **quality and reverence matter
more than upload volume.** A skipped slot is always better than a bad film.

This is a *directed* workflow, not an autopilot content mill. Every film
is treated, style-framed, QA'd twice with a fix round, and **approved by
a human before any upload**.

## 0. Agreed production standard (v5, Suhani 2026-12-23)

Locked after the v1 sample was rejected (echoing audio, static/boring
animation, fixed Krishna) and the 15s audio proof was approved
("Perfectttttt"):

- **Source of truth for style/technique:** the ORIGINAL upstream
  `lemomo-ai/lemo-opuscar` (gallery: https://lemomo-ai.github.io/lemo-opuscar/),
  studied fresh — not this fork's leftovers. Read the chosen style's
  upstream `STYLE.md`/`DEMO.md` + core toolkit and follow its actual
  engine/technique. Never copy a demo's story/shots.
- **GeetaTalks style: Shadow Puppetry** (with gilded/gold accents).
  Jointed leather puppets behind a lit cloth (Tholu Bommalata resonance):
  Krishna/Arjun walk, gesture, raise the bansuri — articulated acting in
  every shot, constant engaging motion, interactive-feeling moments
  (direct-address hook, transformations, gentle comment-prompt ending).
- **Reverence is a QA criterion.** Krishna is divine: graceful
  proportions, serene refined profile, slow majestic movement (no puppet
  wobble/jerkiness for him), elegant mor-pankh, bansuri held gracefully,
  golden halo/light, deep blue tone. Arjun a noble warrior. Characters
  must NEVER look funny, cartoonish or sloppy; inspect frames visually
  for dignity at thumbnail size and fix until they read divine/noble.
- **Voice:** premium built-in Hindi old-man voice (gentle gravelly /
  deep calm), replicating ElevenLabs quality ourselves. **NOT ElevenLabs**
  (too expensive, ~10k credits/month; no connection needed). Clean,
  dry, close, soothing with weight — **zero echo/reverb/aura** (v1's
  generated stereo reverb IR was the echo bug; never again).
- **Narration:** continuous flow, **no long pauses** — internal gaps
  tightened to ~0.2s, no dramatic near-silences; silencedetect gate:
  no silence > 0.4s at -35 dB in the final mix.
- **BGM:** composed to the scene arc (rain/wind tension -> Krishna light
  -> calm resolve), tanpura/bansuri/soft bells, continuous with no gaps,
  sidechain-ducked ~8-10 dB under the voice, never masking it.
- **Format:** 1080x1920, smooth **30 fps** (good fps, not forced 60),
  -14 LUFS, TP <= -1.5 dBTP.
- **QA gates:** motion-per-second frame-diff (no static seconds),
  silence-gap check, loudness/true-peak, ASR transcript match, visual
  inspection incl. reverence/dignity. Prove with style frames / short
  proof before full render when direction changes.
- **Message-first casting (Suhani 2026-12-23):** "it's Geeta, not
  Krishna's — we are spreading good messages." Future films are
  message-first with varied characters/scenes/metaphors from daily life
  and the shloka's context (Arjun, Sanjay, nature, ordinary people).
  Krishna appears where the shloka/dialogue calls for him — dignified
  when he does — not in every frame or every film.
- **Automation:** Google Sheets hook-approval (section 6); Suhani
  approves hooks, scheduled runner renders/posts to YouTube + Instagram
  with caption/hashtags, she checks analytics manually. **Human approval
  before any upload or merge, always.**

---

## 1. Setup & preflight

```bash
./setup.sh                                   # venv + pinned deps + npm ci
python3 autopilot_preflight.py --dry-run --json
python3 autopilot_preflight.py --claim --json   # reserve shloka + slot
```

- `setup.sh` installs Python deps into `.venv-geetatalks` from pinned
  `requirements-geetatalks.txt`, runs `npm ci` for the toolkit already in
  this repo (never a second clone), attempts Playwright Chromium, and
  checks for **Noto Serif Devanagari**. No sudo unless you explicitly
  pass `--install-system-deps`.
- Preflight git is safe: dirty-tree check, `git fetch`, fast-forward-only
  merge. `--no-pull` skips git; `--dry-run` does no git/network/writes.
- Dependencies checked: ffmpeg, ffprobe, node ≥ 20, edge-tts, google-auth,
  google-api-python-client, Noto Serif Devanagari. OAuth refresh is
  verified without ever printing secret values. Fail loudly; never render
  or mark anything done if preflight fails.

## 2. One scheduling policy, idempotent state

**The only policy:** publish at the next **07:00 / 13:00 / 19:00 IST**
slot that is **≥ 90 minutes ahead** and **≥ 4.5 hours after** every
already-scheduled publish. No "+90 minutes from now", no stale
pre-assigned slots, no other policy anywhere.

- Cooldown is active if the last scheduled publish is anywhere in the
  future or < 4.5h ago.
- State lives in `shlokas.json`, migrated in code with defaults:
  `status` (pending/claimed/uploaded/failed), `video_id`, `publish_at`,
  `attempts`, `script_hash`, `claimed_at`, `uploaded_at`, `last_error`.
- `claim_next` is idempotent (a retry resumes the same claim);
  `mark_uploaded` requires a real `video_id` and is idempotent;
  failures release the claim back to pending with `last_error` kept.
- **Cadence (locked, Suhani 2026-12-23): 3 videos/day at 07:00, 13:00
  and 19:00 IST, covering all 701 shlokas with NO repeats.** Dates are
  regenerated from the approval/start date at claim time — the stale
  pre-assigned `scheduled_slot_ist` values in `shlokas.json` (from
  2026-12-21) are never fired in the past and never inherited as
  `publish_at` for pending items. Dedupe is enforced in code:
  `claim_next` never picks done/uploaded/claimed items, items with a
  `video_id` already written back, or duplicate ids; claims are atomic
  (temp-file + rename) and idempotent, and `mark_uploaded` requires and
  records the real `video_id` (the Antigravity repeat cause was state
  not persisting between fresh-container runs). At most one film per
  slot, only when it passes every gate below; missing a slot to fix a
  film is correct behaviour.

## 3. Directed workflow (every film, in order)

1. **Treatment first.** Write `geetatalks/films/<film>/TREATMENT.md` with
   **three candidate structures** and the chosen one, before opening any
   demo code. Structures serve the shloka's meaning; never bend the
   verse to fit a template.
2. **Style frames.** Render style frames/model sheet with the real
   drawing code (Shadow Puppetry, per section 0) and check them against the treatment before
   full production.
3. **Fresh narration.** Pull only the Sanskrit shloka from the source
   text. Write all Hindi narration **freshly, in Devanagari**, short
   reverent sentences — never copied translations, never reused scripts
   (`script_hash` in state guards against repeats).
4. **Voice.** Premium built-in Hindi old-man voice (gentle gravelly /
   deep calm), dry and clean, no echo/reverb, continuous narration with
   gaps tightened to ~0.2s (section 0). NOT ElevenLabs. Madhur/Swara
   edge-tts voices are superseded for GeetaTalks narration.
5. **Semantic timings.** Beats and captions anchor to actual per-line
   durations + pauses (`timings.json`), never proportional percentages.
6. **ASR check.** Transcribe the narration (faster-whisper) and diff
   against the script; fix mispronunciations before animating to it.
7. **Film.** 1080×1920, **30 fps**, H.264 `yuv420p`, Shadow Puppetry
   (upstream lemo-opuscar technique), continuous articulated motion in
   every shot, dignified divine presence (section 0 reverence QA, no
   funny/cartoonish/sloppy characters), Devanagari shloka inside safe margins
   (140px top, 320px bottom, 90px sides) in Noto Serif Devanagari.
   Natural duration only: typically 28–55s, **strictly ≤ 59.5s**, ~1.5s
   gentle tail. Never stretch speech or pad dead air to hit 60s.
8. **Master audio once.** Situational BGM composed to the scene arc,
   continuous, sidechain-ducked under the dry voice; two-pass loudnorm
   **last** to **−14 LUFS, TP ≤ −1.5 dBTP**, asserted. No reverb/echo/
   aura, no aecho, no 8.5 kHz lowpass, no limiter after loudnorm.
   Silencedetect: no silence > 0.4s at -35 dB.
9. **QA round 1.** `python3 geetatalks_qa.py film.mp4 --contact-sheet
   sheet.jpg` (ffprobe/blackdetect/ebur128) **and** visually inspect the
   contact sheet: reverence, Devanagari matras, margins, no verse codes.
10. **Fix round.** Fix every defect found; re-render.
11. **QA round 2.** Re-run automated QA + fresh contact sheet on the
    fixed film. Both rounds must pass.
12. **Human approval gate.** Show the finished film to Suhani. **No
    upload before explicit human approval** — no exceptions, no
    "autopilot" bypass.
13. **Upload (approved films only).**
    `python3 upload_youtube.py film.mp4 "<title #Shorts>" "<desc>"
    "<publish_at+05:30>" --adhyay N` (use `--dry-run` first). Resumable,
    `video/mp4`, Hindi language metadata, synthetic-media disclosure,
    post-upload verify. Only then `mark_uploaded` with the real
    `video_id`.
14. **Retain source.** Keep the film's source, TREATMENT.md, poster and
    .srt under `geetatalks/films/<film>/` (git-tracked via .gitignore
    negations) so every published film is reproducible. Renders, temp
    files and secrets are never committed.

## 4. Branding

- **No robotic verse codes on screen** (`BG 2.47`, bare `2.47`). On
  screen: the Devanagari shloka, optionally `श्रीमद्भगवद्गीता` /
  `Geeta Adhyay N`, and clean Hindi captions.
- **SEO metadata (Lenal, 2026-12-23): adhyay + shloka MUST be in the
  title, description and tags** so searchers find the exact verse.
  Title formula: `<Hindi emotion hook> | Geeta Adhyay N Shloka M
  #Shorts` (≤ 95 chars). Description first lines (auto-built by the
  uploader): `Bhagavad Gita Adhyay N Shloka M | Geeta Adhyay N Shlok M
  Arth Hindi Mein | Chapter N Verse M Meaning` + Devanagari
  `श्रीमद्भगवद्गीता अध्याय N श्लोक M अर्थ | <chapter name> | श्रीकृष्ण
  उपदेश | गीता सार`, then the Sanskrit shloka text, then 2-3 lines of
  Hindi meaning with topic keywords people search (karma, mann ki
  shanti, dukh, safalta, bhakti...), then hashtags. Tags cover spelling
  variants people actually type: Geeta/Gita, Shloka/Shlok, Adhyay/
  Chapter, Verse, `Gita N.M`, arth/meaning Hindi. Always pass
  `--adhyay N --shloka M` to the uploader; it builds/corrects the SEO
  header, hashtags and tags.
- Hook in the first ~2.5 seconds: a relatable human question or truth.
  No silent intro, no slow fade-in.

## 5. Hard limits (never violate)

| Thing | Rule |
| --- | --- |
| Duration | ≤ 59.5s total incl. tail |
| Format | 1080×1920, 30 fps, H.264 yuv420p, AAC stereo |
| Loudness | −14 LUFS ± 0.5, TP ≤ −1.5 dBTP (asserted) |
| Voice | premium built-in Hindi old-man voice, dry/no echo, continuous no long pauses, fresh Devanagari script; NOT ElevenLabs |
| Scheduling | next 07/13/19 IST slot, ≥90 min ahead, ≥4.5h spacing |
| Upload | human approval first; verify after; then mark state |
| Cadence | quality over volume; skip a slot rather than ship defects |

## 6. Sheets-driven automation

Target operating model (Suhani, 2026-12-23): hooks are approved in a
Google Sheet, a scheduled runner picks up approved hooks, renders
automatically, posts to connected YouTube + Instagram with
caption/hashtags, and Suhani only checks analytics manually.
**Status: Google Sheets CONNECTED 2026-12-23; "4-Channel Hooks —
Approval Sheet" created (20 starter hooks + numbered VS list).
Instagram not yet connected. YouTube upload uses per-channel OAuth
secrets via `upload_youtube.py`. Nothing posts until the film is
approved by Suhani and each connector is verified.**

### Hook-approval sheet schema (one row per video)

| Column | Meaning |
| --- | --- |
| `id` | Stable row ID (never reused) |
| `channel` | Target channel key (e.g. `geetatalks`, future channels) |
| `hook` | The hook line / concept Suhani approves |
| `topic_ref` | Source ref (shloka ID, story seed, comparison pair…) |
| `script_status` | `draft` / `approved` / `rejected` — only Suhani flips to `approved` |
| `status` | Runner state: `queued` / `rendering` / `qa_failed` / `ready` / `posted` / `failed` |
| `scheduled_time_ist` | Intended publish slot (07/13/19 IST policy per channel) |
| `title` | Final title (validated: ≤95 chars, `#Shorts`, no verse codes) |
| `caption` | YouTube description + Instagram caption (incl. `Geeta Adhyay N` where relevant) |
| `hashtags` | Hashtag set for both platforms |
| `video_id` | YouTube video ID after verified upload (empty until then) |
| `ig_post_id` | Instagram post/reel ID after verified post |
| `attempts` | Render/upload attempt count (idempotency + retry cap) |
| `script_hash` | Hash of approved script; runner refuses if script changed after approval |
| `qa_report` | Link/path to QA output (ffprobe/blackdetect/ebur128/contact sheet) |
| `views_yt` / `views_ig` | Analytics snapshots (manual or API-filled later) |
| `likes` / `comments` / `shares` / `subs_gained` | Analytics columns for manual review |
| `notes` | Free text (Suhani's feedback, rejection reasons) |

### Scheduled runner design

1. **Poll** the sheet on a schedule (e.g. hourly): rows with
   `script_status=approved` and `status=queued` (or empty) are claimed
   atomically (`status=rendering`, `attempts+=1`) — a row is never
   rendered/posted twice; retries resume the same row.
2. **Render** with the directed workflow above (treatment → style
   frames → voice → score → render → QA ×2 + fix round). QA failure
   sets `status=qa_failed` with the report; nothing posts.
3. **Post** only QA-passed, approval-hash-matching films:
   YouTube via `upload_youtube.py` (per-channel OAuth secrets, never in
   the sheet/repo), Instagram via its connector once connected.
   Write back `video_id` / `ig_post_id` only after post-upload
   verification; then `status=posted`.
4. **Human gate stays**: Suhani approves every hook in the sheet
   before rendering, and the first film per channel needs explicit
   film approval. Automation removes labour, not judgement.
5. **Analytics** columns are filled manually (or by a later API job);
   Suhani reviews and steers hooks — the sheet is the control panel.

---

## 7. EVERY VIDEO UNIQUE (v6, Lenal 2026-12-23 — hard rule)

Lenal rejected 2.14 and 2.48: "same animation and everything is same,
same Krishna as well sloppy looking nothing has changed." Verified: both
films called the identical `storm/krishna1/krishna2/path/sunrise` scenes.
Her standing order: **every video has to be unique rather than this same.**
Template reuse is a defect equal to bad audio. A skipped slot beats a
repeat-looking film.

### Banned (never reuse, in any film)
- Arjun-in-boat / storm-waves opening.
- The identical Krishna pose with the giant sun-disc halo swallowing the
  frame; thin stick-limb Krishna; sloppy puppet wobble.
- Footprint hill path scene; Arjun-on-rock ending; lamp-arch scene as a
  filler beat.
- The same scene sequence, compositions, camera moves or colour palette
  as either of the previous 2 films. Swapping captions/text over old
  scenes is NOT a new film.
- Calling a previous film's `render_scene` shots. Shared utilities are
  only: cloth/lamp tonemap, caption placard, shloka plaque, stage frame,
  audio mastering helpers. Scenes and puppets are drawn fresh per film.

### Unique per shloka (required)
- **Own metaphor + world:** invent a visual metaphor from the shloka's
  meaning (farmer sowing, lamp-lighter, river, artisan, mother, traveller…)
  with its own setting, props and palette. Message-first casting:
  ordinary people/nature carry the teaching; Krishna only when the
  dialogue truly needs him, Arjun only when the verse addresses him.
- **Own compositions + camera:** at least 5-6 distinct shots in 25-30s,
  varied shot sizes (close-up / wide / tracking / tilt / pull-back),
  no shot framing copied from the previous 2 films.
- **Palette rotation:** dominant colours differ visibly from the previous
  film (dawn gold/green field vs indigo night vs vermilion festival…).
- **Hook first 2s:** relatable human question/truth on screen + voice
  immediately; opening frame must not resemble the previous film's.
- **Treatment must name** the metaphor, world, casting, palette and how
  each shot differs from the previous 2 films, before rendering.

### Krishna design spec (when he appears)
Fuller graceful proportions, broad torso, thick tapered limbs (never
stick limbs), serene refined profile, elegant garments/sash, mor-pankh,
slow majestic movement, subtle halo glow — never a giant sun disc behind
him, never funny/cartoonish/sloppy. Inspect at thumbnail size.

### Visual-novelty QA gate (fail = no upload)
1. Extract 10 frames spread across the film + a contact sheet.
2. Compare side-by-side with the previous 2 films' contact sheets:
   scenes, poses, compositions, palette, opening and ending frames.
3. If substantially repeated, QA FAILS: do not upload, report PROBLEM
   in chat + email with what repeated, fix by re-directing the film.
4. Record the metaphor/world/palette in the film's TREATMENT.md so the
   next bot can avoid repeating it (uniqueness registry).

### Competitor-analysis rules
Evidence brief: `~/workspace/geetatalks/deliverables/geetatalks-uniqueness-analysis.md`
(other Gita/Krishna/Hindi spiritual + animated story Shorts channels).
Apply its hook, scene-change, caption, colour, title and uniqueness
rules to every film; update the brief when re-researched.

### Competitor-analysis rules (applied 2026-12-23, brief §4)
- YouTube "inauthentic content" policy targets interchangeable/templated
  videos; shared branding/voice/format beats are fine, the bulk must differ.
  Shadow puppetry differentiates vs glossy AI-Krishna slideshows — keep it.
- **Uniqueness registry + reject gate:** log world, metaphor, protagonist,
  palette, opening composition, hook type, BGM per video (in TREATMENT.md);
  reject if fewer than 5 of 7 differ vs any of the previous 3 videos.
  Palette-only change = automatic fail.
- **Cooldowns:** world 14 videos, metaphor 30, protagonist 6, palette 4,
  composition 5, hook type 3. One day's 3 videos = 3 palettes, 3 worlds,
  ≥2 hook types. Krishna on-screen/speaking ≤1 in 3 videos.
- **Hook:** mid-action frame 1, pain/contradiction/question in first 2s,
  no logo/greeting/chapter announcement, re-hook at 6-8s, payoff by ~24s.
  Stock hook lines banned; fresh wording every film.
- **Scenes:** 7-10 distinct compositions in 25-30s, visual change every
  2-4s; beat sheet hook -> problem -> metaphor -> shloka -> application.
- **Colour:** ≥12 registered palettes rotated, 2-3 colours/frame, strong
  silhouette-vs-luminous-ground contrast, frame 1 readable at ~120px.
- **Title:** Hindi emotional hook first, then adhyay+shloka SEO, rotate
  patterns; never lead with the verse number alone.
- **Repeat freely:** voice, caption system, shadow-puppet grammar, small
  badge, posting times. **Must change:** world, metaphor, protagonist,
  palette, composition, hook, scene sequence, BGM.
- **Never publish to fill a slot:** build a gate-passed buffer; drop
  cadence before shipping a duplicate.

### Transcript on TOP + character quality (Lenal 2026-12-23, hard rules)
- **Transcript/captions go on TOP of the frame, never the bottom.**
  Narration transcript in an elegant plate in the top band (clear of the
  very top edge/UI), large and readable; the Sanskrit shloka line, when
  shown, also sits in that top plate. Nothing caption-like at the bottom.
  (Supersedes any bottom-caption / middle-band caption guidance elsewhere.)
- **Characters smooth and perfect, never floppy:** clean smooth shapes,
  correct graceful proportions, curved tapered limbs with real joints,
  proper hands with fingers (never ball hands), rounded refined faces
  (never pointy noses or rectangular beard flaps), neat clothing with
  clean folds, and the SAME character design consistent across every
  scene of a film. Take more time for quality over speed; inspect each
  still at full size and redo anything floppy, distorted or inconsistent
  before rendering/posting. When Lenal asks, show the 10 images for her
  approval before making or posting the film.
