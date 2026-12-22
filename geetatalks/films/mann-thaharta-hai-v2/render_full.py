#!/usr/bin/env python3
"""GeetaTalks v2 — FULL ~50s silent shadow-puppet film.

Builds on render_v2.py (jointed puppets, scenery, tonemap) and
render_15s.py (15s proof: glow, embers, petals, ripple rings, bease
easing that never hits zero velocity). All timings live in
timeline-full.json (shots / captions / shloka paint / prompt) for
retiming to the final voice.

Arc: storm hook (Arjun toward viewer, lamp flare) -> waves -> Krishna
walks in, shloka plaque paints (2 lines) -> bansuri -> open-palm
gesture on "matlab saaf hai" -> footprints (abhyas) -> knots untie
(vairagya) -> diya steadies with breathing rings (saans) -> mala
counting (naam) -> Arjun stands beside Krishna (ghar) -> both present,
comment-prompt placard pulses.

Usage:
  python3 render_full.py --stills       # key frames + sheet -> stills_full/
  python3 render_full.py                # render -> out/silent-full.mp4
  python3 render_full.py --qa           # per-second motion stats
  python3 render_full.py --deliverables # poster + contact sheet from mp4
"""
import argparse, json, math, os, subprocess, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render_v2 as rv
import render_15s as r15
from render_v2 import (W, H, Ctx, clamp, lerp, ease, hash1, noise1, add, sub, mul, norm,
                       lerp2, cloud, wave_strip, ground_strip, sun_disc, diya,
                       rain_wind, motes, bird, bansuri, bansuri_grips,
                       tonemap, draw_frame, font, wrap,
                       GOLD, OCHRE, VERM, FLAME, MALA, JADE, INDIGO, HOLE, BROWN)
from render_15s import (bease, pulse, embers, petals, spiral_motes,
                        ripple_rings, add_glow, storm15, warm_set, arjun_edge,
                        KRISHNA, ARJUN_L, DIYA_L, DIYA_R)

TL = json.load(open(os.path.join(HERE, "timeline-full.json")))
FPS = int(TL["fps"]); TOTAL = float(TL["total_duration"])
TRANS = float(TL.get("transition", 0.55))
SHOTS = TL["shots"]; CAPS = TL["captions"]; SH = TL["shloka"]; PROMPT = TL["prompt"]
F_CAP = font("NotoSerif-SemiBold.ttf", 40)
F_DEV_S = font("NotoSerifDevanagari-SemiBold.ttf", 35)


