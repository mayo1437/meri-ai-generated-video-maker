"""Value-planned plates for 'Mann Thaharta Hai' (Geeta 6.35 sample).

Each plate is a list of shape Regions (back to front) rendered by
geetatalks/engine/impasto.py. Plate size 1440x2560; camera crops 9:16
windows inside it. Silhouettes are unions of tapered shapes (no faces).
"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'engine'))
from impasto import (Region, render_plate, hexc, mix, shade, knife,
                     stroke_path, dab_ring, vertical_gradient_palette)

PW, PH = 1440, 2560


def poly(pts):
    return lambda d: d.polygon(pts, fill=255)


def ellipse(box):
    return lambda d: d.ellipse(box, fill=255)


def union(*fns):
    def f(d):
        for fn in fns:
            fn(d)
    return f


def thick_line(pts, w):
    def f(d):
        d.line(pts, fill=255, width=int(w), joint='curve')
        for (x, y) in pts:
            d.ellipse([x-w/2, y-w/2, x+w/2, y+w/2], fill=255)
    return f


def sine_band(y0, amp, thick, phase=0.0, wl=520.0, x0=-60, x1=PW+60):
    top = [(x, y0 + amp * math.sin(x / wl * 2 * math.pi + phase))
           for x in range(x0, x1 + 1, 40)]
    bot = [(x, y + thick) for (x, y) in reversed(top)]
    return poly(top + bot)


def grad(stops):
    return vertical_gradient_palette(stops)


# ---------------------------------------------------------------- silhouettes

def warrior_mask(cx, gy, h):
    """Kneeling warrior, profile facing right, head bowed forward, one knee
    up, one knee down, front hand resting on the planted bow."""
    def P(u, v):
        return (cx + u * h, gy - (1 - v) * h)
    head = ellipse([P(0.01, 0.01)[0], P(0, 0.01)[1],
                    P(0.19, 0.185)[0], P(0, 0.185)[1]])
    bun = ellipse([P(-0.02, 0.015)[0], P(0, 0.015)[1],
                   P(0.055, 0.09)[0], P(0, 0.09)[1]])
    torso = poly([P(-0.03, 0.155), P(0.15, 0.20), P(0.135, 0.42),
                  P(0.06, 0.55), P(-0.13, 0.54), P(-0.115, 0.34)])
    sash = poly([P(-0.135, 0.50), P(0.09, 0.50), P(0.155, 0.67),
                 P(-0.01, 0.71), P(-0.16, 0.62)])
    arm_front = thick_line([P(0.085, 0.235), P(0.22, 0.45), P(0.335, 0.63)], h*0.088)
    arm_back = thick_line([P(-0.03, 0.25), P(-0.145, 0.47), P(-0.06, 0.67)], h*0.082)
    thigh_front = thick_line([P(0.0, 0.57), P(0.32, 0.68)], h*0.135)
    shin_front = thick_line([P(0.32, 0.68), P(0.325, 0.94)], h*0.10)
    foot_front = thick_line([P(0.325, 0.965), P(0.46, 0.965)], h*0.05)
    thigh_back = thick_line([P(-0.09, 0.56), P(-0.21, 0.915)], h*0.135)
    shin_back = thick_line([P(-0.21, 0.945), P(-0.47, 0.955)], h*0.09)
    return union(head, bun, torso, sash, arm_front, arm_back,
                 thigh_front, shin_front, foot_front, thigh_back, shin_back)


def bow_mask(cx, gy, h):
    """Tall bow planted beside the warrior, belly curving away from him."""
    top = (cx + 0.36*h, gy - 1.34*h)
    bot = (cx + 0.40*h, gy - 0.01*h)
    arc = []
    for i in range(25):
        t = i / 24
        x = top[0] + (bot[0]-top[0]) * t + math.sin(t*math.pi) * 0.20*h
        y = top[1] + (bot[1]-top[1]) * t
        arc.append((x, y))
    return thick_line(arc, h*0.034)


def krishna_mask(cx, gy, h):
    """Standing figure from back/three-quarter: distinct head+bun, narrower
    torso, bent arms raised to a bansuri held diagonally, flowing dhoti.
    Mor-pankh, halo and bansuri colour painted separately. No face."""
    def P(u, v):
        return (cx + u * h, gy - (1 - v) * h)
    head = ellipse([P(-0.08, 0.02)[0], P(0, 0.02)[1],
                    P(0.08, 0.175)[0], P(0, 0.175)[1]])
    bun = ellipse([P(-0.05, -0.02)[0], P(0, -0.02)[1],
                   P(0.05, 0.06)[0], P(0, 0.06)[1]])
    neck = poly([P(-0.035, 0.14), P(0.035, 0.14), P(0.045, 0.20), P(-0.045, 0.20)])
    torso = poly([P(-0.175, 0.19), P(0.175, 0.19), P(0.115, 0.43),
                  P(-0.088, 0.43)])
    drape = poly([P(-0.095, 0.41), P(0.095, 0.41), P(0.175, 0.85),
                  P(0.115, 0.96), P(0.015, 0.89), P(-0.07, 0.97),
                  P(-0.17, 0.87)])
    sash_tail = poly([P(-0.085, 0.43), P(-0.015, 0.43), P(-0.145, 0.78),
                      P(-0.22, 0.71)])
    arm_r = thick_line([P(0.155, 0.22), P(0.26, 0.40), P(0.12, 0.50)], h*0.102)
    arm_l = thick_line([P(-0.155, 0.22), P(-0.24, 0.43), P(-0.205, 0.65)], h*0.102)
    leg_r = thick_line([P(0.055, 0.87), P(0.085, 0.99)], h*0.09)
    leg_l = thick_line([P(-0.06, 0.87), P(-0.10, 0.99)], h*0.09)
    return union(head, bun, neck, torso, drape, sash_tail, arm_r, arm_l,
                 leg_r, leg_l)

def diya_mask(cx, cy, w):
    """Clay lamp bowl (cy = rim line)."""
    bowl = []
    for i in range(25):
        t = i / 24
        ang = math.pi * t
        bowl.append((cx - w/2 * math.cos(ang), cy + w*0.30 * math.sin(ang)))
    rim = [(cx + w/2, cy - w*0.035), (cx - w/2, cy - w*0.035)]
    foot = poly([(cx-w*0.20, cy+w*0.30), (cx+w*0.20, cy+w*0.30),
                 (cx+w*0.26, cy+w*0.38), (cx-w*0.26, cy+w*0.38)])
    return union(poly(bowl + rim), foot)


# ---------------------------------------------------------------- plates
def sea_plate(mode):
    """Opening storm / closing sunrise: SAME composition (echo), palette
    and sea state change. mode: 'storm' | 'sunrise'."""
    storm = mode == 'storm'
    horizon = 1180
    if storm:
        sky = grad([(0, '#232c3d'), (0.28, '#3d4c63'), (0.46, '#67788c')])
        sea_cols = ['#33455c', '#30435a', '#3a5068', '#2c3f55', '#3d546e', '#273a50']
        foam = '#93a9bd'
        rock_c = ['#232a36', '#2e3745', '#1b212c']
        fig = ['#141a24', '#1a2230']
    else:
        sky = grad([(0, '#7fa8c9'), (0.22, '#c9b48f'), (0.38, '#f2c078'),
                    (0.46, '#f7d9a0')])
        sea_cols = ['#7d9db5', '#6d92ad', '#8fadc2', '#5f86a4', '#9db8c9', '#547b9c']
        foam = '#fdf3dc'
        rock_c = ['#4a4038', '#5a4c3e', '#3c342c']
        fig = ['#2a2118', '#372a1e']
    regs = [Region(poly([(0, 0), (PW, 0), (PW, horizon+40), (0, horizon+40)]),
                   sky, lambda x, y: -0.32 if storm else 0.06,
                   stroke_len=(150, 280), stroke_wid=(38, 64), count=1500,
                   angle_jitter=0.16)]
    if not storm:  # sun disc low over the sea + halo
        regs.append(Region(ellipse([PW*0.5-330, horizon-430, PW*0.5+330, horizon+230]),
                           ['#f3d193', '#eec887'], lambda x, y: 0.0,
                           stroke_len=(120, 220), stroke_wid=(34, 56), count=420))
        regs.append(Region(ellipse([PW*0.5-185, horizon-300, PW*0.5+185, horizon+70]),
                           ['#fff3cf', '#ffe9b0'], lambda x, y: 0.0,
                           stroke_len=(110, 200), stroke_wid=(32, 52), count=380))
    # sea bands with wave crests (storm: tall sine; sunrise: near-flat)
    y = horizon
    band_h = [150, 190, 240, 300, 380, 460]
    for i, bh in enumerate(band_h):
        amp = (20 + i*8) if storm else (5 + i*2)
        regs.append(Region(sine_band(y, amp, bh+70, phase=i*1.7, wl=560-i*30),
                           [sea_cols[i], shade(hexc(sea_cols[i]), 1.13),
                            shade(hexc(sea_cols[i]), 0.88)],
                           lambda x, y, i=i: 0.10*math.sin(x/300+i) + (0.05 if storm else 0),
                           stroke_len=(130, 250), stroke_wid=(30, 52),
                           count=780, angle_jitter=0.14))
        # foam crest: explicit broken dabs along the crest line
        def foam_mask(d, y=y, amp=amp, i=i):
            frng = np.random.default_rng(100 + i)
            x = -60
            while x < PW + 60:
                seg = frng.uniform(90, 230)
                if frng.random() < 0.82:
                    top = [(xx, y - amp*0.4 + amp*math.sin(xx/(560-i*30)*2*math.pi + i*1.7))
                           for xx in range(int(x), int(x+seg)+1, 30)]
                    th = 26 if storm else 14
                    d.polygon(top + [(xx, yy+th) for (xx, yy) in reversed(top)], fill=255)
                x += seg + frng.uniform(40, 130)
        regs.append(Region(foam_mask,
                           [foam, shade(hexc(foam), 0.9)],
                           lambda x, y: 0.0, stroke_len=(60, 130),
                           stroke_wid=(13, 24), count=210 if storm else 140,
                           angle_jitter=0.10))
        y += bh
    if not storm:  # sun reflection: stack of short horizontal gold dabs
        def refl(d):
            rng = np.random.default_rng(41)
            yy = horizon + 30
            while yy < PH - 60:
                wdt = 90 + (yy - horizon) * 0.16
                for _ in range(3):
                    cx = PW*0.5 + rng.uniform(-wdt, wdt)
                    d.ellipse([cx-rng.uniform(40, 95), yy, cx+rng.uniform(40, 95), yy+15],
                              fill=255)
                yy += rng.uniform(34, 58)
        regs.append(Region(refl, ['#f7cf82', '#ffe3a1', '#eeb95e'],
                           lambda x, y: 0.0, stroke_len=(70, 150),
                           stroke_wid=(12, 22), count=520, angle_jitter=0.05))
    # rock the warrior kneels on (right of centre, foreground)
    rock = poly([(430, PH), (520, 1960), (700, 1780), (1010, 1720),
                 (1240, 1860), (1330, 2140), (1380, PH)])
    regs.append(Region(rock, rock_c, lambda x, y: 0.5,
                       stroke_len=(110, 210), stroke_wid=(32, 56), count=850))
    regs.append(Region(poly([(700, 1780), (1010, 1720), (1240, 1860),
                             (1080, 1900), (760, 1900)]),
                       [shade(hexc(rock_c[1]), 1.22)], lambda x, y: 0.12,
                       stroke_len=(100, 190), stroke_wid=(28, 46), count=320))
    # warrior + bow silhouette
    regs.append(Region(bow_mask(850, 1805, 620), fig, lambda x, y: 1.2,
                       stroke_len=(44, 84), stroke_wid=(13, 22), count=320,
                       angle_jitter=0.3))
    regs.append(Region(warrior_mask(850, 1805, 620), fig, lambda x, y: 0.9,
                       stroke_len=(54, 100), stroke_wid=(24, 40), count=1400,
                       angle_jitter=0.35, ridge=0.03, c2_prob=0.12, jitter=0.04))
    # the one coloured thing in the storm: the lamp (bowl; flame is live)
    regs.append(Region(diya_mask(640, 1815, 190),
                       ['#8a4b26', '#a35a2c', '#743d20'], lambda x, y: 0.1,
                       stroke_len=(45, 85), stroke_wid=(16, 28), count=200))
    img = render_plate(PW, PH, regs, seed=11 if storm else 12,
                       bg=hexc('#2c3547' if storm else '#f2c078'))
    d = ImageDraw.Draw(img, 'RGBA')
    rng = np.random.default_rng(5)
    # rim light on warrior's back/head + bow edge
    rim = hexc('#aebfd2' if storm else '#ffd98f')
    back = [(850-0.02*620, 1805-0.85*620), (850-0.115*620, 1805-0.66*620),
            (850-0.135*620, 1805-0.47*620)]
    stroke_path(d, back, rim, 9, rng, alpha=125)
    # bow string, pale against the sea
    stroke_path(d, [(850+0.36*620, 1805-1.34*620), (850+0.40*620, 1805-0.01*620)],
                rim, 5, rng, alpha=110)
    # lamp glow (baked halo; flame itself is animated per frame)
    glow = Image.new('RGBA', (PW, PH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in [(230, 30), (160, 42), (100, 60)]:
        gd.ellipse([640-r, 1760-r, 640+r, 1760+r], fill=(255, 186, 92, a))
    from PIL import ImageFilter as _IF
    img.paste(Image.alpha_composite(img.convert('RGBA'),
              glow.filter(_IF.GaussianBlur(46))).convert('RGB'), (0, 0))
    return img


def krishna_plate():
    horizon = 1500
    regs = [Region(poly([(0, 0), (PW, 0), (PW, PH), (0, PH)]),
                   grad([(0, '#6f9cbd'), (0.26, '#e3ba84'), (0.45, '#f6cf8d'),
                         (0.58, '#f9e0ac')]),
                   lambda x, y: 0.05, stroke_len=(150, 280),
                   stroke_wid=(38, 64), count=1600, angle_jitter=0.12)]
    # great halo disc behind the figure
    regs.append(Region(ellipse([PW*0.5-430, 760, PW*0.5+430, 1620]),
                       ['#fbe7b4', '#f7d894'], lambda x, y: 0.0,
                       stroke_len=(120, 230), stroke_wid=(34, 58), count=650))
    regs.append(Region(ellipse([PW*0.5-300, 890, PW*0.5+300, 1490]),
                       ['#fff2cd', '#ffe9ae'], lambda x, y: 0.0,
                       stroke_len=(110, 210), stroke_wid=(32, 54), count=520))
    # distant hill layers
    regs.append(Region(poly([(0, 1420), (420, 1300), (900, 1380), (PW, 1280),
                             (PW, PH), (0, PH)]),
                       ['#7d8f7a', '#6d8169'], lambda x, y: 0.08,
                       stroke_len=(130, 240), stroke_wid=(34, 56), count=700))
    regs.append(Region(poly([(0, 1620), (500, 1500), (1000, 1570), (PW, 1490),
                             (PW, PH), (0, PH)]),
                       ['#54654e', '#46573f'], lambda x, y: 0.10,
                       stroke_len=(130, 240), stroke_wid=(34, 56), count=760))
    # foreground hill the figure stands on
    regs.append(Region(poly([(-40, PH), (120, 1960), (520, 1810), (940, 1800),
                             (1300, 1940), (1480, PH)]),
                       ['#37452f', '#2e3c28', '#425237'], lambda x, y: 0.35,
                       stroke_len=(120, 230), stroke_wid=(34, 58), count=950))
    # Krishna silhouette (deep blue-black, rim-lit; no face)
    regs.append(Region(krishna_mask(PW*0.5, 1835, 880),
                       ['#1a232f', '#202b38'], lambda x, y: 0.85,
                       stroke_len=(58, 108), stroke_wid=(26, 44), count=1900,
                       angle_jitter=0.35, ridge=0.03, c2_prob=0.12, jitter=0.04))
    img = render_plate(PW, PH, regs, seed=21, bg=hexc('#f6cf8d'))
    d = ImageDraw.Draw(img, 'RGBA')
    rng = np.random.default_rng(6)
    cx, gy, h = PW*0.5, 1835, 880
    gold = hexc('#ffcf7d')
    # halo: one soft broken ring of knife dabs around the head
    # rim light: shoulders and raised arms only (short, warm)
    stroke_path(d, [(cx-0.15*h, gy-0.81*h), (cx-0.235*h, gy-0.62*h)], gold, 9, rng, alpha=125)
    stroke_path(d, [(cx+0.15*h, gy-0.81*h), (cx+0.26*h, gy-0.60*h)], gold, 9, rng, alpha=125)
    # bansuri: warm bamboo diagonal across the hands, finger holes
    b0, b1 = (cx-0.31*h, gy-0.585*h), (cx+0.29*h, gy-0.435*h)
    stroke_path(d, [b0, b1], hexc('#8a5a28'), 30, rng, c2=hexc('#c9962e'))
    for k in range(6):
        u = 0.22 + k*0.11
        hx, hy = b0[0]+(b1[0]-b0[0])*u, b0[1]+(b1[1]-b0[1])*u
        d.ellipse([hx-7, hy-7, hx+7, hy+7], fill=(46, 28, 12, 255))
    # mor-pankh: curved peacock feather rising from the bun (teal + gold eye)
    ex, ey = cx + 0.125*h, gy - 1.205*h
    plume = [(cx + 0.135*h*t*t, gy - (0.99 + 0.215*t)*h) for t in
             [i/16 for i in range(17)]]
    stroke_path(d, plume, hexc('#1f7a6d'), 58, rng, c2=hexc('#2fa08a'),
                spacing=0.34)
    for (r, c) in [(35, '#1f7a6d'), (26, '#c9962e'), (17, '#274b8f'), (9, '#123a6e')]:
        d.ellipse([ex-r, ey-r*1.25, ex+r, ey+r*1.25], fill=hexc(c) + (255,))
    dab_ring(d, ex, ey, 37, hexc('#39b39a'), 10, rng, alpha=185)
    # small flowers / grass dabs on the hill (warm accents, restrained)
    for _ in range(46):
        x = rng.uniform(80, PW-80); y = rng.uniform(1900, PH-60)
        knife(d, x, y, rng.uniform(-0.4, 0.4), rng.uniform(20, 38),
              rng.uniform(9, 15),
              hexc(rng.choice(['#d9a441', '#c96f3b', '#e8e3c8'])), rng)
    return img


PATH_CURVE = [(300, 2560), (430, 2240), (700, 2020), (640, 1780),
              (880, 1560), (820, 1340), (1010, 1140)]


def path_plate():
    regs = [Region(poly([(0, 0), (PW, 0), (PW, PH), (0, PH)]),
                   grad([(0, '#7ea6c4'), (0.30, '#e0bd85'), (0.48, '#f4d194')]),
                   lambda x, y: 0.05, stroke_len=(150, 280),
                   stroke_wid=(38, 64), count=1300, angle_jitter=0.12)]
    regs.append(Region(ellipse([1010-300, 640, 1010+300, 1240]),
                       ['#fbe7b4', '#f7d894'], lambda x, y: 0.0,
                       stroke_len=(120, 220), stroke_wid=(34, 56), count=480))
    regs.append(Region(poly([(0, 1180), (520, 1040), (PW, 1120), (PW, PH), (0, PH)]),
                       ['#7d8f7a', '#6d8169'], lambda x, y: 0.08,
                       stroke_len=(130, 240), stroke_wid=(34, 56), count=650))
    regs.append(Region(poly([(-40, PH), (-40, 1560), (620, 1380), (PW, 1500),
                             (PW, PH)]),
                       ['#4c5f43', '#40523a', '#596e4e'], lambda x, y: 0.30,
                       stroke_len=(125, 235), stroke_wid=(34, 58), count=1150))
    # the worn path itself: pale ochre, laid as one shape
    regs.append(Region(thick_line(PATH_CURVE, 168),
                       ['#d9b57c', '#cda96b', '#e6c68d'],
                       lambda x, y: -1.15, stroke_len=(95, 180),
                       stroke_wid=(30, 50), count=900, angle_jitter=0.25))
    regs.append(Region(thick_line(PATH_CURVE, 96),
                       ['#e8cc96', '#dec084'], lambda x, y: -1.15,
                       stroke_len=(80, 150), stroke_wid=(26, 42), count=600,
                       angle_jitter=0.25))
    img = render_plate(PW, PH, regs, seed=31, bg=hexc('#f4d194'))
    d = ImageDraw.Draw(img, 'RGBA')
    rng = np.random.default_rng(8)
    # grass tufts + a small lamp waiting at the top of the path
    for _ in range(160):
        x = rng.uniform(40, PW-40); y = rng.uniform(1450, PH-40)
        knife(d, x, y, -1.35 + rng.uniform(-0.3, 0.3), rng.uniform(34, 70),
              rng.uniform(10, 18), hexc(rng.choice(['#6d8a58', '#7f9c64', '#d9a441'])), rng)
    return img


def rope_plate():
    regs = [Region(poly([(0, 0), (PW, 0), (PW, PH), (0, PH)]),
                   grad([(0, '#22343c'), (0.45, '#2f4742'), (0.75, '#3d5548'),
                         (1.0, '#2a3a30')]),
                   lambda x, y: 0.25, stroke_len=(150, 280),
                   stroke_wid=(38, 64), count=1500, angle_jitter=0.18)]
    regs.append(Region(ellipse([PW*0.5-560, 700, PW*0.5+560, 1820]),
                       ['#435c4c', '#3c5445'], lambda x, y: 0.2,
                       stroke_len=(130, 240), stroke_wid=(34, 58), count=700))
    regs.append(Region(poly([(0, 2080), (PW, 1980), (PW, PH), (0, PH)]),
                       ['#24342a', '#1e2c23'], lambda x, y: 0.06,
                       stroke_len=(140, 260), stroke_wid=(36, 60), count=700))
    return render_plate(PW, PH, regs, seed=41, bg=hexc('#2f4742'))


def lamp_plate(grey):
    """Macro diya on stone. grey=1 renders the same strokes desaturated
    (flame is live and always coloured) for the colour re-laid reveal."""
    g = 1.0 if grey else 0.0
    regs = [Region(poly([(0, 0), (PW, 0), (PW, PH), (0, PH)]),
                   grad([(0, '#1c2230'), (0.5, '#2a3040'), (0.8, '#3a3a3c')]),
                   lambda x, y: 0.15, stroke_len=(150, 280),
                   stroke_wid=(38, 64), count=1400, grey=g, angle_jitter=0.15)]
    # stone slab
    regs.append(Region(poly([(60, PH), (180, 1900), (1260, 1900), (1380, PH)]),
                       ['#4c463e', '#5a5348', '#403a33'], lambda x, y: 0.08,
                       stroke_len=(130, 240), stroke_wid=(34, 58), count=850,
                       grey=g))
    regs.append(Region(poly([(180, 1900), (1260, 1900), (1180, 2020), (260, 2020)]),
                       ['#6a6152', '#776c5a'], lambda x, y: 0.05,
                       stroke_len=(120, 220), stroke_wid=(32, 54), count=480,
                       grey=g))
    # the diya, large
    regs.append(Region(diya_mask(PW*0.5, 1560, 860),
                       ['#8a4b26', '#a35a2c', '#743d20', '#b96f36'],
                       lambda x, y: 0.08, stroke_len=(90, 170),
                       stroke_wid=(30, 52), count=850, grey=g))
    regs.append(Region(ellipse([PW*0.5-400, 1495, PW*0.5+400, 1635]),
                       ['#5e3418', '#6e3f1d'], lambda x, y: 0.0,
                       stroke_len=(90, 170), stroke_wid=(26, 44), count=420,
                       grey=g))  # oil surface
    def petals(d):
        prng = np.random.default_rng(9)
        for _ in range(70):
            x = prng.uniform(200, PW-200); y = prng.uniform(1960, 2380)
            d.ellipse([x-26, y-13, x+26, y+13], fill=255)
    regs.append(Region(petals, ['#e8862a', '#f2a63b', '#d96f1e'],
                       lambda x, y: 0.2, stroke_len=(30, 55),
                       stroke_wid=(13, 22), count=260, grey=g))
    img = render_plate(PW, PH, regs, seed=51, bg=hexc('#2a3040'))
    d = ImageDraw.Draw(img, 'RGBA')
    glow = Image.new('RGBA', (PW, PH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in [(460, 26), (330, 38), (220, 55)]:
        gd.ellipse([PW*0.5-r, 1330-r, PW*0.5+r, 1330+r], fill=(255, 186, 92, a))
    from PIL import ImageFilter as _IF
    img = Image.alpha_composite(img.convert('RGBA'),
                                glow.filter(_IF.GaussianBlur(60))).convert('RGB')
    return img


PLATE_BUILDERS = {
    'storm': lambda: sea_plate('storm'),
    'sunrise': lambda: sea_plate('sunrise'),
    'krishna': krishna_plate,
    'path': path_plate,
    'rope': rope_plate,
    'lamp_grey': lambda: lamp_plate(True),
    'lamp_colour': lambda: lamp_plate(False),
}
