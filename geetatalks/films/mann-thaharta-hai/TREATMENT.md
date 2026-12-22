# Mann Thaharta Hai — Treatment

Sample GeetaTalks film. Shloka: **असंशयं महाबाहो मनो दुर्निग्रहं चलम्। अभ्यासेन तु कौन्तेय वैराग्येण च गृह्यते॥**
(Shrimad Bhagavad Gita, Adhyay 6 — chapter credited in description metadata
only; no verse code burned into the film. A small श्रीमद्भगवद्गीता caption is
allowed on the shloka shots.) 1080×1920, 24 fps, impasto palette-knife style
(`styles/impasto/STYLE.md` invariants kept; rendered with a deterministic
Python/PIL engine, `geetatalks/engine/impasto.py`, since no browser is
available in this environment). Reverent and educational: the mind is not
the enemy; practice and letting-go steady it.

## Three candidate structures

1. **Storm → sunrise (same wide shot, before/after).** A kneeling warrior
   with bow on a rock in a grey-blue storm sea, one golden lamp coloured;
   wind and waves; golden light break with a distant Krishna silhouette for
   the shloka; the two paths shown as footsteps (abhyasa) and loosening rope
   knots (vairagya); lamp flame steadies as colour is re-laid by knife;
   sunrise over still water echoing the opening composition. Colour itself
   tells the story (native impasto moves: one coloured thing, colour
   re-laid, raking light, paint-over transitions).
2. **One object, many returns.** A single diya in a dark room; each return
   of attention re-lights / re-colours part of the room. Intimate, but the
   Arjun–Krishna frame and the "wind" metaphor have nowhere to live, and a
   locked room risks visual monotony at Shorts pace.
3. **Portrait in layers.** Arjun's silhouette painted coarse-to-fine as the
   narration proceeds, Krishna's light entering as a second layer. Strong
   faces are exactly what this medium (and reverence) forbids here —
   silhouette + rim light only — so a portrait-led structure fights the brief.

**Choice: structure 1.** It carries the hook in the first 2.5 s (storm,
warrior, one lamp), gives the shloka a light-break reveal, makes abhyasa /
vairagya literally visible as two different actions, and the repeated wide
shot lands "har lautna, ek jeet hai" without a word of extra text.

## Shot list (10 shots, 41.396 s; real voice timings applied)

| # | Line | Shot | Camera | What moves |
|---|------|------|--------|------------|
| S1 | L1 hook | Storm sea wide, kneeling warrior + bow on rock, one golden lamp | push-in | wind dabs, guttering flame |
| S2 | L2 | Warrior closer, wind tearing past | push-in | wind, flame |
| S3 | L2 | Wave crests macro | macro slide | foam dabs, wind |
| S4 | L3 | Golden light break; Krishna silhouette (back/¾, mor-pankh, bansuri, sun-disc halo, rim light, no face); shloka line 1 laid in | tilt-up | raking light sweep |
| S5 | L3 | Same, shloka line 2 laid in | push-in | raking light |
| S6 | L4 | **Abhyasa:** worn path up a dawn hill, footsteps laid one by one toward a lamp | tilt-up | footsteps appear |
| S7 | L4 | **Vairagya:** rope with three knots | locked (slight push) | knots loosen, grow, slip, fade; dust motes |
| S8 | L5 | Macro diya, grey world | macro slide | colour re-laid by knife (diagonal reveal), flame steadies, marigold petals colour |
| S9 | L6 | Sunrise, still water, sun reflection dabs; opening wide echoed | pull-back | calm flame, two birds |
| S10 | L6 + tail | Same wide, locked | locked, light moves | raking light sweep, birds |

Camera grammar used: push-in ×3, tilt-up ×2, macro slide ×2, pull-back,
locked/light-moves — five move types. Transitions are paint-over sweeps
with a dabbed knife edge (0.55 s), never dissolves. Static paint is static:
plates are pre-rendered once with fixed seeds; only wind, foam, footsteps,
rope, flame, birds and light move. No film grain.

Type: shloka in Noto Serif Devanagari SemiBold, dark brown on the pale gold
sky, inside safe margins (≥140 px top, ≥90 px sides); Hinglish captions in
Noto Serif SemiBold, ≤2 lines, bottom safe area (ends 190 px above the
frame edge, clear of the 320 px bottom zone), held speech + 0.6 s.

## Cue / sound map (for coordinator; this deliverable is silent)

| Time (placeholder) | Voice | Music / bed | Foley |
|---|---|---|---|
| 0.4–4.5 L1 | hook, close and quiet | solo tanpura-like drone enters under storm bed | sea + wind bed, knife scrape on first paint |
| 5.2–11.1 L2 | Arjun's complaint | low strings / sarangi line, unresolved | wind gusts on "hawa", foam hiss |
| 12.0–19.4 L3 | shloka, slow, weighted | music thins to drone + soft bansuri phrase (suggestion, not melody quote) | paint-over scrape into light; near-silence under second line |
| 20.4–24.2 L4a | "do raaste… abhyaas" | gentle pulse begins (one soft beat per footstep) | soft footstep dabs |
| 24.2–27.1 L4b | "…aur vairagya" | pulse releases, open chord | rope creak loosening, fibres |
| 27.8–32.6 L5 | practical instruction | warm harmonium/piano enters | knife scrapes as colour is re-laid; flame settles (wind bed fades out) |
| 33.5–41.4 L6 + tail | closing line, then hold | phrase resolves; drone alone at end | still water, distant birds, one last soft scrape |

Mix guidance from the style: duck music/beds ~8 dB under voice, −14 LUFS.

## Retiming

Real voice timings are applied: `lines[].start`/`duration` are the exact
semantic speech timings (L1 0.400–4.467 … L6 33.454–38.996, total
41.396 s). Shots fill each line plus its following pause (L1 visuals from
0.0 so the hook precedes the voice; final sunrise shot runs to
`total_duration`); captions hold into the pause (≥ speech + 0.6 s).
To retime again, edit `start`/`duration`/`total_duration` in
`timeline.json` and the matching `captions.srt` cues.
