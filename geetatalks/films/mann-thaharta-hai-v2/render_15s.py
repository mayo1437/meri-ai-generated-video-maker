#!/usr/bin/env python3
"""GeetaTalks v2 — 15-SECOND PROOF FILM (shadow puppetry, silent).

Reuses the jointed-puppet rig / scenery / tonemap from render_v2.py and
re-directs it as a tight 3-beat cut (see timeline-15s.json, all timings
editable there for retiming to the continuous narration):

  0.0-4.7   Arjun kneeling in rain/wind, bow trembling, lamp guttering,
            lightning backlight, camera push-in.        Caption 1
  4.7-8.8   Pillar wipe. Krishna walks in, rain dies, diyas flare, light
            floods, shloka plaque paints in, bansuri raise begins;
            Arjun watches from the frame edge.          Caption 3
  8.8-15.0  Krishna plays the bansuri (ripple rings, petals, glow pulse,
            mor-pankh sway, uttariya flow); Arjun stands/steadies
            9-11.5s, then warm sunrise-glow hold with birds/shimmer/
            breathing to 15s.                           Caption 4

Polish vs the 48s cut: easing blended with linear so nothing ever hits
zero velocity (no held/static figure, camera always drifting), ember /
petal / spiral-mote particles, warm radial glow, lightning + lamp-flare
light beats.

Usage:
  python3 render_15s.py --stills       # key frames + contact sheet -> stills15/
  python3 render_15s.py                # full silent render -> out/silent-15s.mp4
  python3 render_15s.py --qa           # per-second motion stats on the mp4
  python3 render_15s.py --deliverables # poster + contact sheet from the mp4
"""
import argparse, json, math, os, subprocess, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render_v2 as rv
from render_v2 import (W, H, Ctx, Puppet, clamp, lerp, ease, easeio, hash1,
                       noise1, add, sub, mul, norm, lerp2, cloud, wave_strip,
                       ground_strip, rock, sun_disc, diya, rain_wind, motes,
                       bird, bansuri, bansuri_grips, bow_piece, tonemap,
                       draw_frame, font, wrap,
                       INK, GOLD, OCHRE, VERM, FLAME, MALA, JADE, INDIGO, DEEP,
                       TEAL, CREAM, HOLE, BROWN, RAW)

TL = json.load(open(os.path.join(HERE, "timeline-15s.json")))
FPS = int(TL["fps"]); TOTAL = float(TL["total_duration"])
TRANS = float(TL.get("transition", 0.55))
BEATS = TL["beats"]; CAPS = TL["captions"]; SH = TL["shloka"]
ARJUN_R = Puppet("arjun", 1)      # faces right (storm beat)
ARJUN_L = Puppet("arjun", -1)     # faces left, toward Krishna (beats 2-3)
KRISHNA = Puppet("krishna", 1)

F_CAP = font("NotoSerif-SemiBold.ttf", 41)
F_DEV_S = font("NotoSerifDevanagari-SemiBold.ttf", 36)

def bease(u):
    """Ease that never reaches zero velocity: 22% linear + 78% ease-in-out."""
    u = clamp(u); return 0.22 * u + 0.78 * easeio(u)

def pulse(t, at, width=0.09):
    return math.exp(-((t - at) / width) ** 2)

# ---------- extra particles / glow (new for the 15s cut) ----------
def embers(c, t, origins, n=22, strength=1.0, layer=1.1):
    """Sparks rising + curling from lamp flames."""
    for i in range(n):
        ox, oy = origins[i % len(origins)]
        life = (t * (0.35 + hash1(i * 3.1) * 0.4) + hash1(i * 7.7)) % 1.0
        x = ox + math.sin(life * 9 + i * 2.3) * 46 * life + (hash1(i) - 0.5) * 60
        y = oy - life * 430
        r = (5.5 - life * 3.2) * strength
        if r <= 0.6: continue
        a = int(235 * (1 - life) * min(1.0, strength + 0.3))
        c.circ((x, y), r, (250, 190, 80) if i % 3 else FLAME, a, layer)
        c.circ((x - 3, y + 16), r * 0.55, OCHRE, int(a * 0.5), layer)  # trail dab

