#!/usr/bin/env python3
"""Mann Thaharta Hai — silent impasto film renderer (deterministic).

Usage:
  python3 render_film.py --stills   # poster + contact sheet + stills/
  python3 render_film.py --video    # out/silent.mp4 (1080x1920 24fps)
  python3 render_film.py --all
Reads timeline.json; retime by editing lines[].duration only.
Plates are pre-rendered once; camera moves crop larger plates;
only story elements move (wind, foam, footsteps, rope, flame, light).
Paint-over transitions, no dissolves, no grain.
"""
import argparse, json, math, os, subprocess, sys, textwrap
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'engine'))
sys.path.insert(0, HERE)
from impasto import hexc, mix, shade, knife, stroke_path, dab_ring, raking_light, vignette
import scenes
from scenes import PW, PH, PATH_CURVE

W, H = 1080, 1920
FONT_DIR = '/usr/share/fonts/truetype/noto'
F_CAP = os.path.join(FONT_DIR, 'NotoSerif-SemiBold.ttf')
F_DEVA = os.path.join(FONT_DIR, 'NotoSerifDevanagari-SemiBold.ttf')
F_DEVA_MED = os.path.join(FONT_DIR, 'NotoSerifDevanagari-Medium.ttf')

with open(os.path.join(HERE, 'timeline.json'), encoding='utf-8') as f:
    TL = json.load(f)
FPS = TL['fps']

# ---- absolute timing: shots scale inside their line -----------------------
LINES = {l['id']: l for l in TL['lines']}
_line_start = {l['id']: l.get('start', 0.0) for l in TL['lines']}
TOTAL = TL.get('total_duration',
               max(l.get('start',0)+l['duration'] for l in TL['lines']) + TL['tail_hold'])
# visuals fill speech + following pause: line span = its start (0 for first
# line, so the hook is on screen before the voice) to next line's start
_order = [l['id'] for l in TL['lines']]
_span = {}
for i, lid in enumerate(_order):
    vstart = 0.0 if i == 0 else _line_start[lid]
    vend = _line_start[_order[i+1]] if i+1 < len(_order) else TOTAL
    _span[lid] = (vstart, vend - vstart)
SHOTS = []
for s in TL['shots']:
    siblings = [x for x in TL['shots'] if x['line'] == s['line']]
    wsum = sum(x['weight'] for x in siblings)
    vstart, span = _span[s['line']]
    dur = span * s['weight'] / wsum
    start = vstart + sum(span * x['weight'] / wsum
                         for x in siblings[:siblings.index(s)])
    SHOTS.append({**s, 'start': start, 'dur': dur})

PLATES = {}


def plate(name):
    if name not in PLATES:
        if name == 'lamp':
            PLATES['lamp_grey'] = scenes.PLATE_BUILDERS['lamp_grey']()
            PLATES['lamp_colour'] = scenes.PLATE_BUILDERS['lamp_colour']()
            PLATES['lamp'] = PLATES['lamp_grey']
        else:
            PLATES[name] = scenes.PLATE_BUILDERS[name]()
    return PLATES[name]


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def cam_at(shot, lt):
    """lt = local time in shot. Returns (cx, cy, zoom) eased."""
    u = smooth(lt / max(0.001, shot['dur']))
    a, b = shot['camera']['from'], shot['camera']['to']
    return tuple(a[k] + (b[k] - a[k]) * u for k in ('cx', 'cy', 'zoom'))


def crop_plate(img, cam):
    cx, cy, zoom = cam
    cw, ch = PW / zoom, PH / zoom
    x0 = max(0.0, min(PW - cw, cx - cw / 2))
    y0 = max(0.0, min(PH - ch, cy - ch / 2))
    box = (int(x0), int(y0), int(x0 + cw), int(y0 + ch))
    return img.crop(box).resize((W, H), Image.LANCZOS), box


def to_out(box, x, y):
    return ((x - box[0]) / (box[2] - box[0]) * W,
            (y - box[1]) / (box[3] - box[1]) * H)


def scale_of(box):
    return W / (box[2] - box[0])