# ---------- dignified character refinement (Suhani art direction) ----------
# Krishna must read divine, Arjun noble: taller elegant proportions,
# smaller refined profile head (serene almond eye, gentle nose/chin),
# subtler rivets, thinner rods, no body wobble for Krishna.
from render_v2 import Puppet, INK, JADE, MALA, DEEP
class RefinedPuppet(Puppet):
    def draw(self, c, root, torso=0, head=0, thigh_n=8, shin_n=-6, thigh_f=-10,
             shin_f=8, hand_n=None, hand_f=None, scale=1.0, t=0.0, tremor=1.0,
             uttariya=0.0, feather_sway=0.0, layer=1.0, alpha=240):
        # Krishna glides: almost no tremor. Arjun: subtle, hands/bow carry it.
        tremor = tremor * (0.12 if self.kind == "krishna" else 0.42)
        f = self.f; s = scale
        tx = (noise1(t * 1.1, 11) - 0.5) * 4 * tremor
        ty = (noise1(t * 1.2, 23) - 0.5) * 3.5 * tremor
        root = (root[0] + tx, root[1] + ty)
        def V(ang, length):
            r = math.radians(ang); return (f * math.sin(r) * length * s, math.cos(r) * length * s)
        def U(ang, length):
            r = math.radians(ang); return (f * math.sin(r) * length * s, -math.cos(r) * length * s)
        hip = root; shoulder = add(hip, U(torso, 288)); neck = add(shoulder, U(torso, 40))
        head_c = add(neck, U(torso + head, 64))
        knee_n = add(hip, V(thigh_n, 212)); ank_n = add(knee_n, V(thigh_n + shin_n, 212))
        knee_f = add(hip, V(thigh_f, 212)); ank_f = add(knee_f, V(thigh_f + shin_f, 212))
        sh_f = add(shoulder, (-f * 14 * s, 10 * s)); sh_n = add(shoulder, (f * 12 * s, 8 * s))
        # rods: thin, faint (Krishna faintest)
        rod_a = 48 if self.kind == "krishna" else 72
        for pt, dx in [(neck, -f * 64)] + [(h, f * 48) for h in (hand_f, hand_n) if h]:
            x, y = c.P(pt[0], pt[1], layer)
            c.d.line([x, y, x + dx * c.S(1, layer), H + 40],
                     fill=(90, 80, 72, rod_a), width=max(2, int(c.S(3, layer))))
        from render_v2 import ik
        if hand_f:
            el, hd = ik(sh_f, hand_f, 172 * s, 172 * s, bend=f)
            c.limb(sh_f, el, 46 * s, 37 * s, self.sleeve, alpha - 25, layer)
            c.limb(el, hd, 35 * s, 27 * s, self.skin, alpha - 25, layer)
            c.circ(hd, 18 * s, self.skin, alpha - 25, layer, True)
        c.limb(hip, knee_f, 60 * s, 45 * s, self.dhoti, alpha - 30, layer)
        c.limb(knee_f, ank_f, 41 * s, 30 * s, self.skin, alpha - 30, layer)
        self._foot(c, ank_f, s, alpha - 30, layer)
        if uttariya > 0:  # long flowing sash, slow wave
            pts = []; base = add(shoulder, (-f * 26 * s, 30 * s))
            for i in range(10):
                u = i / 9; x = base[0] - f * u * 330 * s * uttariya
                y = base[1] + u * 240 * s + math.sin(u * 4.6 - t * 2.2) * 30 * s * u * uttariya
                pts.append((x, y))
            rib = pts + [(x, y + 38 * s) for x, y in reversed(pts)]
            c.poly(rib, JADE if self.kind == "krishna" else GOLD, alpha - 35, True, layer, 3)
            c.circ(pts[-1], 11 * s, GOLD, alpha, layer, True)
        ax = norm(sub(shoulder, hip)); n = (-ax[1], ax[0])
        torso_pts = [add(hip, mul(n, 50 * s)), add(shoulder, mul(n, 62 * s)),
                     sub(shoulder, mul(n, 62 * s)), sub(hip, mul(n, 50 * s))]
        c.poly(torso_pts, self.torso, alpha, True, layer, 3)
        c.crescents(add(hip, mul(n, 34 * s)), add(shoulder, mul(n, 44 * s)), 5, 11 * s, layer)
        c.crescents(sub(hip, mul(n, 34 * s)), sub(shoulder, mul(n, 44 * s)), 5, 11 * s, layer)
        belt = [add(hip, mul(n, 55 * s)), add(add(hip, U(torso, 38)), mul(n, 53 * s)),
                sub(add(hip, U(torso, 38)), mul(n, 53 * s)), sub(hip, mul(n, 55 * s))]
        c.poly(belt, self.trim, alpha, True, layer, 3)
        c.holes_row(add(hip, mul(n, 40 * s)), sub(hip, mul(n, 40 * s)), 5, 7 * s, layer)
        collar_c = add(shoulder, U(torso, 14))
        c.ell(collar_c, 57 * s, 23 * s, GOLD if self.kind == "krishna" else OCHRE, alpha, layer, True)
        c.holes_row(add(collar_c, (-38 * s, 0)), add(collar_c, (38 * s, 0)), 5, 5 * s, layer)
        # sacred thread diagonal (Krishna) / chest strap (Arjun)
        c.line([add(shoulder, mul(n, 44 * s)), sub(hip, mul(n, 38 * s))],
               (243, 226, 191) if self.kind == "krishna" else GOLD, 6 * s, alpha - 30, layer)
        hem_y, flare = 168 * s, 98 * s
        dh = [add(hip, (-flare, hem_y)), add(hip, (-50 * s, -6 * s)),
              add(hip, (50 * s, -6 * s)), add(hip, (flare, hem_y))]
        c.poly(dh, self.dhoti, alpha, True, layer, 3)
        c.line([dh[0], dh[3]], self.trim, 12 * s, alpha, layer)
        for px in (-52, -18, 18, 52):  # dhoti pleats
            c.line([add(hip, (px * 0.55 * s, 8 * s)), add(hip, (px * s, hem_y - 14 * s))],
                   self.trim, 4 * s, alpha - 70, layer)
        c.crescents(add(hip, (-64 * s, 70 * s)), add(hip, (64 * s, 70 * s)), 6, 11 * s, layer)
        c.limb(shoulder, add(head_c, (0, 26 * s)), 41 * s, 36 * s, self.skin, alpha, layer)
        c.limb(hip, knee_n, 63 * s, 46 * s, self.dhoti, alpha, layer)
        c.limb(knee_n, ank_n, 43 * s, 31 * s, self.skin, alpha, layer)
        self._foot(c, ank_n, s, alpha, layer)
        self._head(c, head_c, torso + head, s, t, feather_sway, layer, alpha)
        if hand_n:
            el, hd = ik(sh_n, hand_n, 172 * s, 172 * s, bend=f)
            c.limb(sh_n, el, 49 * s, 39 * s, self.sleeve, alpha, layer)
            c.limb(el, hd, 37 * s, 28 * s, self.skin, alpha, layer)
            c.circ(hd, 19 * s, self.skin, alpha, layer, True)
            self._rivet(c, el, layer)
        for j in (sh_n, hip, knee_n):
            self._rivet(c, j, layer)
        return {"hip": hip, "shoulder": shoulder, "neck": neck, "head": head_c,
                "mouth": add(head_c, (f * 44 * s, 14 * s))}
    def _rivet(self, c, pt, layer):
        c.circ(pt, 7, INK, 205, layer); c.circ(pt, 3.2, (243, 226, 191), 220, layer)
    def _head(self, c, hc, ang, s, t, sway, layer, alpha):
        f = self.f; r = 54 * s
        c.circ(add(hc, (-f * 22 * s, -14 * s)), r * 0.94, INK, alpha, layer)  # hair mass
        bun = add(hc, (-f * 28 * s, -54 * s)); c.circ(bun, 24 * s, INK, alpha, layer, True)
        c.circ(hc, r, self.skin, alpha, layer, True)
        # refined profile: smooth forehead -> gentle nose -> lips -> chin -> jaw
        prof = [(30, -44), (44, -22), (52, -6), (65, 6), (52, 14), (55, 24),
                (46, 38), (30, 50), (12, 54), (24, 20), (26, -14)]
        pts = [add(hc, (f * x * s, y * s)) for x, y in prof]
        c.poly(pts, self.skin, alpha, False, layer)
        c.line(pts[:8], INK, 3 * s, alpha, layer)
        # serene almond eye: curved lid line + slim almond of light, half-lowered
        ex, ey = add(hc, (f * 26 * s, -6 * s))
        c.ell((ex, ey), 10 * s, 3.4 * s, INK, 235, layer)
        c.line([add(hc, (f * 13 * s, -13 * s)), add(hc, (f * 27 * s, -16 * s)),
                add(hc, (f * 40 * s, -12 * s))], INK, 4.5 * s, alpha, layer)  # brow
        c.line([add(hc, (f * 15 * s, -3 * s)), add(hc, (f * 27 * s, -1 * s)),
                add(hc, (f * 38 * s, -4 * s))], INK, 3 * s, alpha, layer)     # lid
        c.circ(add(hc, (-f * 6 * s, 22 * s)), 6 * s, GOLD, alpha, layer, True)
        c.line([add(hc, (-f * 6 * s, 28 * s)), add(hc, (-f * 6 * s, 40 * s))],
               GOLD, 3.5 * s, alpha, layer)                                    # earring drop
        if self.kind == "krishna":
            a = math.radians(-34 + sway * 0.7)
            tip = add(bun, (f * math.sin(a) * 228 * s, -math.cos(a) * 228 * s))
            mid = add(bun, (f * math.sin(a) * 112 * s - f * 20 * s, -math.cos(a) * 112 * s))
            c.line([bun, mid, tip], MALA, 8 * s, alpha, layer)
            c.ell(tip, 33 * s, 50 * s, MALA, alpha, layer, True)   # elegant teardrop eye
            c.ell(tip, 21 * s, 34 * s, JADE, alpha, layer)
            c.ell(tip, 13 * s, 21 * s, GOLD, alpha, layer)
            c.ell(tip, 7 * s, 12 * s, DEEP, alpha, layer)
            c.line([add(bun, (f * 30 * s, -6 * s)), add(hc, (f * 40 * s, -34 * s))],
                   GOLD, 7 * s, alpha, layer)                       # mukut band
            self._rivet(c, bun, layer)
        else:
            c.line([add(hc, (-f * 44 * s, -30 * s)), add(hc, (f * 42 * s, -40 * s))],
                   GOLD, 12 * s, alpha, layer)
            c.circ(add(hc, (f * 4 * s, -46 * s)), 9 * s, VERM, alpha, layer, True)