def petals(c, t, n=16, layer=1.08):
    """Marigold petals drifting down on the breeze."""
    for i in range(n):
        sp = 95 + hash1(i * 4.3) * 80
        y = ((hash1(i * 6.9) * (H + 300) + t * sp) % (H + 300)) - 150
        x = 60 + hash1(i * 3.3) * (W - 120) + math.sin(t * 1.4 + i * 2.1) * 58
        s = 11 + hash1(i * 1.7) * 9
        c.ell((x, y), s, s * 0.55, FLAME if i % 2 else OCHRE, 225, layer)
        c.ell((x, y), s * 0.5, s * 0.28, GOLD, 225, layer)

def spiral_motes(c, t, center, n=20, layer=1.06):
    """Motes orbiting Krishna as the bansuri plays."""
    for i in range(n):
        a = t * (0.55 + hash1(i) * 0.5) + i * 2.4
        r = 190 + hash1(i * 3.7) * 300 + math.sin(t * 1.3 + i) * 36
        x = center[0] + math.cos(a) * r
        y = center[1] + math.sin(a) * r * 0.82 - (t * 14 + i * 37) % 90
        c.circ((x, y), 3.5 + hash1(i * 1.3) * 5.5, (250, 224, 150), 205, layer)

def ripple_rings(c, t, center, layer=1.04):
    """Carved sound-rings expanding from the bansuri tip."""
    for k in range(4):
        u = (t * 0.42 + k * 0.25) % 1.0
        r = 46 + u * 365
        a = int(128 * (1 - u) ** 1.4)
        if a < 8: continue
        x, y = c.P(center[0], center[1], layer); rr = c.S(r, layer)
        c.d.ellipse([x - rr, y - rr * 0.86, x + rr, y + rr * 0.86],
                    outline=HOLE + (a,), width=max(2, int(c.S(6 * (1 - u) + 2, layer))))

# warm radial glow field (post-tonemap screen-ish add)
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
GLOW = np.exp(-(((_xx - 470) / 620.0) ** 2 + ((_yy - 830) / 760.0) ** 2)).astype(np.float32)
def add_glow(img, strength):
    if strength <= 0.003: return img
    arr = np.asarray(img).astype(np.float32)
    warm = np.array([255.0, 186.0, 92.0], dtype=np.float32)
    arr += (GLOW * strength)[:, :, None] * (warm - arr) * 0.55
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