# ---------------------------------------------------------------- overlays
def draw_flame(d, x, y, size, t, steadiness):
    """Layered teardrop flame. steadiness 0 = guttering in wind, 1 = still."""
    sway = (1 - steadiness) * math.sin(t * 9.0) * size * 0.16
    flick = 1 + (1 - steadiness) * 0.16 * math.sin(t * 13.7)
    hgt = size * 2.5 * flick
    for (wf, hf, col, a) in [(1.0, 1.0, (255, 140, 40), 120),
                             (0.72, 0.82, (255, 178, 64), 190),
                             (0.44, 0.60, (255, 214, 110), 235),
                             (0.20, 0.36, (255, 246, 214), 255)]:
        w2 = size * wf
        pts = []
        for i in range(17):
            u = i / 16
            ang = math.pi * u
            px = x + math.cos(ang) * w2 + sway * math.sin(ang) ** 1.5
            py = y - math.sin(ang) ** 1.9 * hgt * hf
            pts.append((px, py))
        d.polygon(pts, fill=col + (a,))
    # wick glow core
    d.ellipse([x-size*0.16, y-size*0.22, x+size*0.16, y+size*0.10],
              fill=(255, 240, 200, 255))


def overlay_storm(img, box, t, lt, shot, wind=1.0):
    d = ImageDraw.Draw(img, 'RGBA')
    rng = np.random.default_rng(99)
    # wind ribbons: pale knife dabs streaming left->right, sine paths
    for k in range(5):
        y0 = 300 + k * 260 + rng.uniform(-40, 40)
        speed = 620 + k * 60
        head = ((t * speed + k * 470) % (W + 900)) - 450
        alpha = int(58 * wind)
        wrng = np.random.default_rng(k)
        for i in range(10):
            x = head - i * 72
            y = y0 + math.sin((x + t * 300) / 260 + k) * 34 - i * 4
            knife(d, x, y, -0.06, 104, 15 - k, hexc('#8fa5ba'), wrng,
                  alpha=max(10, alpha - i * 5), ridge=0.04)
    # lamp flame guttering (the one coloured thing)
    lx, ly = to_out(box, 640, 1792)
    draw_flame(d, lx, ly, 26 * scale_of(box), t, steadiness=0.15)


def overlay_foam(img, box, t, lt, shot):
    d = ImageDraw.Draw(img, 'RGBA')
    rng = np.random.default_rng(77)
    for k in range(30):
        x = (rng.uniform(0, W) + t * (90 + k * 4)) % (W + 120) - 60
        y = 420 + (k * 173) % 1250 + math.sin(t * 2 + k) * 10
        knife(d, x, y, rng.uniform(-0.12, 0.12), rng.uniform(70, 160),
              rng.uniform(22, 36), hexc('#a9bccd'), rng, alpha=115)
    overlay_storm_wind_only(d, t)


def overlay_storm_wind_only(d, t):
    for k in range(4):
        y0 = 300 + k * 300
        head = ((t * 760 + k * 560) % (W + 900)) - 450
        wrng = np.random.default_rng(k + 20)
        for i in range(12):
            x = head - i * 68
            y = y0 + math.sin(x / 240 + k) * 40
            knife(d, x, y, -0.05, 108, 15, hexc('#8fa5ba'), wrng,
                  alpha=max(10, 56 - i * 5), ridge=0.04)