KRISHNA = RefinedPuppet("krishna", 1)
ARJUN_L = RefinedPuppet("arjun", -1)
r15.KRISHNA = KRISHNA; r15.ARJUN_L = ARJUN_L
r15.ARJUN_R = RefinedPuppet("arjun", 1)

# ---------- Krishna two-shot variants ----------
def krishna_play(c, t, raise_from=58, raise_k=1.0, play=1.0, x=405):
    sway = math.sin(t * 2.1) * 10 + math.sin(t * 3.7) * 4
    hip = (x, 1118 + math.sin(t * 1.75) * 3.5)
    mouth = (x + 60, 752 + math.sin(t * 1.75) * 3.5)
    ang = lerp(raise_from, 16, raise_k) + math.sin(t * 1.75) * 2.0 * raise_k \
        + math.sin(t * 3.4) * 1.1 * play
    g_n, g_f = bansuri_grips(mouth, ang)
    KRISHNA.draw(c, hip, torso=3 + math.sin(t * 1.75) * 2.8,
                 head=-7 + math.sin(t * 1.75 + 0.6) * 2.0,
                 thigh_n=9 + math.sin(t * 3.5) * 2.2 * play, shin_n=-7,
                 thigh_f=-13, shin_f=10 + math.sin(t * 3.5 + 1) * 2 * play,
                 hand_n=g_n, hand_f=g_f, scale=1.0, t=t, tremor=0.4,
                 uttariya=1.05, feather_sway=sway)
    bansuri(c, mouth, ang, 1.0)
    c.circ(g_n, 18, KRISHNA.skin, 246, 1.04, True)
    c.circ(g_f, 17, KRISHNA.skin, 246, 1.04, True)
    for g in (g_n, g_f):
        for fi in range(3):
            c.line([(g[0] - 8 + fi * 8, g[1] - 13), (g[0] - 5 + fi * 8, g[1] + 12)],
                   INK, 2.5, 200, 1.05)
    if play > 0.02:
        tip = add(mouth, mul((math.cos(math.radians(ang)),
                              math.sin(math.radians(ang))), 330))
        ripple_rings(c, t, tip); spiral_motes(c, t, (465, 830), n=22)
    return mouth

def krishna_gesture(c, t, k, x=405):
    """Bansuri lowers to one hand; other palm opens toward Arjun/viewer."""
    sway = math.sin(t * 2.1) * 10 + math.sin(t * 3.7) * 4
    hip = (x, 1118 + math.sin(t * 1.75) * 3.5)
    mouth = (x + 60, 752 + math.sin(t * 1.75) * 3.5)
    ang = lerp(16, 64, k)
    g_n, g_f = bansuri_grips(mouth, ang)
    palm = (x + 252 + math.sin(t * 1.9) * 10, 952 + math.cos(t * 1.6) * 12)
    hn = lerp2(g_n, palm, k)
    KRISHNA.draw(c, hip, torso=4 + math.sin(t * 1.75) * 2.4,
                 head=lerp(-7, 2, k) + math.sin(t * 1.5) * 2.6,
                 thigh_n=9, shin_n=-7, thigh_f=-13, shin_f=10,
                 hand_n=hn, hand_f=g_f, scale=1.0, t=t, tremor=0.4,
                 uttariya=1.0, feather_sway=sway)
    bansuri(c, mouth, ang, 1.0)
    c.circ(g_f, 22, KRISHNA.skin, 246, 1.04, True)
    if k > 0.4:  # open palm: bigger hand disc + carved finger holes + rings
        c.circ(hn, 30, KRISHNA.skin, 248, 1.05, True)
        for i in range(4):
            c.circ((hn[0] - 15 + i * 10, hn[1] - 26), 4.5, HOLE, 255, 1.05)
        ripple_rings(c, t, hn)
    else:
        c.circ(hn, 23, KRISHNA.skin, 246, 1.04, True)
    return hn