# ---------- beat 1: storm ----------
def storm15(c, t, u):
    flash = 0.42 * pulse(t, 1.7, 0.07) + 0.30 * pulse(t, 3.55, 0.08) \
          + 0.18 * pulse(t, 1.86, 0.05)
    gust = noise1(t * 0.9, 4.0)
    lamp = 0.40 * (0.82 + 0.34 * noise1(t * 5.5, 8)) + flash
    cloud(c, 320 - ((t * 52) % 1500) + 260, 300, 1.3, (44, 62, 84), 0.45)
    cloud(c, 780 - ((t * 36) % 1500) + 260, 480, 1.05, (54, 74, 96), 0.5)
    if flash > 0.03:  # lightning washes the cloud layer pale
        cloud(c, 540, 360, 1.5, (196, 210, 224), 0.52, int(200 * min(1, flash * 2.2)))
    wave_strip(c, 960, 320, DEEP, -t * 150, 32, 0.62, 232, 170)
    wave_strip(c, 1150, 360, INDIGO, t * 225, 40, 0.78, 236, 150)
    rock(c, 555, 1372, 670, 550)
    trem = lerp(1.9, 1.25, bease(u))
    breath = math.sin(t * 2 * math.pi / 3.2) * 2.6
    hip = (505 + math.sin(t * 1.1) * 5, 1146 + breath)
    grip = (758 + math.sin(t * 31) * 8 * trem, 1002 + math.cos(t * 27) * 7 * trem)
    ARJUN_R.draw(c, hip, torso=15 + gust * 7 + breath * 0.6,
                 head=lerp(30, 19, bease(u)) + math.sin(t * 2.2) * 2.5,
                 thigh_n=76, shin_n=-94, thigh_f=-52, shin_f=118,
                 hand_n=grip, hand_f=(424, 1254 + math.sin(t * 2.6) * 9),
                 scale=0.97, t=t, tremor=trem,
                 uttariya=0.75 + 0.35 * math.sin(t * 3.1))
    bow_piece(c, grip, 7 + math.sin(t * 29) * 3.0 * trem, 0.98)
    c.circ(grip, 23, ARJUN_R.skin, 244, 1.03, True); c.rivet(grip, 1.03)
    wave_strip(c, 1425, 570, (16, 44, 72), -t * 320, 46, 1.14, 240, 190)
    for i in range(22):  # spray foam dabs on the foreground crest
        x = (hash1(i * 3.3) * (W + 300) - t * (200 + hash1(i) * 220)) % (W + 300) - 150
        y = 1400 + hash1(i * 7.1) * 260 + math.sin(t * 3.4 + i) * 16
        c.circ((x, y), 6 + hash1(i * 2) * 12, HOLE, 225, 1.15)
    # guttering lamp, foreground left; a second, nearly drowned, right
    diya(c, (308, 1352), 0.86, flame=1.75, t=t, layer=1.06)
    diya(c, (826, 1408), 0.6, flame=2.1, t=t + 1.3, layer=1.06)
    embers(c, t, [(308, 1280)], n=12, strength=0.8)
    rain_wind(c, t, 1.38)
    return lamp, {"glow": 0.05 + flash * 0.35}

# ---------- shared warm set for beats 2-3 ----------
def warm_set(c, t, rain_k=0.0):
    sun_disc(c, (465, 752), 302, t * 8, layer=0.5)
    cloud(c, 185 + math.sin(t * 0.4) * 26, 415, 0.8, (236, 190, 110), 0.55, 210)
    cloud(c, 905 - math.sin(t * 0.33) * 24, 372, 0.72, (236, 190, 110), 0.55, 210)
    ground_strip(c, 1585, MALA, 0.95)
    wave_strip(c, 1458, 195, JADE, t * 58, 21, 0.9, 220, 170)
    motes(c, t, 38, 64, 0.92)
    if rain_k > 0.02:
        rain_wind(c, t, rain_k)

def arjun_edge(c, t, stand_k, trem):
    """Arjun at the right frame edge: kneeling -> standing/steadying."""
    breath = math.sin(t * 2 * math.pi / 4.0) * 2.4
    hip = (856, lerp(1206, 1078, stand_k) + breath)
    grip = (lerp(700, 742, stand_k) + math.sin(t * 27) * 6 * trem,
            lerp(1096, 1178, stand_k) + math.cos(t * 23) * 5 * trem)
    ARJUN_L.draw(c, hip, torso=lerp(13, 3, stand_k) + breath * 0.5,
                 head=lerp(22, -7, stand_k) + math.sin(t * 1.6) * 2,
                 thigh_n=lerp(74, 10, stand_k), shin_n=lerp(-92, -8, stand_k),
                 thigh_f=lerp(-50, -13, stand_k), shin_f=lerp(114, 11, stand_k),
                 hand_n=grip,
                 hand_f=(958, lerp(1308, 1212, stand_k) + math.sin(t * 1.5) * 6),
                 scale=0.8, t=t, tremor=trem,
                 uttariya=lerp(0.55, 0.85, stand_k), layer=0.96)
    bow_piece(c, grip, lerp(-16, -4, stand_k) + math.sin(t * 25) * 2.2 * trem,
              0.8, layer=0.97)
    c.circ(grip, 20, ARJUN_L.skin, 244, 0.98, True); c.rivet(grip, 0.98)