def overlay_shloka(img, box, t, lt, shot, lines_shown):
    d = ImageDraw.Draw(img, 'RGBA')
    # small source caption, top safe area
    f_small = ImageFont.truetype(F_DEVA_MED, 40)
    txt = 'श्रीमद्भगवद्गीता'
    tw = d.textlength(txt, font=f_small)
    d.text(((W - tw) / 2 + 2, 152), txt, font=f_small, fill=(255, 244, 214, 170))
    d.text(((W - tw) / 2, 150), txt, font=f_small, fill=(74, 44, 14, 245))
    # shloka, safe margins 90 sides / 140 top; knife-laid reveal sweep
    shloka = LINES['L3']['shloka_on_screen']
    f = ImageFont.truetype(F_DEVA, 63)
    y = 300
    for i, line in enumerate(shloka[:lines_shown]):
        # fit to safe width
        size = 63
        while d.textlength(line, font=f) > W - 180 and size > 40:
            size -= 3
            f = ImageFont.truetype(F_DEVA, size)
        tw = d.textlength(line, font=f)
        x = (W - tw) / 2
        # reveal: second line sweeps in over first 1.1s of its shot
        reveal = 1.0
        if i == lines_shown - 1 and shot['overlay'] == 'shloka2' and i == 1:
            reveal = smooth(lt / 1.1)
        if i == 0 and shot['overlay'] == 'shloka1':
            reveal = smooth((lt - 0.5) / 1.2)
        if reveal <= 0:
            y += 118
            continue
        layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.text((x + 3, y + 4), line, font=f, fill=(255, 240, 205, 200))
        ld.text((x, y), line, font=f, fill=(62, 36, 10, 255))
        if reveal < 1.0:
            mask = Image.new('L', (W, H), 0)
            ImageDraw.Draw(mask).rectangle(
                [0, y - 30, x + tw * reveal + 40, y + 130], fill=255)
            layer.putalpha(Image.fromarray(
                np.minimum(np.asarray(layer)[:, :, 3],
                           np.asarray(mask)).astype(np.uint8)))
            # knife dabs along the laying edge
            rng = np.random.default_rng(3)
            ex = x + tw * reveal
            for k in range(9):
                knife(d, ex + rng.uniform(-8, 26), y + 8 + k * 13,
                      rng.uniform(-0.5, 0.5), rng.uniform(34, 66),
                      rng.uniform(11, 19), hexc('#f7d894'), rng, alpha=230)
        img.alpha_composite(layer)
        d = ImageDraw.Draw(img, 'RGBA')
        y += 118


def overlay_footsteps(img, box, t, lt, shot):
    d = ImageDraw.Draw(img, 'RGBA')
    prog = smooth(lt / (shot['dur'] * 0.92))
    # resample path curve
    pts = [np.array(p, float) for p in PATH_CURVE]
    segs, total = [], 0.0
    for i in range(len(pts) - 1):
        L = np.linalg.norm(pts[i+1] - pts[i]); segs.append((total, L, pts[i], pts[i+1])); total += L
    n_steps = 15
    rng = np.random.default_rng(15)
    for k in range(n_steps):
        u = k / (n_steps - 1)
        if u > prog:
            break
        dist = total * (0.04 + 0.90 * u)
        for (a0, L, p0, p1) in segs:
            if a0 <= dist <= a0 + L:
                p = p0 + (p1 - p0) * ((dist - a0) / L)
                ang = math.atan2(*(p1 - p0)[::-1])
                break
        side = 1 if k % 2 == 0 else -1
        px = p[0] + math.cos(ang + math.pi/2) * 34 * side
        py = p[1] + math.sin(ang + math.pi/2) * 34 * side
        ox, oy = to_out(box, px, py)
        s = scale_of(box)
        fresh = 1.0 if u > prog - 0.09 else 0.0
        col = hexc('#ffdf8a') if fresh else hexc('#6e4f26')
        # footprint: heel + sole dabs
        knife(d, ox, oy, ang, 92 * s, 46 * s, hexc('#5a3f1e'), rng, alpha=200)
        knife(d, ox, oy, ang, 78 * s, 38 * s, col, rng, alpha=245)
        hx = ox - math.cos(ang) * 58 * s; hy = oy - math.sin(ang) * 58 * s
        knife(d, hx, hy, ang, 44 * s, 36 * s, col, rng, alpha=245)
    # lamp glow at the top of the path
    lx, ly = to_out(box, 1010, 1100)
    draw_flame(d, lx, ly, 20 * scale_of(box), t, steadiness=0.75)