def warm_extras(c, t, birds=0, shimmer=False, petal_n=16):
    if birds:
        for i in range(birds):
            bx = ((t * (74 + i * 19) + i * 360) % (W + 440)) - 220
            by = 438 + i * 74 + math.sin(t * 1.8 + i * 2) * 24
            bird(c, (bx, by), 0.8 + hash1(i) * 0.3, t * 9 + i * 2.4, 0.72)
    diya(c, DIYA_L, 1.07, flame=0.45, t=t, layer=1.06)
    diya(c, DIYA_R, 1.02, flame=0.45, t=t + 2.0, layer=1.06)
    embers(c, t, [(DIYA_L[0], DIYA_L[1] - 110), (DIYA_R[0], DIYA_R[1] - 110)],
           n=26, strength=1.0)
    petals(c, t, n=petal_n)
    if shimmer:
        for i in range(30):
            x = (hash1(i * 3.9) * (W + 240) + t * (46 + hash1(i) * 78)) % (W + 240) - 120
            y = 1490 + hash1(i * 6.3) * 300 + math.sin(t * 2.6 + i * 1.8) * 8
            c.ell((x, y), 15 + hash1(i * 2) * 22, 5.0, HOLE, 150, 1.0)

# ---------- shots: fn(c, t, lt, dur) -> (lamp, extra) ----------
def s_hook(c, t, lt, dur):
    lamp, extra = storm15(c, t, clamp(lt / dur) * 0.45)
    flare = pulse(t, 1.25, 0.30) + 0.7 * pulse(t, 2.7, 0.26)  # lamp answers
    return lamp + flare * 0.30, {"glow": extra["glow"] + flare * 0.30}

def s_storm(c, t, lt, dur):
    return storm15(c, t, 0.45 + clamp(lt / dur) * 0.55)

def s_waves(c, t, lt, dur):
    lamp, extra = rv.waves_scene(c, t, clamp(lt / dur))
    return lamp + 0.06 * math.sin(t * 2.4), {"glow": 0.08}

def s_arrival(c, t, lt, dur):
    u = clamp(lt / dur)
    warm_set(c, t, rain_k=max(0.0, 0.75 * (1 - lt / 2.4)))
    arjun_edge(c, t, stand_k=0.12 * bease(u), trem=lerp(1.5, 0.85, bease(u)))
    sway = math.sin(t * 2.1) * 9 + math.sin(t * 3.7) * 3.5
    walk = bease(clamp(lt / 3.1)); x = lerp(-150, 405, walk)
    ph = t * 6.4; moving = clamp(1 - max(0.0, lt - 3.1) / 0.8)
    hip = (x, 1118 - abs(math.sin(ph)) * 10 * moving + math.sin(t * 1.75) * 3.5)
    hn = (x + 120 + math.sin(ph) * 68 * moving, 1236 + math.cos(ph) * 14 * moving)
    hf = (x - 106 - math.sin(ph) * 68 * moving, 1246 - math.cos(ph) * 14 * moving)
    bless = bease(clamp((lt - 3.2) / 1.1))
    hn = lerp2(hn, (x + 168, 1002 + math.sin(t * 1.75) * 7), bless)
    hf = lerp2(hf, (x + 104, 1062 + math.cos(t * 1.6) * 7), bless)
    KRISHNA.draw(c, hip, torso=5 + math.sin(ph) * 2.6 * moving + math.sin(t * 1.75) * 1.6,
                 head=-5 + math.sin(t * 1.3) * 2.5,
                 thigh_n=28 * math.sin(ph) * moving + 5,
                 shin_n=-21 * max(0, math.sin(ph + 0.7)) * moving - 4,
                 thigh_f=28 * math.sin(ph + math.pi) * moving - 5,
                 shin_f=-21 * max(0, math.sin(ph + math.pi + 0.7)) * moving - 4,
                 hand_n=hn, hand_f=hf, scale=1.0, t=t, tremor=0.55,
                 uttariya=0.95, feather_sway=sway + math.sin(ph) * 7 * moving)
    flare = 0.55 * pulse(lt, 1.3, 0.34) + 0.55 * pulse(lt, 2.7, 0.34)
    lamp = lerp(0.50, 1.28, bease(clamp(lt / 4.2))) + flare * 0.35
    diya(c, DIYA_L, 0.45 + 0.62 * bease(clamp((lt - 1.0) / 1.4)),
         flame=lerp(1.6, 0.6, bease(clamp(lt / 4.2))), t=t, layer=1.06)
    diya(c, DIYA_R, 0.40 + 0.62 * bease(clamp((lt - 2.4) / 1.4)),
         flame=lerp(1.8, 0.6, bease(clamp(lt / 4.2))), t=t + 2.0, layer=1.06)
    embers(c, t, [(DIYA_L[0], DIYA_L[1] - 90), (DIYA_R[0], DIYA_R[1] - 90)],
           n=26, strength=0.6 + 0.7 * bease(clamp(lt / 4.2)))
    petals(c, t, n=int(4 + 12 * bease(u)))
    return lamp, {"glow": 0.10 + 0.28 * bease(clamp(lt / 4.2)) + flare * 0.22}