DIYA_L, DIYA_R = (212, 1468), (884, 1468)

# ---------- beat 2: Krishna walks in ----------
def arrival(c, t, u):
    lt = t - BEATS[1]["start"]
    warm_set(c, t, rain_k=max(0.0, 0.75 * (1 - lt / 2.4)))
    arjun_edge(c, t, stand_k=0.12 * bease(u), trem=lerp(1.5, 0.8, bease(u)))
    sway = math.sin(t * 2.1) * 9 + math.sin(t * 3.7) * 3.5
    walk = bease(clamp(lt / 2.6))                      # arrives ~7.3s
    x = lerp(-150, 405, walk)
    ph = t * 7.6
    moving = clamp(1 - max(0.0, lt - 2.6) / 0.8)       # steps settle, sway stays
    bob = abs(math.sin(ph)) * 18 * moving
    hip = (x, 1118 - bob + math.sin(t * 1.75) * 3.5)
    hn = (x + 120 + math.sin(ph) * 90 * moving, 1236 + math.cos(ph) * 22 * moving)
    hf = (x - 106 - math.sin(ph) * 90 * moving, 1246 - math.cos(ph) * 22 * moving)
    bless = bease(clamp((lt - 2.65) / 0.9))            # hands rise in blessing
    hn = lerp2(hn, (x + 168, 1002 + math.sin(t * 1.75) * 7), bless)
    hf = lerp2(hf, (x + 104, 1062 + math.cos(t * 1.6) * 7), bless)
    raise_k = bease(clamp((lt - 3.15) / 0.95))         # bansuri raise begins
    mouth = (x + 54, 760 + math.sin(t * 1.75) * 3.5)
    ang = lerp(58, 30, raise_k)
    g_n, g_f = bansuri_grips(mouth, ang)
    hn = lerp2(hn, g_n, raise_k); hf = lerp2(hf, g_f, raise_k)
    KRISHNA.draw(c, hip, torso=5 + math.sin(ph) * 2.6 * moving + math.sin(t * 1.75) * 1.6,
                 head=-5 + math.sin(t * 1.3) * 2.5,
                 thigh_n=28 * math.sin(ph) * moving + 5,
                 shin_n=-21 * max(0, math.sin(ph + 0.7)) * moving - 4,
                 thigh_f=28 * math.sin(ph + math.pi) * moving - 5,
                 shin_f=-21 * max(0, math.sin(ph + math.pi + 0.7)) * moving - 4,
                 hand_n=hn, hand_f=hf, scale=1.0, t=t, tremor=0.55,
                 uttariya=0.95, feather_sway=sway + math.sin(ph) * 7 * moving)
    if raise_k > 0.02:
        bansuri(c, mouth, ang, 1.0)
        c.circ(hn, 23, KRISHNA.skin, 246, 1.04, True)
        c.circ(hf, 22, KRISHNA.skin, 246, 1.04, True)
    # diyas flare up one after the other as he passes; light floods
    flare = 0.55 * pulse(t, 6.0, 0.34) + 0.55 * pulse(t, 7.3, 0.34)
    lamp = lerp(0.50, 1.30, bease(clamp(lt / 3.9))) + flare * 0.35
    s_l = 0.45 + 0.62 * bease(clamp((lt - 1.2) / 1.4))
    s_r = 0.40 + 0.62 * bease(clamp((lt - 2.7) / 1.4))
    diya(c, DIYA_L, s_l, flame=lerp(1.6, 0.6, bease(clamp(lt / 3.9))), t=t, layer=1.06)
    diya(c, DIYA_R, s_r, flame=lerp(1.8, 0.6, bease(clamp(lt / 3.9))), t=t + 2.0, layer=1.06)
    embers(c, t, [(DIYA_L[0], DIYA_L[1] - 90), (DIYA_R[0], DIYA_R[1] - 90)],
           n=26, strength=0.6 + 0.7 * bease(clamp(lt / 3.9)))
    petals(c, t, n=int(4 + 12 * bease(u)))
    return lamp, {"glow": 0.10 + 0.30 * bease(clamp(lt / 3.9)) + flare * 0.22}

