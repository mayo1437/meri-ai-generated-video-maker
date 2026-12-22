# VS script generation template (Lenal, 2026-12-23)

Rules: NO gods, NO heroes. Ghosts/monsters/creatures/demons/cryptids/
cursed objects/weapons-astras as objects only. Sci-Fi Sitcom Arena:
ZORP cocky alien (loud, often wrong), BOLT deadpan robot (stats, dry).
Deep clean male VO for hook + verdict only. Jokes always on hosts.

## Master clock (32s, 80-95 spoken words)
0-2.5s VO hook (<=12 words, both holograms lunging, hook text burned in)
2.5-5s host bet (alien picks loud/wrong side, robot odds, Team A/B)
5-11s rounds 1-2 (stat, score slam, host joke)
11-14s re-hook ("but here's where it gets worse...") weakness teased
14-21s rounds 3-4 (counter-stat, score flips/ties)
21-26s clash (3 rapid beats, weakness revealed ~75%)
26-30s VO verdict (~85%): winner + one-line reason, debatable, callback
30-33s comment bait + winner-stays + loop to frame 1. No subscribe ask.

## Generation prompt slots
Fighter A/B {name, category, 3 feats, 1 weakness, signature visual};
hook type rotate {wrong-winner, hidden-weakness, impossible-condition,
scale-shock, negative-warning, verdict-first, host-bet}; 4 round
categories vary order {Power, Speed, Fear, Durability, Trickery,
Weakness, Range, Curse}; joke mechanism rotate {rule-of-three,
misdirection, reversal, literal-robot, alien-overconfidence, callback};
unique arena gag; previous winner (winner-stays).
Output timed AV table + title + caption + pinned comment.

## Quality gates (fail = rewrite)
2s muted test; word budget; >=3 jokes on hosts, funny word last;
open loops (weakness teased <=14s, revealed >=21s); score plausibly
ties/flips; variation vs last 3 episodes (hook/joke/rounds/gag);
no gods/heroes/wielders/copyrighted likeness; folklore respectful;
AI disclosure; loop check.

## Sample scripts
1. Chudail vs Wendigo: VO "She calls your name. It eats... and stays
   hungry." Zorp brings snacks, Bolt: "You are the snack." Fear 1-0,
   Power 1-1, re-hook "hunger is his leash", Trickery 2-1 (voice mimic),
   verdict VO "Winner: Chudail. You can't eat what only calls."
2. Brahmastra vs Pashupatastra (objects only): VO "Two weapons. Zero
   survivors. One rule: never fire both." Destruction 1-0, Range 1-1,
   re-hook "control is the deciding stat", Invocation 1-2, Counter 1-3,
   verdict VO "Winner: Pashupatastra. The strongest weapon is the one
   never used."