def s_bansuri(c, t, lt, dur):
    warm_set(c, t)
    arjun_edge(c, t, stand_k=0.12 + 0.10 * bease(clamp(lt / dur)), trem=0.75)
    raise_k = bease(clamp(lt / 1.5)); play = bease(clamp((lt - 1.3) / 0.8))
    # hands travel from blessing pose to the bansuri as it rises
    sway = math.sin(t * 2.1) * 10 + math.sin(t * 3.7) * 4
    hip = (405, 1118 + math.sin(t * 1.75) * 3.5)
    mouth = (465, 752 + math.sin(t * 1.75) * 3.5)
    ang = lerp(58, 16, raise_k) + math.sin(t * 3.4) * 1.1 * play
    g_n, g_f = bansuri_grips(mouth, ang)
    hn = lerp2((573, 1002), g_n, raise_k); hf = lerp2((509, 1062), g_f, raise_k)
    KRISHNA.draw(c, hip, torso=3 + math.sin(t * 1.75) * 2.8,
                 head=-7 + math.sin(t * 1.75 + 0.6) * 2.0,
                 thigh_n=9 + math.sin(t * 3.5) * 2.2 * play, shin_n=-7,
                 thigh_f=-13, shin_f=10 + math.sin(t * 3.5 + 1) * 2 * play,
                 hand_n=hn, hand_f=hf, scale=1.0, t=t, tremor=0.4,
                 uttariya=1.05, feather_sway=sway)
    bansuri(c, mouth, ang, 1.0)
    c.circ(hn, 18, KRISHNA.skin, 246, 1.04, True)
    c.circ(hf, 17, KRISHNA.skin, 246, 1.04, True)
    if play > 0.02:
        tip = add(mouth, mul((math.cos(math.radians(ang)),
                              math.sin(math.radians(ang))), 330))
        ripple_rings(c, t, tip); spiral_motes(c, t, (465, 830), n=22)
    warm_extras(c, t, birds=2)
    return 1.32 + 0.06 * math.sin(t * 2.2), {"glow": 0.40 + 0.09 * math.sin(t * 2.2)}

def s_gesture(c, t, lt, dur):
    warm_set(c, t)
    arjun_edge(c, t, stand_k=0.22 + 0.18 * bease(clamp(lt / dur)),
               trem=lerp(0.7, 0.45, bease(clamp(lt / dur))))
    k = bease(clamp(lt / 1.3))
    krishna_gesture(c, t, k)
    warm_extras(c, t, birds=2)
    flare = pulse(lt, 0.65, 0.4)  # light lifts on "matlab saaf hai"
    return 1.34 + flare * 0.22 + 0.05 * math.sin(t * 2.2), \
           {"glow": 0.42 + flare * 0.25 + 0.08 * math.sin(t * 2.2)}

def s_path(c, t, lt, dur):
    lamp, _ = rv.path_scene(c, t, clamp(lt / dur))
    petals(c, t, n=12); motes(c, t, 26, 48, 0.95)
    for i in range(2):
        bx = ((t * (80 + i * 23) + i * 420) % (W + 440)) - 220
        bird(c, (bx, 300 + i * 90 + math.sin(t * 1.8 + i) * 22), 1.0, t * 9 + i, 0.72)
    return lamp + 0.05 * math.sin(t * 2.0), {"glow": 0.22 + 0.06 * math.sin(t * 2.0)}

def s_rope(c, t, lt, dur):
    lamp, _ = rv.rope_scene(c, t, clamp(lt / dur))
    # marigold garland swaying across the top of the stage
    for i in range(26):
        u = i / 25; x = lerp(40, W - 40, u)
        y = 300 + math.sin(u * math.pi) * 150 + math.sin(t * 1.7 + u * 6) * 10
        c.circ((x, y), 17, FLAME if i % 2 else OCHRE, 238, 1.02, True)
        c.circ((x, y), 7, GOLD, 242, 1.02)
    diya(c, (215, 1478), 0.82, flame=0.55, t=t, layer=1.06)
    diya(c, (865, 1478), 0.82, flame=0.55, t=t + 1.7, layer=1.06)
    petals(c, t, n=24)
    embers(c, t, [(215, 1450), (865, 1450)], n=20, strength=0.85)
    return lamp * 0.84, {"glow": 0.10 + 0.04 * math.sin(t * 2.1)}

def s_lamp(c, t, lt, dur):
    u = clamp(lt / dur)
    lamp, _ = rv.lamp_scene(c, t, u)
    # breathing rings around the flame: expand on the inhale, fade out
    breath = (t / 4.0) % 1.0
    for k in range(3):
        bu = (breath + k / 3.0) % 1.0
        r = 120 + bu * 460; a = int(120 * (1 - bu) * (0.35 + 0.65 * bease(u)))
        if a > 8:
            x, y = c.P(540, 960, 1.03); rr = c.S(r, 1.03)
            c.d.ellipse([x - rr, y - rr * 0.88, x + rr, y + rr * 0.88],
                        outline=HOLE + (a,), width=max(2, int(c.S(6, 1.03))))
    embers(c, t, [(540, 900), (858, 1260)], n=30,
           strength=0.7 + 0.6 * bease(u))
    petals(c, t, n=10)
    glow = 0.18 + 0.34 * bease(clamp((u - 0.3) / 0.55)) \
        + 0.08 * math.sin(t * 2 * math.pi / 4.0)
    return lamp + 0.05 * math.sin(t * 2 * math.pi / 4.0), {"glow": glow}