# ---------- beat 3: bansuri ----------
def bansuri_beat(c, t, u):
    lt = t - BEATS[2]["start"]
    warm_set(c, t)
    stand = bease(clamp((lt - 0.2) / 2.5))  # stands ~9-11.5s
    arjun_edge(c, t, stand_k=lerp(0.12, 1.0, stand), trem=lerp(0.8, 0.22, stand))
    sway = math.sin(t * 2.1) * 10 + math.sin(t * 3.7) * 4
    raise_k = bease(clamp(lt / 0.9))                   # raise completes ~9.7s
    play = bease(clamp((lt - 0.45) / 0.8))
    hip = (405, 1118 + math.sin(t * 1.75) * 3.5)
    mouth = (459, 760 + math.sin(t * 1.75) * 3.5)
    ang = lerp(30, 16, raise_k) + math.sin(t * 1.75) * 2.0 * raise_k \
        + math.sin(t * 3.4) * 1.1 * play
    g_n, g_f = bansuri_grips(mouth, ang)
    hn, hf = g_n, g_f  # hands already on the bansuri from beat 2
    KRISHNA.draw(c, hip, torso=3 + math.sin(t * 1.75) * 2.8,
                 head=-7 + math.sin(t * 1.75 + 0.6) * 3.4,
                 thigh_n=9 + math.sin(t * 3.5) * 2.2 * play, shin_n=-7,
                 thigh_f=-13, shin_f=10 + math.sin(t * 3.5 + 1) * 2 * play,
                 hand_n=hn, hand_f=hf, scale=1.0, t=t, tremor=0.4,
                 uttariya=1.05, feather_sway=sway)
    bansuri(c, mouth, ang, 1.0)
    c.circ(hn, 23, KRISHNA.skin, 246, 1.04, True)
    c.circ(hf, 22, KRISHNA.skin, 246, 1.04, True)
    if play > 0.02:
        tip = add(mouth, mul((math.cos(math.radians(ang)),
                              math.sin(math.radians(ang))), 330))
        ripple_rings(c, t, tip)
        spiral_motes(c, t, (465, 830), n=22)
    for i in range(4):                                 # birds cross, wings flap
        bx = ((t * (74 + i * 19) + i * 360) % (W + 440)) - 220
        by = 356 + i * 82 + math.sin(t * 1.8 + i * 2) * 24
        bird(c, (bx, by), 1.05 + hash1(i) * 0.4, t * 9 + i * 2.4, 0.72)
    diya(c, DIYA_L, 1.07, flame=0.45, t=t, layer=1.06)
    diya(c, DIYA_R, 1.02, flame=0.45, t=t + 2.0, layer=1.06)
    embers(c, t, [(DIYA_L[0], DIYA_L[1] - 110), (DIYA_R[0], DIYA_R[1] - 110)],
           n=26, strength=1.0)
    petals(c, t, n=16)
    for i in range(30):  # sunrise shimmer: carved holes drifting on the ground
        x = (hash1(i * 3.9) * (W + 240) + t * (46 + hash1(i) * 78)) % (W + 240) - 120
        y = 1490 + hash1(i * 6.3) * 300 + math.sin(t * 2.6 + i * 1.8) * 8
        c.ell((x, y), 15 + hash1(i * 2) * 22, 5.0, HOLE, 150, 1.0)
    rise = bease(clamp(lt / 3.4))                      # warm sunrise glow builds
    lamp = lerp(1.30, 1.50, rise) + 0.06 * math.sin(t * 2.2) + 0.05 * play * math.sin(t * 3.4)
    return lamp, {"glow": lerp(0.36, 0.52, rise) + 0.09 * math.sin(t * 2.2) + 0.07 * play}