def overlay_rope(img, box, t, lt, shot):
    """A rope across the frame with three knots that loosen and open."""
    d = ImageDraw.Draw(img, 'RGBA')
    u = smooth(lt / (shot['dur'] * 0.94))          # 0 tied -> 1 open
    y_mid = 880
    sag = 150 + 110 * u
    rope_col, rope_hi = hexc('#c9a35f'), hexc('#e8cc8d')
    rng = np.random.default_rng(23)
    # main rope: catenary-ish curve, ends drift apart as knots open
    spread = 150 * u
    pts = []
    for i in range(41):
        x = -40 - spread + (W + 80 + 2 * spread) * i / 40
        y = y_mid - 150 + sag * math.sin(math.pi * i / 40)
        pts.append((x, y))
    stroke_path(d, pts, rope_col, 42, rng, c2=rope_hi, spacing=0.40)
    # three knots: loops that grow, fade and slip off the rope
    for k, fx in enumerate((0.28, 0.52, 0.76)):
        ku = smooth(max(0.0, min(1.0, u * 1.25 - k * 0.16)))
        cx = W * fx + (fx - 0.5) * 300 * ku
        cy = y_mid - 150 + sag * math.sin(math.pi * fx)
        cy += 150 * ku * ku                        # knot slips downward
        r = 44 + 78 * ku
        alpha = int(255 * (1 - 0.82 * ku))
        if alpha > 8:
            krng = np.random.default_rng(k + 40)
            rot = -0.5 + k * 0.45
            for (ox, oy, rr, col, wd, al) in [
                    (0, 0, r, rope_col, 36, alpha),
                    (r*0.36, r*0.26, r*0.66, rope_hi, 27, int(alpha*0.85))]:
                n = 26
                for j in range(n):
                    a = 2 * math.pi * j / n
                    if ku > 0.15 and abs((a - 2.4 + math.pi) % (2*math.pi) - math.pi) < ku * 0.85:
                        continue  # loop visibly opens
                    exx = math.cos(a) * rr * 1.18; eyy = math.sin(a) * rr * 0.82
                    px = cx + ox + exx * math.cos(rot) - eyy * math.sin(rot)
                    py = cy + oy + exx * math.sin(rot) + eyy * math.cos(rot)
                    knife(d, px, py, a + rot + math.pi/2, wd*2.0, wd,
                          shade(col, 1.0 + krng.uniform(-0.07, 0.07)), krng,
                          alpha=al)

    # drifting fibres / dust motes in the light
    for k in range(26):
        x = (rng.uniform(0, W) + t * 26) % W
        y = 480 + (k * 211) % 950 + math.sin(t * 0.8 + k) * 16
        d.ellipse([x-4, y-4, x+4, y+4], fill=(255, 230, 170, 90))


def overlay_lamp(img, box, t, lt, shot):
    """Colour re-laid by knife: diagonal reveal wave over the grey plate,
    flame steadies as colour arrives."""
    u = smooth((lt - 0.7) / (shot['dur'] * 0.62))
    if u > 0:
        colour, _ = crop_plate(plate('lamp_colour'), cam_at(shot, lt))
        mask = Image.new('L', (W, H), 0)
        md = ImageDraw.Draw(mask)
        edge = -500 + u * (W + 1100)
        md.polygon([(0, 0), (edge, 0), (edge - 620, H), (0, H)], fill=255)
        img.paste(colour, (0, 0), mask)
        # knife dabs along the reveal frontier
        d = ImageDraw.Draw(img, 'RGBA')
        rng = np.random.default_rng(31)
        for k in range(30):
            yy = k / 29 * H
            xx = edge - 620 * (yy / H) + rng.uniform(-26, 26)
            if -60 < xx < W + 60:
                knife(d, xx, yy + rng.uniform(-24, 24), -0.55 + rng.uniform(-0.3, 0.3),
                      rng.uniform(56, 108), rng.uniform(18, 32),
                      hexc(rng.choice(['#e8a34e', '#c97b3a', '#f2c078', '#8a9a5b'])),
                      rng, alpha=235)
    d = ImageDraw.Draw(img, 'RGBA')
    lx, ly = to_out(box, PW * 0.5, 1518)
    draw_flame(d, lx, ly, 62 * scale_of(box), t, steadiness=0.25 + 0.75 * u)


def overlay_calm(img, box, t, lt, shot):
    d = ImageDraw.Draw(img, 'RGBA')
    lx, ly = to_out(box, 640, 1792)
    draw_flame(d, lx, ly, 26 * scale_of(box), t, steadiness=1.0)
    # two distant birds, slow
    rng = np.random.default_rng(4)
    for k in range(2):
        bx = (180 + t * 34 + k * 130) % (W + 200) - 100
        by = 430 + k * 90 + math.sin(t * 1.4 + k * 2) * 14
        flap = math.sin(t * 5 + k * 2) * 13
        stroke_path(d, [(bx-34, by+flap), (bx, by-6), (bx+34, by+flap)],
                    hexc('#3c342c'), 9, rng, alpha=200)