def s_mala(c, t, lt, dur):
    warm_set(c, t)
    arjun_edge(c, t, stand_k=0.40 + 0.15 * bease(clamp(lt / dur)), trem=0.4)
    sway = math.sin(t * 2.1) * 9 + math.sin(t * 3.7) * 3.5
    hip = (405, 1118 + math.sin(t * 1.75) * 3.5)
    hn = (588 + math.sin(t * 1.9) * 8, 1038 + math.cos(t * 1.6) * 9)
    hf = (500, 1092 + math.sin(t * 1.5) * 7)
    KRISHNA.draw(c, hip, torso=4 + math.sin(t * 1.75) * 2.4,
                 head=-4 + math.sin(t * 1.4) * 2.6, thigh_n=9, shin_n=-7,
                 thigh_f=-13, shin_f=10, hand_n=hn, hand_f=hf, scale=1.0,
                 t=t, tremor=0.4, uttariya=1.0, feather_sway=sway)
    # mala loop from the hand; one bead lights in turn (naam counting)
    cx, cy, r = hn[0] + 6, hn[1] + 118, 96
    c.d.ellipse([c.P(cx - r, cy - r * 1.18, 1.05)[0], c.P(cx - r, cy - r * 1.18, 1.05)[1],
                 c.P(cx + r, cy + r * 1.18, 1.05)[0], c.P(cx + r, cy + r * 1.18, 1.05)[1]],
                outline=BROWN + (240,), width=max(2, int(c.S(5, 1.05))))
    lit = int(lt / 0.42) % 18
    for i in range(18):
        a = i / 18 * math.pi * 2 - math.pi / 2
        p = (cx + math.cos(a) * r, cy + math.sin(a) * r * 1.18)
        if i == lit:
            c.circ(p, 17, GOLD, 250, 1.06, True); c.circ(p, 8, HOLE, 255, 1.06)
        else:
            c.circ(p, 12, BROWN, 244, 1.06, True)
    c.circ(hn, 24, KRISHNA.skin, 248, 1.06, True)
    ripple_rings(c, t, (856, 980))  # Arjun's breathing settles
    warm_extras(c, t, birds=2)
    return 1.36 + 0.05 * math.sin(t * 2.0), {"glow": 0.42 + 0.08 * math.sin(t * 2.0)}

def s_homecoming(c, t, lt, dur):
    warm_set(c, t)
    stand = bease(clamp(lt / (dur * 0.72)))
    arjun_edge(c, t, stand_k=lerp(0.55, 1.0, stand), trem=lerp(0.4, 0.2, stand))
    krishna_play(c, t, raise_from=16, raise_k=1.0, play=1.0)
    warm_extras(c, t, birds=4, shimmer=True)
    rise = bease(clamp(lt / dur))
    return lerp(1.36, 1.52, rise) + 0.05 * math.sin(t * 2.1), \
           {"glow": lerp(0.42, 0.54, rise) + 0.08 * math.sin(t * 2.1)}

def s_ending(c, t, lt, dur):
    warm_set(c, t)
    arjun_edge(c, t, stand_k=1.0, trem=0.2)
    k = bease(clamp(lt / 1.6))
    krishna_gesture(c, t, k)
    warm_extras(c, t, birds=4, shimmer=True, petal_n=18)
    pulse_k = 0.5 + 0.5 * math.sin(t * 2 * math.pi / 2.6)
    return 1.50 + 0.07 * pulse_k, {"glow": 0.50 + 0.16 * pulse_k}

SCENES = {"hook": s_hook, "storm": s_storm, "waves": s_waves,
          "arrival": s_arrival, "bansuri": s_bansuri, "gesture": s_gesture,
          "path": s_path, "rope": s_rope, "lamp": s_lamp, "mala": s_mala,
          "homecoming": s_homecoming, "ending": s_ending}
CAM = {"hook":       ((540, 985, 1.00), (548, 1012, 1.20)),
       "storm":      ((548, 1012, 1.20), (556, 1042, 1.38)),
       "waves":      ((430, 980, 1.22), (660, 1020, 1.32)),
       "arrival":    ((540, 960, 1.13), (528, 950, 1.04)),
       "bansuri":    ((528, 950, 1.04), (530, 938, 1.10)),
       "gesture":    ((530, 938, 1.10), (535, 932, 1.15)),
       "path":       ((540, 1170, 1.10), (600, 855, 1.15)),
       "rope":       ((540, 905, 1.14), (540, 888, 1.29)),
       "lamp":       ((540, 1010, 1.02), (540, 995, 1.20)),
       "mala":       ((540, 960, 1.06), (535, 945, 1.14)),
       "homecoming": ((535, 945, 1.14), (532, 930, 1.10)),
       "ending":     ((532, 930, 1.10), (540, 950, 1.02))}  # slow pull-back

def render_shot(shot, t):
    dur = shot["end"] - shot["start"]
    u = clamp((t - shot["start"]) / dur)
    a, b = CAM[shot["scene"]]; k = bease(u)
    cam = (lerp(a[0], b[0], k) + math.sin(t * 0.7) * 6,
           lerp(a[1], b[1], k) + math.cos(t * 0.58) * 5,
           lerp(a[2], b[2], k) + math.sin(t * 0.9) * 0.006)
    c = Ctx(cam)
    lamp, extra = SCENES[shot["scene"]](c, t, t - shot["start"], dur)
    return c.img, lamp, extra

# ---------- plaque / captions / prompt ----------
def _dev_font_for(text, max_w, start=58):
    d = ImageDraw.Draw(Image.new("RGB", (4, 4))); size = start
    while size > 30:
        f = font("NotoSerifDevanagari-SemiBold.ttf", size)
        if d.textlength(text, font=f) <= max_w: return f
        size -= 2
    return font("NotoSerifDevanagari-SemiBold.ttf", 30)

F_DEV = _dev_font_for(max(SH["lines"], key=len), 856)