SCENES = {"storm": storm15, "arrival": arrival, "bansuri": bansuri_beat}
CAM = {"storm":   ((540, 985, 1.00), (548, 1015, 1.27)),   # push-in
       "arrival": ((540, 960, 1.13), (528, 950, 1.04)),    # pull back, reveal
       "bansuri": ((528, 950, 1.04), (532, 922, 1.145))}    # push toward Krishna

def render_beat(beat, t):
    dur = beat["end"] - beat["start"]
    u = clamp((t - beat["start"]) / dur)
    a, b = CAM[beat["scene"]]; k = bease(u)
    cam = (lerp(a[0], b[0], k) + math.sin(t * 0.7) * 6,      # handheld drift:
           lerp(a[1], b[1], k) + math.cos(t * 0.58) * 5,     # camera never
           lerp(a[2], b[2], k) + math.sin(t * 0.9) * 0.006)  # fully rests
    c = Ctx(cam)
    lamp, extra = SCENES[beat["scene"]](c, t, u)
    return c.img, lamp, extra

# ---------- shloka plaque + captions ----------
def _dev_font_for(text, max_w, start=60):
    d = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    size = start
    while size > 30:
        f = font("NotoSerifDevanagari-SemiBold.ttf", size)
        if d.textlength(text, font=f) <= max_w: return f
        size -= 2
    return font("NotoSerifDevanagari-SemiBold.ttf", 30)

F_DEV = _dev_font_for(SH["line"], 856)