OVERLAYS = {
    'storm': lambda im, b, t, lt, s: overlay_storm(im, b, t, lt, s, 1.0),
    'wind': lambda im, b, t, lt, s: overlay_storm(im, b, t, lt, s, 1.35),
    'foam': overlay_foam,
    'shloka1': lambda im, b, t, lt, s: overlay_shloka(im, b, t, lt, s, 1),
    'shloka2': lambda im, b, t, lt, s: overlay_shloka(im, b, t, lt, s, 2),
    'footsteps': overlay_footsteps,
    'rope': overlay_rope,
    'lamp': overlay_lamp,
    'calm': overlay_calm,
}


def shot_frame(shot, lt):
    """Render one shot at local time lt -> RGBA 1080x1920 (no caption)."""
    t = shot['start'] + lt
    img, box = crop_plate(plate(shot['plate']), cam_at(shot, lt))
    img = img.convert('RGBA')
    OVERLAYS[shot['overlay']](img, box, t, lt, shot)
    # raking light: sweep on Krishna reveal + locked sunrise; gentle elsewhere
    if shot['id'] in ('S4', 'S5'):
        img = raking_light(img.convert('RGB'), 0.20, -0.6,
                           0.15 + 0.7 * smooth(lt / shot['dur'])).convert('RGBA')
    elif shot['id'] == 'S10':
        img = raking_light(img.convert('RGB'), 0.22, -0.6,
                           0.2 + 0.6 * smooth(lt / shot['dur'])).convert('RGBA')
    elif shot['id'] == 'S9':
        img = raking_light(img.convert('RGB'), 0.14, -0.6, 0.55).convert('RGBA')
    return img


def paint_over(prev, cur, u):
    """Next shot's paint laid over the previous in a diagonal sweep with a
    dabbed knife edge. No dissolve."""
    mask = Image.new('L', (W, H), 0)
    edge = -520 + smooth(u) * (W + 1180)
    ImageDraw.Draw(mask).polygon(
        [(0, 0), (edge, 0), (edge - 640, H), (0, H)], fill=255)
    out = prev.copy()
    out.paste(cur, (0, 0), mask)
    d = ImageDraw.Draw(out, 'RGBA')
    rng = np.random.default_rng(61)
    cols = ['#f2c078', '#8fa5ba', '#e8cc96', '#5f7a68']
    for k in range(48):
        yy = k / 47 * H
        xx = edge - 640 * (yy / H) + rng.uniform(-30, 30)
        if -70 < xx < W + 70:
            knife(d, xx, yy + rng.uniform(-26, 26), -0.55 + rng.uniform(-0.35, 0.35),
                  rng.uniform(46, 92), rng.uniform(15, 27),
                  hexc(cols[k % len(cols)]), rng, alpha=215)
    return out


