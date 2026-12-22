"""Deterministic palette-knife impasto renderer (PIL/numpy).

Implements the invariants of styles/impasto/STYLE.md without a browser:
value-first plates, strokes confined to shape regions, thin underpainting,
knife strokes with a ridge highlight + shadow lip, fixed seeds (static paint
never boils), grey<->colour versions of the same strokes, raking light.
No film grain. Everything is seeded; same inputs -> identical pixels.
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def hexc(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def shade(c, f):
    """Multiply colour by f (value jitter / ridge light)."""
    return tuple(max(0, min(255, int(round(v * f)))) for v in c)


def grey_of(c, cool=0.06, residue=0.10):
    """Luminance of a colour, slightly cool, small colour residue (STYLE s3)."""
    lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    g = (lum * (1 - cool), lum, lum * (1 + cool * 1.6))
    return tuple(max(0, min(255, int(round(g[i] * (1 - residue) + c[i] * residue))))
                 for i in range(3))


def knife(draw, x, y, ang, length, width, colour, rng, c2=None,
          ridge=0.16, lip=0.12, taper=0.38, alpha=255):
    """One palette-knife stroke: slanted plane, bright ridge where the blade
    pressed (upper long edge), shadow lip where it lifted (lower edge),
    optional second colour dragged through the middle."""
    ca, sa = math.cos(ang), math.sin(ang)
    hl, hw = length / 2.0, width / 2.0
    # slanted ends: leading end narrower / shifted
    pts = []
    for (u, v) in ((-hl, -hw), (hl, -hw * (1 - taper)), (hl * 0.92, hw * (1 - taper * 0.5)),
                   (-hl * 0.92, hw)):
        pts.append((x + u * ca - v * sa, y + u * sa + v * ca))
    fill = colour + (alpha,) if alpha < 255 else colour
    draw.polygon(pts, fill=fill)
    if c2 is not None:  # dragged second colour, broken streak
        for s in (-0.45, 0.05, 0.5):
            u0, u1 = hl * s, hl * (s + 0.34)
            seg = [(x + u * ca - v * sa, y + u * sa + v * ca)
                   for (u, v) in ((u0, -hw * 0.35), (u1, -hw * 0.2),
                                  (u1, hw * 0.25), (u0, hw * 0.4))]
            draw.polygon(seg, fill=(c2 + (alpha,)) if alpha < 255 else c2)
    # ridge highlight along upper edge
    rh = max(1.5, width * 0.20)
    seg = [(x + u * ca - v * sa, y + u * sa + v * ca)
           for (u, v) in ((-hl * 0.96, -hw), (hl * 0.96, -hw * (1 - taper)),
                          (hl * 0.96, -hw * (1 - taper) + rh), (-hl * 0.96, -hw + rh))]
    hc = shade(colour, 1.0 + ridge)
    draw.polygon(seg, fill=hc + (int(alpha * 0.62),))
    # shadow lip along lower edge
    seg = [(x + u * ca - v * sa, y + u * sa + v * ca)
           for (u, v) in ((-hl * 0.92, hw - rh), (hl * 0.92, hw * (1 - taper * 0.5) - rh),
                          (hl * 0.92, hw * (1 - taper * 0.5)), (-hl * 0.92, hw))]
    sc = shade(colour, 1.0 - lip)
    draw.polygon(seg, fill=sc + (int(alpha * 0.62),))


class Region:
    """A value-planned shape. Strokes are scattered inside its mask only,
    so silhouettes stay crisp (strokes never cross shape groups)."""

    def __init__(self, mask_draw_fn, palette, angle_fn, stroke_len=(90, 170),
                 stroke_wid=(26, 46), count=900, c2_prob=0.35, jitter=0.07,
                 angle_jitter=0.22, grey=0.0, ridge=0.30):
        self.mask_draw_fn = mask_draw_fn      # fn(ImageDraw) paints mask white
        self.palette = palette                # fn(x,y,W,H,rng)->(r,g,b) or list of colours
        self.angle_fn = angle_fn              # fn(x,y)->radians
        self.stroke_len = stroke_len
        self.stroke_wid = stroke_wid
        self.count = count
        self.c2_prob = c2_prob
        self.jitter = jitter
        self.angle_jitter = angle_jitter
        self.grey = grey                      # 0 colour .. 1 grey version
        self.ridge = ridge

    def colour_at(self, x, y, W, H, rng):
        if callable(self.palette):
            c = self.palette(x, y, W, H, rng)
        else:
            c = self.palette[rng.integers(0, len(self.palette))]
            if isinstance(c, str):
                c = hexc(c)
        c = shade(c, 1.0 + rng.uniform(-self.jitter, self.jitter))
        c = tuple(max(0,min(255,int(round(v*rng.uniform(0.96,1.04))))) for v in c)
        if self.grey > 0:
            c = mix(c, grey_of(c), self.grey)
        return c


def render_plate(W, H, regions, seed=7, underpaint=True, bg=(24, 28, 38)):
    """Render a plate: blurred flat underpainting, then coarse-to-fine
    region strokes in draw order (back to front). Returns RGB Image."""
    rng = np.random.default_rng(seed)
    # --- underpainting: flat value shapes, blurred so canvas never peeks
    under = Image.new('RGB', (W, H), bg)
    if underpaint:
        for reg in regions:
            m = Image.new('L', (W, H), 0)
            reg.mask_draw_fn(ImageDraw.Draw(m))
            # representative colour: sample palette at mask centroid-ish
            ys, xs = np.nonzero(np.asarray(m) > 0)
            if len(xs) == 0:
                continue
            cx, cy = int(np.median(xs)), int(np.median(ys))
            r2 = np.random.default_rng(seed + 999)
            flat = Image.new('RGB', (W, H), reg.colour_at(cx, cy, W, H, r2))
            under = Image.composite(flat, under, m)
        under = under.filter(ImageFilter.GaussianBlur(3))
    img = under.convert('RGBA')
    for reg in regions:
        m = Image.new('L', (W, H), 0)
        reg.mask_draw_fn(ImageDraw.Draw(m))
        marr = np.asarray(m) > 0
        layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer, 'RGBA')
        ys, xs = np.nonzero(marr)
        if len(xs) == 0:
            continue
        # two passes: coarse planes first, finer dabs on top (detail at edges)
        for (frac, lscale, wscale) in ((0.62, 1.0, 1.0), (0.38, 0.55, 0.6)):
            n = int(reg.count * frac)
            idx = rng.integers(0, len(xs), size=n)
            # coarse-to-fine order is by pass; within pass shuffle is seeded
            for i in idx:
                x, y = float(xs[i]), float(ys[i])
                length = rng.uniform(*reg.stroke_len) * lscale * 0.74
                width = rng.uniform(*reg.stroke_wid) * wscale * 1.28
                ang = reg.angle_fn(x, y) + rng.uniform(-reg.angle_jitter, reg.angle_jitter)
                c = reg.colour_at(x, y, W, H, rng)
                c2 = None
                if rng.random() < reg.c2_prob:
                    c2 = mix(c, shade(reg.colour_at(x, y, W, H, rng), rng.uniform(0.85, 1.15)), 0.55)
                knife(draw, x, y, ang, length, width, c, rng, c2=c2,
                      ridge=reg.ridge)
        la = np.array(layer)
        la[:, :, 3] = np.minimum(la[:, :, 3], np.asarray(m)).astype(np.uint8)
        img.alpha_composite(Image.fromarray(la))
    return img.convert('RGB')


def stroke_path(draw, pts, colour, width, rng, c2=None, spacing=0.55,
                ridge=0.3, alpha=255, taper_ends=True):
    """Knife dabs laid along a polyline (ropes, ribbons, rim light, paths)."""
    pts = [np.array(p, dtype=float) for p in pts]
    total = sum(np.linalg.norm(pts[i+1] - pts[i]) for i in range(len(pts) - 1))
    step = max(6.0, width * spacing)
    n = max(2, int(total / step))
    # resample
    segs, acc = [], 0.0
    for i in range(len(pts) - 1):
        L = np.linalg.norm(pts[i+1] - pts[i])
        segs.append((acc, L, pts[i], pts[i+1]))
        acc += L
    for k in range(n + 1):
        d = total * k / n
        for (a0, L, p0, p1) in segs:
            if a0 <= d <= a0 + L or (k == n and p1 is pts[-1]):
                t = 0 if L == 0 else (d - a0) / L
                p = p0 + (p1 - p0) * t
                ang = math.atan2(*( (p1 - p0)[::-1] )) if L else 0
                w = width * (0.55 + 0.45 * math.sin(math.pi * k / n)) if taper_ends else width
                c = shade(colour, 1.0 + rng.uniform(-0.06, 0.06))
                knife(draw, p[0], p[1], ang, width * 1.9, w, c, rng,
                      c2=c2, ridge=ridge, alpha=alpha)
                break


def dab_ring(draw, cx, cy, r, colour, width, rng, arc=(0, 2 * math.pi),
             alpha=255, ridge=0.35):
    n = max(10, int(2 * math.pi * r / (width * 0.7)))
    for k in range(n):
        a = arc[0] + (arc[1] - arc[0]) * k / max(1, n - 1)
        c = shade(colour, 1.0 + rng.uniform(-0.08, 0.08))
        knife(draw, cx + r * math.cos(a), cy + r * math.sin(a), a + math.pi / 2,
              width * 2.0, width, c, rng, ridge=ridge, alpha=alpha)


def raking_light(img, strength=0.16, angle=-0.6, pos=0.5, width=0.55):
    """Soft diagonal raking-light band multiplied over the plate.
    pos 0..1 sweeps the band; strength 0 = off. Numpy, per-frame cheap."""
    if strength <= 0:
        return img
    a = np.asarray(img).astype(np.float32)
    h, w = a.shape[:2]
    key = (h, w, round(angle, 3))
    if key not in _RAKE_CACHE:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        _RAKE_CACHE[key] = (xx * math.cos(angle) + yy * math.sin(angle)) / \
            (w * abs(math.cos(angle)) + h * abs(math.sin(angle)))
    d = _RAKE_CACHE[key]
    band = np.exp(-((d - pos) ** 2) / (2 * (width / 2) ** 2))
    factor = 1.0 + strength * band - strength * 0.35 * (1 - band)
    out = np.clip(a * factor[:, :, None], 0, 255).astype(np.uint8)
    return Image.fromarray(out)


_RAKE_CACHE = {}
_VIG_CACHE = {}


def vignette(img, strength=0.22):
    a = np.asarray(img).astype(np.float32)
    h, w = a.shape[:2]
    key = (h, w, strength)
    if key not in _VIG_CACHE:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = np.sqrt(((xx - w/2) / (w * 0.72)) ** 2 + ((yy - h/2) / (h * 0.72)) ** 2)
        _VIG_CACHE[key] = 1.0 - strength * np.clip(d - 0.55, 0, 1) ** 1.5
    factor = _VIG_CACHE[key]
    return Image.fromarray(np.clip(a * factor[:, :, None], 0, 255).astype(np.uint8))


def vertical_gradient_palette(stops):
    """stops: [(t, hex), ...] t in 0..1 of plate height -> palette fn."""
    cols = [(t, hexc(c)) for t, c in stops]
    def fn(x, y, W, H, rng):
        t = y / max(1, H)
        for i in range(len(cols) - 1):
            if cols[i][0] <= t <= cols[i+1][0]:
                u = (t - cols[i][0]) / max(1e-6, cols[i+1][0] - cols[i][0])
                return mix(cols[i][1], cols[i+1][1], u)
        return cols[-1][1]
    return fn