def draw_plaque(img, t):
    p0, p1 = float(SH["paint_start"]), float(SH["paint_end"])
    if t < p0 - 0.45: return img
    bg_k = ease(clamp((t - (p0 - 0.45)) / 0.45))       # plaque presses on
    reveal = clamp((t - p0) / (p1 - p0))
    reveal = reveal * (0.85 + 0.15 * ease(reveal))     # paint edge keeps moving
    x0, y0, x1, y1 = 72, 104, W - 72, 298
    slide = int(26 * (1 - bg_k))
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([x0, y0 - slide, x1, y1 - slide], 22,
                        fill=(30, 17, 11, int(238 * bg_k)),
                        outline=(201, 138, 38, int(255 * bg_k)), width=3)
    if bg_k > 0.6:
        d.text((W / 2, y0 + 18 - slide), SH["header"], font=F_DEV_S,
               fill=(220, 178, 96), anchor="ma")
    if reveal <= 0: return img
    line = SH["line"]; ty = y0 + 92 - slide
    tw = d.textlength(line, font=F_DEV); tx = (W - tw) / 2
    layer = Image.new("RGBA", (W, 120), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    ld.text((tx, 16), line, font=F_DEV, fill=(255, 205, 110, 255))
    glow = layer.filter(ImageFilter.GaussianBlur(6))
    comp = Image.alpha_composite(glow, layer)
    mask = Image.new("L", (W, 120), 0); md = ImageDraw.Draw(mask)
    edge = tx + tw * reveal; md.rectangle([0, 0, edge, 120], fill=255)
    img.paste(comp, (0, ty - 16), ImageChops.multiply(comp.split()[3], mask))
    d = ImageDraw.Draw(img, "RGBA")
    if reveal < 1:                                     # carved dabs at the edge
        for m in range(8):
            yy = ty + 8 + m * 11; xx = edge + math.sin(m * 2.4 + t * 9) * 10
            d.ellipse([xx - 6, yy - 6, xx + 6, yy + 6], fill=(246, 205, 92, 255))
    return img

def draw_caption15(img, t):
    for cap in CAPS:
        if cap["start"] - 0.02 <= t <= cap["end"]:
            txt = wrap(cap["text"], F_CAP, 830)
            in_k = ease(clamp((t - cap["start"]) / 0.24))
            out_k = ease(clamp((cap["end"] - t) / 0.18))
            alpha = int(242 * min(in_k, out_k)) if t > cap["start"] else 0
            if alpha < 8: return img
            slide = int(20 * (1 - in_k))
            bh = 60 + len(txt) * 54; y1 = H - 188 + slide; y0 = y1 - bh
            d = ImageDraw.Draw(img, "RGBA")
            d.rounded_rectangle([72, y0, W - 72, y1], 18,
                                fill=(34, 19, 13, alpha),
                                outline=(201, 138, 38, min(255, alpha + 13)), width=3)
            d.rounded_rectangle([96, y0 + 24, 152, y0 + 80], 8,
                                fill=(184, 33, 26, alpha))
            d.text((124, y0 + 52), "गी", font=F_DEV_S, fill=(243, 226, 191),
                   anchor="mm")
            ty = y0 + (bh - len(txt) * 54) / 2 + 8
            for ln in txt:
                d.text(((W + 56) / 2, ty), ln, font=F_CAP,
                       fill=(243, 226, 191), anchor="ma"); ty += 54
            break
    return img

def frame_at(t, caption=True):
    t = clamp(t, 0, TOTAL - 1e-4)
    idx = next(i for i, b in enumerate(BEATS) if b["start"] <= t < b["end"]
               or i == len(BEATS) - 1)
    beat = BEATS[idx]
    overlay, lamp, extra = render_beat(beat, t)
    pillar_x = None
    if idx == 1 and t - beat["start"] < TRANS:         # lacquer pillar wipe in
        poverlay, plamp, _ = render_beat(BEATS[0], t)  # storm keeps moving
        k = bease((t - beat["start"]) / TRANS)
        edge = int(lerp(-140, W + 140, k)); pillar_x = edge
        arr = np.asarray(overlay).copy(); parr = np.asarray(poverlay)
        if edge > 0: arr[:, :min(edge, W)] = parr[:, :min(edge, W)]
        overlay = Image.fromarray(arr)
        lamp = lerp(plamp, lamp, k) * (1 - 0.20 * math.sin(k * math.pi))
    img = tonemap(overlay, lamp, t)
    img = add_glow(img, extra.get("glow", 0.0))
    img = draw_plaque(img, t)
    if caption: img = draw_caption15(img, t)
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
           "-crf", "17", "-preset", "medium", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    t0 = time.time()
    for i, img in enumerate(frames_iter):
        proc.stdin.write(np.asarray(img).tobytes())
        if i % 60 == 0: print(f"{label} {i}/{total_frames} {time.time()-t0:.0f}s", flush=True)
    proc.stdin.close(); proc.wait()
    print(f"{label} done {out} in {time.time()-t0:.0f}s rc={proc.returncode}")
    return time.time() - t0

def render_chunk(ab):
    a, b = ab; out = os.path.join(HERE, "out", f"part15-{a}.mp4")
    encode((frame_at(i / FPS) for i in range(a, b)), out, b - a, f"chunk{a}")
    return out

def render_full():
    n = int(TOTAL * FPS); out = os.path.join(HERE, "out", "silent-15s.mp4")
    workers = 3
    bounds = [(round(i * n / workers), round((i + 1) * n / workers))
              for i in range(workers)]
    import multiprocessing as mp
    t0 = time.time()
    with mp.Pool(workers) as pool:
        parts = pool.map(render_chunk, bounds)
    lst = os.path.join(HERE, "out", "parts15.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", "-movflags", "+faststart", out],
                   check=True, stderr=subprocess.DEVNULL)
    for p in parts: os.remove(p)
    os.remove(lst)
    print(f"render done {out} {n} frames @{FPS}fps in {time.time()-t0:.0f}s")