def draw_plaque(img, t):
    (p0, p1), (q0, q1) = SH["paint"]; f0, f1 = SH["fade_out"]
    if t < p0 - 0.45 or t > f1: return img
    bg_k = ease(clamp((t - (p0 - 0.45)) / 0.45)) * (1 - ease(clamp((t - f0) / (f1 - f0))))
    if bg_k <= 0.02: return img
    x0, y0, x1, y1 = 72, 100, W - 72, 408
    slide = int(26 * (1 - ease(clamp((t - (p0 - 0.45)) / 0.45))))
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([x0, y0 - slide, x1, y1 - slide], 22,
                        fill=(30, 17, 11, int(238 * bg_k)),
                        outline=(201, 138, 38, int(255 * bg_k)), width=3)
    d.text((W / 2, y0 + 16 - slide), SH["header"], font=F_DEV_S,
           fill=(220, 178, 96), anchor="ma")
    for i, (line, (a, b)) in enumerate(zip(SH["lines"], SH["paint"])):
        reveal = clamp((t - a) / (b - a))
        reveal = reveal * (0.85 + 0.15 * ease(reveal))
        if reveal <= 0: continue
        ty = y0 + 84 + i * 108 - slide
        tw = d.textlength(line, font=F_DEV); tx = (W - tw) / 2
        layer = Image.new("RGBA", (W, 120), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.text((tx, 16), line, font=F_DEV, fill=(255, 205, 110, 255))
        comp = Image.alpha_composite(layer.filter(ImageFilter.GaussianBlur(6)), layer)
        mask = Image.new("L", (W, 120), 0); md = ImageDraw.Draw(mask)
        edge = tx + tw * reveal; md.rectangle([0, 0, edge, 120], fill=255)
        alpha = ImageChops.multiply(comp.split()[3], mask)
        if bg_k < 1: alpha = alpha.point(lambda v: int(v * bg_k))
        img.paste(comp, (0, ty - 16), alpha)
        d = ImageDraw.Draw(img, "RGBA")
        if reveal < 1:
            for m in range(8):
                yy = ty + 8 + m * 11; xx = edge + math.sin(m * 2.4 + t * 9) * 10
                d.ellipse([xx - 6, yy - 6, xx + 6, yy + 6], fill=(246, 205, 92, 255))
    return img

def placard(img, text, alpha, y1, fnt=F_CAP, seal=True):
    txt = wrap(text, fnt, 830)
    bh = 60 + len(txt) * 54; y0 = y1 - bh
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")
    d.rounded_rectangle([72, y0, W - 72, y1], 18, fill=(34, 19, 13, alpha),
                        outline=(201, 138, 38, min(255, alpha + 13)), width=3)
    if seal:
        d.rounded_rectangle([96, y0 + 24, 152, y0 + 80], 8, fill=(184, 33, 26, alpha))
        d.text((124, y0 + 52), "गी", font=F_DEV_S, fill=(243, 226, 191), anchor="mm")
    ty = y0 + (bh - len(txt) * 54) / 2 + 8
    for ln in txt:
        d.text(((W + 56) / 2 if seal else W / 2, ty), ln, font=fnt,
               fill=(243, 226, 191, 255), anchor="ma"); ty += 54
    if alpha < 248:  # fade text with the placard, never pop ahead of it
        a = layer.split()[3].point(lambda v: int(v * alpha / 248))
        layer.putalpha(a)
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")

def draw_caption(img, t):
    for cap in CAPS:
        if cap["start"] - 0.02 <= t <= cap["end"]:
            in_k = ease(clamp((t - cap["start"]) / 0.24))
            out_k = ease(clamp((cap["end"] - t) / 0.18))
            alpha = int(242 * min(in_k, out_k)) if t > cap["start"] else 0
            if alpha < 8: return img
            return placard(img, cap["text"], alpha, H - 188 + int(20 * (1 - in_k)))
    return img

def draw_prompt(img, t):
    if not (PROMPT["start"] - 0.02 <= t <= PROMPT["end"]): return img
    in_k = ease(clamp((t - PROMPT["start"]) / 0.35))
    pulse_k = 0.5 + 0.5 * math.sin(t * 2 * math.pi / 2.6)
    # soft gold halo behind the placard, breathing to invite a reply
    halo = Image.new("RGBA", (W, H), (0, 0, 0, 0)); hd = ImageDraw.Draw(halo)
    grow = int(14 * pulse_k)
    hd.rounded_rectangle([52 - grow, H - 470 - grow, W - 52 + grow, H - 150 + grow],
                         30, fill=(246, 190, 80, int(70 * in_k * (0.4 + 0.6 * pulse_k))))
    img = Image.alpha_composite(img.convert("RGBA"),
                                halo.filter(ImageFilter.GaussianBlur(28))).convert("RGB")
    fnt = font("NotoSerif-SemiBold.ttf", 46)
    return placard(img, PROMPT["text"], int(248 * in_k),
                   H - 190 + int(24 * (1 - in_k)), fnt=fnt, seal=False)

def frame_at(t, caption=True):
    t = clamp(t, 0, TOTAL - 1e-4)
    idx = next(i for i, s in enumerate(SHOTS) if s["start"] <= t < s["end"]
               or i == len(SHOTS) - 1)
    shot = SHOTS[idx]
    overlay, lamp, extra = render_shot(shot, t)
    pillar_x = None
    if idx > 0 and shot.get("transition_in") == "pillar" \
            and t - shot["start"] < TRANS:
        poverlay, plamp, _ = render_shot(SHOTS[idx - 1], t)
        k = bease((t - shot["start"]) / TRANS)
        edge = int(lerp(-140, W + 140, k)); pillar_x = edge
        arr = np.asarray(overlay).copy(); parr = np.asarray(poverlay)
        if edge > 0: arr[:, :min(edge, W)] = parr[:, :min(edge, W)]
        overlay = Image.fromarray(arr)
        lamp = lerp(plamp, lamp, k) * (1 - 0.20 * math.sin(k * math.pi))
    img = tonemap(overlay, lamp, t)
    img = add_glow(img, extra.get("glow", 0.0))
    img = draw_plaque(img, t)
    if caption:
        img = draw_caption(img, t); img = draw_prompt(img, t)
    img = draw_frame(img)
    if pillar_x is not None and -80 < pillar_x < W + 80:
        d = ImageDraw.Draw(img, "RGBA")
        d.rectangle([pillar_x - 46, 0, pillar_x + 46, H], fill=(30, 16, 11, 255))
        d.rectangle([pillar_x - 52, 0, pillar_x - 46, H], fill=(201, 138, 38, 255))
        d.rectangle([pillar_x + 46, 0, pillar_x + 52, H], fill=(201, 138, 38, 255))
    return img

# ---------- outputs ----------
def encode(frames_iter, out, total_frames, label):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-crf", "18", "-preset", "medium", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    t0 = time.time()
    for i, img in enumerate(frames_iter):
        proc.stdin.write(np.asarray(img).tobytes())
        if i % 90 == 0: print(f"{label} {i}/{total_frames} {time.time()-t0:.0f}s", flush=True)
    proc.stdin.close(); proc.wait()
    print(f"{label} done in {time.time()-t0:.0f}s rc={proc.returncode}", flush=True)

def render_chunk(ab):
    a, b = ab; out = os.path.join(HERE, "out", f"partfull-{a}.mp4")
    encode((frame_at(i / FPS) for i in range(a, b)), out, b - a, f"chunk{a}")
    return out

def render_full():
    n = int(TOTAL * FPS); out = os.path.join(HERE, "out", "silent-full.mp4")
    workers = 4
    bounds = [(round(i * n / workers), round((i + 1) * n / workers))
              for i in range(workers)]
    import multiprocessing as mp
    t0 = time.time()
    with mp.Pool(workers) as pool:
        parts = pool.map(render_chunk, bounds)
    lst = os.path.join(HERE, "out", "partsfull.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", "-movflags", "+faststart", out],
                   check=True, stderr=subprocess.DEVNULL)
    for p in parts: os.remove(p)
    os.remove(lst)
    print(f"render done {out} {n} frames @{FPS}fps in {time.time()-t0:.0f}s")