# ---------------------------------------------------------------- captions
def wrap_caption(text, font, draw, max_w):
    words, lines, cur = text.split(), [], ''
    for w in words:
        trial = (cur + ' ' + w).strip()
        if draw.textlength(trial, font=font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines[:2] if len(lines) <= 2 else lines


def draw_caption(img, t):
    """Hinglish caption, bottom safe area, crisp serif, <=2 lines,
    held for speech + caption_hold."""
    for lid, line in LINES.items():
        start = _line_start[lid]
        nxt = [v for v in _line_start.values() if v > start]
        cap_end = min(start + line['duration'] + max(TL['caption_hold'], 0.95),
                      min(nxt) - 0.04) if nxt else start + line['duration'] + TL['caption_hold']
        if start <= t < cap_end:
            # fade handled by paint: quick 6-frame alpha ramp in/out
            a_in = min(1.0, (t - start) / 0.25)
            a_out = min(1.0, (cap_end - t) / 0.3)
            alpha = int(255 * min(a_in, a_out))
            d = ImageDraw.Draw(img, 'RGBA')
            size = 46
            font = ImageFont.truetype(F_CAP, size)
            lines = wrap_caption(line['caption'], font, d, W - 220)
            while len(lines) > 2 and size > 34:
                size -= 3
                font = ImageFont.truetype(F_CAP, size)
                lines = wrap_caption(line['caption'], font, d, W - 220)
            lh = int(size * 1.32)
            bh = lh * len(lines) + 44
            y1 = H - 320 + 130            # bottom safe: ends 190px above edge
            y0 = y1 - bh
            d.rounded_rectangle([70, y0, W - 70, y1], radius=26,
                                fill=(16, 18, 26, int(alpha * 0.55)))
            y = y0 + 24
            for ln in lines:
                tw = d.textlength(ln, font=font)
                d.text(((W - tw) / 2 + 2, y + 2), ln, font=font,
                       fill=(0, 0, 0, int(alpha * 0.7)))
                d.text(((W - tw) / 2, y), ln, font=font,
                       fill=(255, 246, 228, alpha))
                y += lh
            return


def frame_at(t):
    """Full frame at absolute time t (seconds)."""
    shot = next((s for s in SHOTS if s['start'] <= t < s['start'] + s['dur']),
                SHOTS[-1])
    lt = min(t - shot['start'], shot['dur'] - 1e-4)
    img = shot_frame(shot, max(0.0, lt))
    idx = SHOTS.index(shot)
    trans = TL['transition']
    if idx > 0 and lt < trans:
        prev = SHOTS[idx - 1]
        prev_img = shot_frame(prev, prev['dur'] - 1e-4)
        img = paint_over(prev_img, img, lt / trans)
    img = vignette(img.convert('RGB'), 0.20).convert('RGBA')
    draw_caption(img, t)
    return img.convert('RGB')


# ---------------------------------------------------------------- outputs
def still_times():
    """One representative time per shot (mid-shot, past transitions)."""
    return [(s['id'], s['start'] + s['dur'] * 0.62) for s in SHOTS]


def do_stills():
    os.makedirs(os.path.join(HERE, 'stills'), exist_ok=True)
    frames = []
    for sid, t in still_times():
        im = frame_at(t)
        im.save(os.path.join(HERE, 'stills', f'{sid}.jpg'), quality=92)
        frames.append((sid, im))
        print('still', sid, f't={t:.2f}s')
    # poster: Krishna light-break (S5) without caption burn? keep caption-free
    s5 = next(s for s in SHOTS if s['id'] == 'S5')
    poster = shot_frame(s5, s5['dur'] * 0.7)
    poster = vignette(poster.convert('RGB'), 0.18)
    poster.save(os.path.join(HERE, 'poster.jpg'), quality=93)
    # contact sheet 2 cols
    tw, th = 360, 640
    cols, rows = 2, math.ceil(len(frames) / 2)
    sheet = Image.new('RGB', (cols * tw + 30, rows * th + 10 * (rows + 1)),
                      (24, 24, 28))
    for i, (sid, im) in enumerate(frames):
        x = 10 + (i % cols) * (tw + 10); y = 10 + (i // cols) * (th + 10)
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
    sheet.save(os.path.join(HERE, 'contact-sheet.jpg'), quality=90)
    print('poster + contact-sheet done')


def do_video():
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    out = os.path.join(HERE, 'out', 'silent.mp4')
    n = int(round(TOTAL * FPS))
    cmd = ['ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
           '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '15',
           '-preset', 'medium', '-movflags', '+faststart', out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for i in range(n):
        proc.stdin.write(frame_at(i / FPS).tobytes())
        if i % 120 == 0:
            print(f'frame {i}/{n}')
    proc.stdin.close(); proc.wait()
    print('video', out, 'frames', n, 'dur', TOTAL)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--stills', action='store_true')
    ap.add_argument('--video', action='store_true')
    ap.add_argument('--all', action='store_true')
    a = ap.parse_args()
    print(f"total {TOTAL:.2f}s  shots {len(SHOTS)}")
    for s in SHOTS:
        print(s['id'], s['line'], f"{s['start']:.2f}-{s['start']+s['dur']:.2f}")
    if a.stills or a.all:
        do_stills()
    if a.video or a.all:
        do_video()
    if not (a.stills or a.video or a.all):
        ap.print_help()