def stills():
    out_dir = os.path.join(HERE, "stills15"); os.makedirs(out_dir, exist_ok=True)
    times = [("t0.8-storm", 0.8), ("t3.4-storm", 3.4), ("t4.5-storm", 4.5),
             ("t5.0-wipe", 5.0), ("t6.2-walk", 6.2), ("t7.6-plaque", 7.6),
             ("t8.6-raise", 8.6), ("t10.2-play", 10.2),
             ("t12.6-hold", 12.6), ("t14.6-hold", 14.6)]
    sheet = []
    for name, t in times:
        img = frame_at(t); img.save(os.path.join(out_dir, name + ".jpg"), quality=90)
        sheet.append((name, img)); print(name, t)
    cols, rows, tw, th = 5, 2, 360, 640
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
            d = np.abs(cur - prev)
            sec = int((idx - 1) / FPS)
            per_sec.setdefault(sec, []).append(
                (float(d.mean()), float((d > 8).mean() * 100)))
        prev = cur; idx += 1
    proc.wait(); print(f"frames={idx} fps={FPS} dur={idx/FPS:.2f}s")
    print("sec  MAD   %changed>8   min-frame-MAD")
    rows = []
    for sec in sorted(per_sec):
        v = per_sec[sec]
        mad = float(np.mean([x[0] for x in v])); pct = float(np.mean([x[1] for x in v]))
        mn = float(min(x[0] for x in v)); rows.append((sec, mad, pct, mn))
        print(f"{sec:3d}  {mad:5.2f}  {pct:6.2f}      {mn:5.2f}")
    worst = min(rows, key=lambda r: r[1])
    print(f"quietest second: {worst[0]} MAD={worst[1]:.2f} "
          f"({'PASS' if worst[1] >= 1.2 else 'FAIL'} vs 1.2 floor); "
          f"mean MAD={np.mean([r[1] for r in rows]):.2f}")
    return rows

def deliverables():
    src = os.path.join(HERE, "out", "silent-15s.mp4")
    dest = os.path.abspath(os.path.join(HERE, "..", "..", "..", "deliverables"))
    os.makedirs(dest, exist_ok=True)
    poster = os.path.join(dest, "poster-15s.jpg")
    frame_at(12.6, caption=False).save(poster, quality=92)
    print("poster", poster)
    # contact sheet: one frame per second, extracted from the final mp4
    tmp = os.path.join(HERE, "out", "cs15"); os.makedirs(tmp, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src,
                    "-vf", "fps=1,scale=360:640", os.path.join(tmp, "f%02d.jpg")],
                   check=True)
    files = sorted(f for f in os.listdir(tmp) if f.endswith(".jpg"))[:15]
    cols, rows, tw, th, lab = 5, 3, 360, 640, 34
    cs = Image.new("RGB", (cols * tw, rows * (th + lab)), (20, 14, 10))
    d = ImageDraw.Draw(cs); fnt = font("NotoSerif-SemiBold.ttf", 24)
    for i, fn in enumerate(files):
        im = Image.open(os.path.join(tmp, fn)).resize((tw, th))
        x, y = (i % cols) * tw, (i // cols) * (th + lab)
        cs.paste(im, (x, y + lab))
        d.text((x + 12, y + 5), f"{i}.0-{i+1}.0s", font=fnt, fill=(243, 226, 191))
    out = os.path.join(dest, "contact-sheet-15s.jpg")
    cs.save(out, quality=90); print("contact sheet", out, len(files), "frames")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--qa", action="store_true")
    ap.add_argument("--deliverables", action="store_true")
    args = ap.parse_args()
    if args.stills: stills()
    elif args.qa: qa(os.path.join(HERE, "out", "silent-15s.mp4"))
    elif args.deliverables: deliverables()
    else: render_full()

if __name__ == "__main__":
    main()
