# Mann Thaharta Hai v2 — Treatment (Shadow Puppetry)

Suhani rejected v1 (impasto plates): boring, no good animation, Krishna
fixed/static, slideshow feel. Redirect: take a suitable style from the
ORIGINAL upstream (lemomo-ai/lemo-opuscar), not her fork. Quality over
speed; good fps (30 fps render; style native is 24 fps continuous).

## Upstream material studied
- Gallery: https://lemomo-ai.github.io/lemo-opuscar/ (99 styles, 15 stations)
- `styles/shadow-puppet/STYLE.md` (full, via GitHub) and `DEMO.md`
  (*Hou Yi Shoots the Suns*, 54 s) — grammar/technique only; none of its
  story, shots, props or timings reused.
- Candidate style pages: Gilded Illumination, Paper-cut Lightbox
  (paper-lantern), Chinese Ink Wash, Watercolor Brush.
- Note: `git clone --depth 1` of upstream stalled (86 MB partial, no
  checkout) in this environment, so docs were read as plain text from the
  gallery/GitHub; no upstream code was executed. The engine below is a
  faithful reimplementation of the STYLE.md technique in PIL/numpy
  (upstream demo is JS/WebGL2 + headless Chrome, unavailable here).

## Style choice: Shadow Puppetry (with gilded accents)
Why it solves the actual complaint:
- **Articulated jointed puppets are the medium.** 8–12 pieces per figure,
  thread rivets, 2-bone IK arms, rods at neck/hands, hand tremor, loose
  parts (plumes, tassels, legs) swinging on pendulums. Krishna *cannot*
  be a fixed plate: he walks in on his rod, gestures, raises the bansuri
  to his lips; the mor-pankh sways on its rivet. Arjun kneels, trembles,
  bows his head, steadies, and finally stands.
- **Indian resonance without copying:** leather shadow theatre is also
  Tholu Bommalata / Togalu Gombeyaata — epic narration (Ramayana/
  Mahabharata) behind a lit cloth is a living Indian form. A Gita
  teaching told as a shadow play is culturally native, reverent, and
  silhouette-based (no cartoon faces; open-cut profile faces per style).
- **The lamp is the story dial** (style native move "the light is the
  world"): storm = one guttering lamp, dim cloth; Krishna's entrance =
  lamps flare, colour floods back; sunrise = full warm light. This maps
  exactly onto mann chanchal → abhyaas/vairaagya → thaharna, and gives
  continuous screen-wide motion (lamp flicker) in every second.
- **Gilded accents** (borrowed from Gilded Illumination's gold logic,
  allowed by the brief): gold dye for dhoti trim, halo/sun disc, placard
  line, carved coin-hole ornaments — gold is what glows most through hide.

Alternatives considered:
- *Gilded Illumination* — gorgeous gold, but figures are painted, not
  jointed; character motion would again be camera/overlay tricks.
- *Paper-cut Lightbox* — layered silhouettes + backlight, strong mood,
  but pieces slide as whole layers; no limb articulation.
- *Chinese Ink Wash* — one brushstroke = gesture; beautiful for wind/
  water, weak for two named figures acting a dialogue.
- *Watercolor Brush* — pigment bloom motion, no figure rig; risks the
  same slideshow feel as v1.

## Rendering model (per upstream STYLE.md §2, reimplemented)
`image = tonemap(lampLight × hideTransmission × clothTexture)`
- Transmission canvas starts white; dyed-hide pieces multiply it down;
  carved holes stay white = brightest; overlaps darken.
- Lamp light: broad lobe + tight hotspot, warm (1,.77,.46), flicker
  (~7 Hz value noise ±6% + faster sine); exposure ∝ 1/√(lamps lit).
- Cloth: procedural weave + fibre speckle + blotches, darker frame edges.
- Post: warm vignette (toward brown), slight saturation/S-curve, bloom.
- Carving vocabulary: crescent rows, diamond lattice, coin holes, cloud
  scrolls, tapered slits (rain), strata; dark carved outline on regions.
- Dyes (3–5 + raw hide + ink): indigo (Krishna/water), vermilion+ochre
  (Arjun), malachite/jade (mor-pankh, hill), gold (dhoti, halo, trim),
  raw hide, ink outlines. Night = fewer lamps, never added blue.
- Motion: continuous puppet/camera motion at render fps (30); swapped
  effect pieces (flame tongues, wave strips) step at 12 fps per style;
  hand tremor everywhere; press-on/lift-off arrivals; nothing morphs —
  pieces rotate on rivets, slide on rods, or swap. (Rope knots therefore
  untie by loop pieces rotating open and sliding apart, ends swinging.)
- Type: storyteller's placard (dark lacquer, thin gold line, small seal)
  for Hinglish captions; shloka as cut letters on a dark hide plaque
  (letters glow), small श्रीमद्भगवद्गीता credit; no verse code on screen.
- Transitions: lamp dim/flare + lacquer pillar wipe; never crossfade.
- Stage: lacquer frame (lintel + pillars, gold cloud curls) around the
  cloth; most of the cloth stays empty; figures in profile.

## Shot list (10 shots, ~48 s placeholder timings, 30 fps)
| # | Line | Shot | What actually moves |
|---|------|------|---------------------|
| S1 | L1 | Storm cloth, 1 guttering lamp; Arjun puppet kneels on rock piece, bow trembling | wave strips slide opposite (parallax), rain slits fall, wind ribbons, Arjun breathing/head bow, bow-arm tremor, flame swap+flicker, push-in |
| S2 | L2 | Closer; wind tears past | stronger wind pieces, uttariya/tassel pendulum, tremor decays, head lifts slightly |
| S3 | L2 | Wave-crest macro (carved strips fill cloth) | strips slide/shake at 12 fps swap, foam coin-holes drift, spray slits, lateral pan |
| S4 | L3 | Lamps flare; Krishna walks in from left on rod, halo sun-disc behind | walk cycle (legs pendulum, bob), mor-pankh sway, halo rays rotate, light particles = rising carved motes, shloka line 1 cut-letters reveal |
| S5 | L3 | Krishna stops centre, raises bansuri to lips (IK arms), plays | arm IK raise, fingers/head sway to phrase, uttariya flows, shloka line 2 reveal, slow push-in |
| S6 | L4 | Abhyaasa: hill + path piece; carved footprints press on one by one toward a lamp | footprint press-on snap + dust dabs, camera tracks up path, grass/tree lace sways |
| S7 | L4 | Vairaagya: rope piece with 3 knot loops | loops rotate open one by one, slide apart, ends swing on rivets, motes drift, lamp steadies |
| S8 | L5 | Lamp macro: big diya piece, flame tongues dance → steady; second lamp lights | flame swap 12 fps, colour/brightness returns (lamp dial), marigold pieces press on, slow push |
| S9 | L6 | Sunrise: sun disc rises, calm wave strips, Arjun rises kneel→stand, bow grounded | sun rise+ray rotation, shimmer holes drift, birds cross flapping, Arjun stand + breathing, pull-back |
| S10 | L6 | Wide hold, full warm cloth | birds, shimmer, flame steady flicker, tassel sway, placard out, gentle light breathing |

## Retiming
`timeline.json` placeholder = v1 timings scaled to 48 s, fps 30.
Parent retimes `lines[].start/duration/total_duration` to final voice;
shots fill line spans split by weight. Silent render: `out/silent-v2.mp4`.