def stills():
    out_dir = os.path.join(HERE, "stills_full"); os.makedirs(out_dir, exist_ok=True)
    times = [(s["id"] + "-" + s["scene"],
              s["start"] + (s["end"] - s["start"]) * 0.55) for s in SHOTS]
    times += [("hook-flare", 1.25), ("gesture-palm", 23.2), ("prompt", 47.8)]
    sheet = []
    for name, t in times:
        img = frame_at(t); img.save(os.path.join(out_dir, name + ".jpg"), quality=90)
        sheet.append((name, img)); print(name, round(t, 2))
    cols, tw, th = 5, 360, 640
    rows = math.ceil(len(sheet) / cols)
    cs = Image.new("RGB", (cols * tw, rows * th), (20, 14, 10))
    for i, (n, im) in enumerate(sheet):
        cs.paste(im.resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
    cs.save(os.path.join(out_dir, "sheet.jpg"), quality=90); print("sheet saved")

def qa(path):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo",
           "-pix_fmt", "gray", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    prev = None; per_sec = {}; idx = 0
    while True:
        buf = proc.stdout.read(W * H)
        if len(buf) < W * H: break
        cur = np.frombuffer(buf, dtype=np.uint8).astype(np.int16)
        if prev is not None:
            d = np.abs(cur - prev); sec = int((idx - 1) / FPS)
            per_sec.setdefault(sec, []).append(
                (float(d.mean()), float((d > 8).mean() * 100)))
        prev = cur; idx += 1
    proc.wait(); print(f"frames={idx} fps={FPS} dur={idx/FPS:.2f}s")
    print("sec  MAD   %changed>8   min-frame-MAD")
    rows = []
    for sec in sorted(per_sec):
        v = per_sec[sec]
        mad = float(np.mean([x[0] for x in v]))
        pct = float(np.mean([x[1] for x in v]))
        mn = float(min(x[0] for x in v)); rows.append((sec, mad, pct, mn))
        print(f"{sec:3d}  {mad:5.2f}  {pct:6.2f}      {mn:5.2f}")
    worst = min(rows, key=lambda r: r[1])
    print(f"quietest second: {worst[0]} MAD={worst[1]:.2f} "
          f"({'PASS' if worst[1] >= 1.2 else 'FAIL'} vs 1.2 floor); "
          f"mean MAD={np.mean([r[1] for r in rows]):.2f}; "
          f"seconds below 1.2: {[r[0] for r in rows if r[1] < 1.2]}")
    return rows

def deliverables():
    src = os.path.join(HERE, "out", "silent-full.mp4")
    dest = os.path.expanduser("~/workspace/geetatalks/deliverables")
    os.makedirs(dest, exist_ok=True)
    poster = os.path.join(dest, "poster-full.jpg")
    frame_at(38.6, caption=False).save(poster, quality=92)
    print("poster", poster)
    tmp = os.path.join(HERE, "out", "csfull"); os.makedirs(tmp, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src,
                    "-vf", "fps=1/2,scale=270:480", os.path.join(tmp, "f%02d.jpg")],
                   check=True)
    files = sorted(f for f in os.listdir(tmp) if f.endswith(".jpg"))[:25]
    cols, tw, th, lab = 5, 270, 480, 30
    rows = math.ceil(len(files) / cols)
    cs = Image.new("RGB", (cols * tw, rows * (th + lab)), (20, 14, 10))
    d = ImageDraw.Draw(cs); fnt = font("NotoSerif-SemiBold.ttf", 21)
    for i, fn in enumerate(files):
        im = Image.open(os.path.join(tmp, fn)).resize((tw, th))
        x, y = (i % cols) * tw, (i // cols) * (th + lab)
        cs.paste(im, (x, y + lab))
        d.text((x + 10, y + 4), f"{i*2}.0-{i*2+2}.0s", font=fnt,
               fill=(243, 226, 191))
    out = os.path.join(dest, "contact-sheet-full.jpg")
    cs.save(out, quality=90); print("contact sheet", out, len(files), "frames")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--qa", action="store_true")
    ap.add_argument("--deliverables", action="store_true")
    args = ap.parse_args()
    if args.stills: stills()
    elif args.qa: qa(os.path.join(HERE, "out", "silent-full.mp4"))
    elif args.deliverables: deliverables()
    else: render_full()

if __name__ == "__main__":
    main()
