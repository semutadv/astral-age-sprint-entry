#!/usr/bin/env python3
"""
Astral Age: One Minute of Star Magic
------------------------------------
A fully procedural generator for a 64-second vertical pilot clip for an
80s New Age space-magic fantasy series. Every pixel and every note is made
by this program: nebula skies, starfields, chrome geometry, glowing sigils,
a hooded traveller, and a synth-pad score. No borrowed footage, art or music.

Run:  python3 make_video.py            -> writes video.mp4 next to this file
      python3 make_video.py --stills   -> writes the 8 judge-sample frames

Requires: numpy, Pillow, and ffmpeg on PATH (libx264 + aac).
"""

import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# --------------------------------------------------------------------------
# Format constants
# --------------------------------------------------------------------------
W, H = 720, 1280                 # vertical frame
FPS = 24
SCENE_LEN = 8.0                  # seconds per scene
N_SCENES = 8
TOTAL = SCENE_LEN * N_SCENES     # 64 seconds
BW, BH = 800, 1422               # oversized background canvas (pan / zoom)
SEED = 1986                      # the year this aesthetic peaked
HERE = os.path.dirname(os.path.abspath(__file__))

rng = np.random.default_rng(SEED)


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def pulse(t, period, phase=0.0):
    """A gentle 0..1 breathing wave."""
    return 0.5 + 0.5 * math.sin(2.0 * math.pi * (t / period + phase))


def screen(base, layer):
    """Screen-blend two RGB float arrays in 0..1."""
    return 1.0 - (1.0 - base) * (1.0 - layer)


def vgrad(w, h, stops):
    """Vertical gradient as an (h, w, 3) float array. stops: [(pos, (r,g,b))]."""
    ys = np.linspace(0.0, 1.0, h)
    cols = np.zeros((h, 3), dtype=np.float64)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        m = (ys >= p0) & (ys <= p1)
        t = (ys[m] - p0) / max(p1 - p0, 1e-9)
        for ch in range(3):
            cols[m, ch] = lerp(c0[ch], c1[ch], t)
    cols[ys < stops[0][0]] = stops[0][1]
    cols[ys > stops[-1][0]] = stops[-1][1]
    return np.repeat(cols[:, None, :], w, axis=1)


def add_blob(img, cx, cy, radius, color, strength):
    """Alpha-mix a soft radial blob into a float image (0..1)."""
    h, w, _ = img.shape
    x0, x1 = max(0, int(cx - radius)), min(w, int(cx + radius))
    y0, y1 = max(0, int(cy - radius)), min(h, int(cy + radius))
    if x0 >= x1 or y0 >= y1:
        return img
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / float(radius * radius)
    fall = np.exp(-d2 * 2.6) * strength
    col = np.array(color, dtype=np.float64) / 255.0 * 0.62
    patch = img[y0:y1, x0:x1]
    img[y0:y1, x0:x1] = patch * (1 - fall[:, :, None]) + col[None, None, :] * fall[:, :, None]
    return img


def nebula_background(palette, seed, bands=False):
    """A deep-space nebula plate at BW x BH, returned as a PIL RGB image."""
    r = np.random.default_rng(seed)
    stops = [
        (0.00, tuple(v / 255.0 for v in palette["top"])),
        (0.45, tuple(v / 255.0 for v in palette["mid"])),
        (1.00, tuple(v / 255.0 for v in palette["low"])),
    ]
    img = vgrad(BW, BH, stops)
    if bands:
        # Horizontal strata of colour, like a retro airbrush sky.
        yy = np.linspace(0.0, 1.0, BH)[:, None, None]
        band = 0.5 + 0.5 * np.sin(yy * math.pi * 7.0 + 0.6)
        tint = np.array(palette["band"], dtype=np.float64) / 255.0
        img = screen(img, (band ** 3) * 0.16 * tint.reshape(1, 1, 3))
    for _ in range(22):
        cx, cy = r.uniform(0, BW), r.uniform(0, BH)
        radius = r.uniform(120, 430)
        color = palette["blobs"][int(r.integers(0, len(palette["blobs"])))]
        img = add_blob(img, cx, cy, radius, color, r.uniform(0.14, 0.38))
    # A few darker dust lanes for depth.
    for _ in range(8):
        cx, cy = r.uniform(0, BW), r.uniform(0, BH)
        radius = r.uniform(150, 320)
        img = add_blob(img, cx, cy, radius, (3, 2, 10), r.uniform(0.12, 0.30))
    arr = (np.clip(img, 0.0, 1.0) * 255.0).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def star_layer(seed, count=340, bright=26):
    """Transparent starfield plate at BW x BH (RGBA)."""
    r = np.random.default_rng(seed)
    img = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for _ in range(count):
        x, y = r.uniform(0, BW), r.uniform(0, BH)
        rad = r.uniform(0.6, 1.9)
        a = int(r.uniform(70, 200))
        tint = [(255, 255, 255), (190, 220, 255), (255, 230, 200)][int(r.integers(0, 3))]
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=tint + (a,))
    for _ in range(bright):
        x, y = r.uniform(0, BW), r.uniform(0, BH)
        s = r.uniform(4, 9)
        col = (235, 245, 255, 230)
        d.line([x - s, y, x + s, y], fill=col, width=1)
        d.line([x, y - s, x, y + s], fill=col, width=1)
        d.ellipse([x - 1.6, y - 1.6, x + 1.6, y + 1.6], fill=(255, 255, 255, 255))
    return img


def glow_sprite(size=256, color=(255, 255, 255)):
    """A soft radial glow disc (RGBA), white-hot centre fading out."""
    yy, xx = np.mgrid[0:size, 0:size]
    c = (size - 1) / 2.0
    d2 = ((xx - c) ** 2 + (yy - c) ** 2) / (c * c)
    alpha = np.exp(-d2 * 3.2)
    alpha = (alpha * 255).astype(np.uint8)
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    arr[:, :, 0], arr[:, :, 1], arr[:, :, 2] = color
    arr[:, :, 3] = alpha
    return Image.fromarray(arr, "RGBA")


GLOW_WHITE = glow_sprite(256, (255, 255, 255))


def paste_glow(base, center, diameter, color, strength=1.0):
    """Composite a coloured glow onto a PIL RGB/RGBA image in place."""
    spr = glow_sprite(256, color)
    if diameter != 256:
        spr = spr.resize((diameter, diameter), Image.BILINEAR)
    if strength < 1.0:
        a = spr.getchannel("A").point(lambda v: int(v * strength))
        spr.putalpha(a)
    x = int(center[0] - diameter / 2)
    y = int(center[1] - diameter / 2)
    base.alpha_composite(spr, (x, y)) if base.mode == "RGBA" else \
        base.paste(spr, (x, y), spr)
    return base


# --------------------------------------------------------------------------
# Chrome: the 80s horizontal-band metal look
# --------------------------------------------------------------------------
CHROME_STOPS = [
    (0.00, (170, 218, 255)),
    (0.30, (244, 250, 255)),
    (0.44, (96, 148, 224)),
    (0.50, (255, 128, 222)),
    (0.57, (64, 44, 128)),
    (0.78, (30, 20, 72)),
    (1.00, (12, 8, 34)),
]

CHROME_WARM = [
    (0.00, (255, 236, 190)),
    (0.30, (255, 250, 230)),
    (0.44, (255, 178, 92)),
    (0.50, (255, 120, 160)),
    (0.57, (150, 64, 110)),
    (0.78, (70, 30, 80)),
    (1.00, (26, 10, 44)),
]


def _band_color(stops, y):
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if p0 <= y <= p1:
            t = (y - p0) / max(p1 - p0, 1e-9)
            return tuple(lerp(c0[i], c1[i], t) for i in range(3))
    return stops[-1][1]


def chrome_fill(mask, stops=CHROME_STOPS, shade_lr=None):
    """Fill an L-mode mask with horizontal chrome bands -> RGBA image."""
    bbox = mask.getbbox()
    if bbox is None:
        return Image.new("RGBA", mask.size, (0, 0, 0, 0))
    w, h = mask.size
    top, bot = bbox[1], bbox[3]
    span = max(bot - top - 1, 1)
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    m = np.asarray(mask).astype(np.float64) / 255.0
    for row in range(top, bot):
        col = _band_color(stops, (row - top) / span)
        arr[row, :, 0], arr[row, :, 1], arr[row, :, 2] = col
    if shade_lr is not None:
        cx, half = shade_lr
        xs = np.linspace(0, w - 1, w)
        shade = 1.0 - 0.38 * (np.abs(xs - cx) / max(half, 1)) ** 2
        arr[:, :, :3] = (arr[:, :, :3] * shade[None, :, None]).astype(np.uint8)
    arr[:, :, 3] = (m * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def chrome_sphere(diameter, stops=CHROME_STOPS):
    """A chrome sphere with a specular highlight."""
    pad = 4
    size = diameter + pad * 2
    mask = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse([pad, pad, pad + diameter, pad + diameter], fill=255)
    img = chrome_fill(mask, stops)
    # Edge darkening for roundness.
    yy, xx = np.mgrid[0:size, 0:size]
    c = (size - 1) / 2.0
    r2 = ((xx - c) ** 2 + (yy - c) ** 2) / (c * c)
    arr = np.asarray(img).astype(np.float64)
    arr[:, :, :3] *= (1.0 - 0.34 * np.clip(r2, 0, 1) ** 2)[:, :, None]
    img = Image.fromarray(arr.astype(np.uint8), "RGBA")
    spec = glow_sprite(128, (255, 255, 255))
    spec = spec.resize((int(diameter * 0.42),) * 2, Image.BILINEAR)
    img.alpha_composite(spec, (int(size * 0.22), int(size * 0.14)))
    return img


# --------------------------------------------------------------------------
# Sigils: original invented glyphs on concentric rings
# --------------------------------------------------------------------------
# Fourteen invented runes, each a handful of strokes inside a 20x28 box.
# They are this program's own alphabet; they spell nothing in any real script.
GLYPHS = [
    [(10, 2, 10, 26), (3, 9, 17, 9)],
    [(4, 26, 10, 4), (10, 4, 16, 26)],
    [(10, 2, 10, 26), (10, 12, 17, 5), (10, 12, 3, 5)],
    [(4, 4, 16, 4), (16, 4, 16, 16), (16, 16, 4, 16), (4, 16, 4, 26)],
    [(10, 26, 10, 8), (3, 15, 10, 8), (17, 15, 10, 8)],
    [(5, 2, 5, 26), (5, 14, 15, 14), (15, 14, 15, 26)],
    [(17, 2, 3, 14), (3, 14, 17, 26)],
    [(10, 2, 3, 26), (10, 2, 17, 26), (10, 12, 10, 12)],
    [(4, 8, 16, 8), (16, 8, 10, 22), (10, 22, 4, 8)],
    [(10, 2, 10, 18), (4, 22, 16, 22), (6, 26, 14, 26)],
    [(3, 26, 10, 2), (10, 2, 17, 26), (5, 17, 15, 17)],
    [(10, 4, 10, 24), (4, 10, 16, 10), (4, 18, 16, 18)],
    [(16, 2, 6, 12), (6, 12, 16, 22), (16, 22, 6, 26)],
    [(4, 2, 4, 26), (4, 2, 14, 12), (14, 12, 4, 22)],
]


def sigil_sprite(size, color, seed=7, rings=3, glyph_count=10, core="triangle"):
    """A glowing magic circle: rings, ticks, invented runes, a core figure."""
    S = size * 2  # supersample, downscale for smoothness
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = S / 2.0
    r_out = S * 0.485
    lw = max(2, S // 90)
    d.ellipse([c - r_out, c - r_out, c + r_out, c + r_out],
              outline=color + (255,), width=lw)
    if rings >= 2:
        r2 = r_out * 0.86
        d.ellipse([c - r2, c - r2, c + r2, c + r2],
                  outline=color + (200,), width=max(1, lw - 1))
    if rings >= 3:
        r3 = r_out * 0.60
        d.ellipse([c - r3, c - r3, c + r3, c + r3],
                  outline=color + (170,), width=max(1, lw - 1))
    # Tick ring.
    for i in range(60):
        a = 2 * math.pi * i / 60
        r1 = r_out * (0.90 if i % 5 else 0.86)
        x0, y0 = c + r1 * math.cos(a), c + r1 * math.sin(a)
        x1, y1 = c + r_out * 0.985 * math.cos(a), c + r_out * 0.985 * math.sin(a)
        d.line([x0, y0, x1, y1], fill=color + (190,), width=max(1, lw - 2))
    # Invented runes around the ring, each rotated to face outward.
    r = np.random.default_rng(seed)
    rr = r_out * 0.73
    gs = S * 0.052
    for i in range(glyph_count):
        a = 2 * math.pi * i / glyph_count + 0.31
        gx, gy = c + rr * math.cos(a), c + rr * math.sin(a)
        glyph = GLYPHS[int(r.integers(0, len(GLYPHS)))]
        ca, sa = math.cos(a + math.pi / 2), math.sin(a + math.pi / 2)
        for (x0, y0, x1, y1) in glyph:
            pts = []
            for (px, py) in ((x0, y0), (x1, y1)):
                lx, ly = (px - 10) * gs / 20.0, (py - 14) * gs / 20.0
                pts += [gx + lx * ca - ly * sa, gy + lx * sa + ly * ca]
            d.line(pts, fill=color + (235,), width=max(1, lw - 1))
    # Core figure.
    rc = r_out * 0.44
    if core == "triangle":
        pts = []
        for k in range(3):
            a = -math.pi / 2 + 2 * math.pi * k / 3
            pts += [c + rc * math.cos(a), c + rc * math.sin(a)]
        d.polygon(pts, outline=color + (230,), width=lw)
        pts2 = []
        for k in range(3):
            a = math.pi / 2 + 2 * math.pi * k / 3
            pts2 += [c + rc * 0.8 * math.cos(a), c + rc * 0.8 * math.sin(a)]
        d.polygon(pts2, outline=color + (150,), width=max(1, lw - 1))
    elif core == "star":
        pts = []
        for k in range(10):
            a = -math.pi / 2 + math.pi * k / 5
            rad = rc if k % 2 == 0 else rc * 0.45
            pts += [c + rad * math.cos(a), c + rad * math.sin(a)]
        d.polygon(pts, outline=color + (230,), width=lw)
    d.ellipse([c - S * 0.02, c - S * 0.02, c + S * 0.02, c + S * 0.02],
              fill=color + (255,))
    img = img.resize((size, size), Image.LANCZOS)
    glow = img.filter(ImageFilter.GaussianBlur(size // 22))
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(glow)
    out.alpha_composite(img)
    return out


# --------------------------------------------------------------------------
# The hooded traveller: an original cloaked silhouette with a glowing amulet
# --------------------------------------------------------------------------
FIGURE_W, FIGURE_H = 320, 680
BODY = [
    (160, 6), (196, 30), (210, 84), (204, 120),
    (238, 142), (262, 196), (272, 330), (280, 520), (292, 664),
    (28, 664), (40, 520), (48, 330), (58, 196), (82, 142),
    (116, 120), (110, 84), (124, 30),
]
ARM_RAISED = [(232, 148), (296, 62), (314, 52), (316, 70), (262, 170),
              (240, 178)]


def traveller(pose="stand"):
    """RGBA layer (FIGURE_W x FIGURE_H): silhouette, rim light, amulet."""
    layer = Image.new("RGBA", (FIGURE_W, FIGURE_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # Chromatic rim: two ghosts of the robe, offset left and right.
    for dx, col in ((-4, (64, 220, 255, 110)), (4, (255, 92, 210, 110))):
        d.polygon([(x + dx, y) for (x, y) in BODY], fill=col)
    # Robe.
    d.polygon(BODY, fill=(15, 10, 34, 255))
    if pose == "raise":
        for dx, col in ((-3, (64, 220, 255, 100)), (3, (255, 92, 210, 100))):
            d.polygon([(x + dx, y) for (x, y) in ARM_RAISED], fill=col)
        d.polygon(ARM_RAISED, fill=(15, 10, 34, 255))
    # Hood shadow and faint star-eyes.
    d.ellipse([116, 34, 204, 130], fill=(5, 3, 14, 255))
    for ex in (146, 172):
        d.ellipse([ex - 3, 82, ex + 3, 88], fill=(150, 240, 255, 210))
    # Robe folds.
    for pts in ([(122, 300), (112, 640)], [(198, 300), (208, 640)],
                [(160, 268), (160, 640)]):
        d.line(pts, fill=(0, 0, 0, 70), width=7)
    # Hem trim, a thin line of starlight.
    d.line([(34, 656), (286, 656)], fill=(120, 230, 255, 130), width=3)
    # The amulet: a small gold sun at the chest.
    paste_glow(layer, (160, 214), 74, (255, 196, 92), 0.9)
    d.ellipse([153, 207, 167, 221], fill=(255, 224, 150, 255))
    d.ellipse([157, 211, 163, 217], fill=(255, 246, 210, 255))
    if pose == "raise":
        # The raised hand holds a crystal: a bright diamond of light.
        paste_glow(layer, (307, 46), 110, (170, 240, 255), 0.95)
        d.polygon([(307, 18), (322, 46), (307, 74), (292, 46)],
                  fill=(214, 248, 255, 255))
        d.polygon([(307, 30), (314, 46), (307, 60), (300, 46)],
                  fill=(255, 255, 255, 255))
    return layer


def place_figure(base, pose, height, cx, bottom, t=0.0, bob=0.0):
    fig = traveller(pose)
    scale = height / FIGURE_H
    fig = fig.resize((int(FIGURE_W * scale), height), Image.LANCZOS)
    x = int(cx - fig.width / 2)
    y = int(bottom - height + bob)
    base.alpha_composite(fig, (x, y))
    return (x, y, fig.width, height)


# --------------------------------------------------------------------------
# Chrome geometry: torus, pyramids, ringed planet
# --------------------------------------------------------------------------
def chrome_torus(diameter, ring_frac=0.34):
    mask = Image.new("L", (diameter, diameter), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse([0, 0, diameter - 1, diameter - 1], fill=255)
    inner = diameter * (1 - 2 * ring_frac)
    off = (diameter - inner) / 2
    d.ellipse([off, off, off + inner, off + inner], fill=0)
    img = chrome_fill(mask, shade_lr=(diameter / 2, diameter / 2))
    spec = glow_sprite(128, (255, 255, 255)).resize(
        (int(diameter * 0.4), int(diameter * 0.16)), Image.BILINEAR)
    img.alpha_composite(spec, (int(diameter * 0.28), int(diameter * 0.05)))
    return img


def chrome_pyramid(width, height, stops=CHROME_STOPS):
    mask = Image.new("L", (width, height), 0)
    d = ImageDraw.Draw(mask)
    d.polygon([(width / 2, 0), (width, height), (0, height)], fill=255)
    img = chrome_fill(mask, stops)
    arr = np.asarray(img).astype(np.float64)
    xs = np.linspace(0, 1, width)
    shade = np.where(xs[None, :] < 0.5, 1.0, 0.62)
    arr[:, :, :3] *= shade[:, :, None]
    edge = ImageDraw.Draw(img)
    edge.line([(width / 2, 0), (width, height)], fill=(220, 240, 255, 160),
              width=3)
    edge.line([(width / 2, 0), (0, height)], fill=(255, 200, 240, 120),
              width=3)
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def ringed_planet(diameter):
    """A chrome sphere with a wide luminous ring."""
    rw = int(diameter * 2.1)
    rh = int(diameter * 0.62)
    canvas = Image.new("RGBA", (rw, diameter + rh // 2 + 30), (0, 0, 0, 0))
    cx, cy = rw // 2, (diameter + rh // 2) // 2 + 10
    # Back half of the ring.
    back = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(back)
    bd.arc([cx - rw // 2, cy - rh // 2, cx + rw // 2, cy + rh // 2],
           start=180, end=360, fill=(170, 225, 255, 200), width=max(4, diameter // 26))
    bd.arc([cx - rw // 2 + 14, cy - rh // 2 + 5, cx + rw // 2 - 14, cy + rh // 2 - 5],
           start=180, end=360, fill=(255, 150, 225, 130), width=max(2, diameter // 60))
    canvas.alpha_composite(back)
    sph = chrome_sphere(diameter)
    canvas.alpha_composite(sph, (cx - diameter // 2, cy - diameter // 2))
    # Front half of the ring, passing before the planet.
    front = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    fd = ImageDraw.Draw(front)
    fd.arc([cx - rw // 2, cy - rh // 2, cx + rw // 2, cy + rh // 2],
           start=0, end=180, fill=(190, 235, 255, 230), width=max(4, diameter // 26))
    fd.arc([cx - rw // 2 + 14, cy - rh // 2 + 5, cx + rw // 2 - 14, cy + rh // 2 - 5],
           start=0, end=180, fill=(255, 170, 230, 150), width=max(2, diameter // 60))
    canvas.alpha_composite(front)
    return canvas


# --------------------------------------------------------------------------
# Scene plates: one nebula + starfield per scene, painted once
# --------------------------------------------------------------------------
PALETTES = [
    dict(top=(16, 8, 40), mid=(52, 20, 92), low=(10, 6, 28),
         blobs=[(255, 90, 200), (130, 80, 255), (40, 200, 220), (255, 170, 80)],
         band=(90, 60, 180)),
    dict(top=(10, 10, 44), mid=(44, 24, 96), low=(8, 6, 30),
         blobs=[(40, 200, 220), (130, 80, 255), (255, 90, 200), (80, 140, 255)],
         band=(90, 60, 180)),
    dict(top=(14, 8, 38), mid=(40, 16, 84), low=(10, 6, 26),
         blobs=[(255, 170, 80), (255, 90, 200), (130, 80, 255), (40, 200, 220)],
         band=(90, 60, 180)),
    dict(top=(8, 10, 48), mid=(36, 20, 88), low=(12, 6, 30),
         blobs=[(255, 90, 200), (80, 140, 255), (130, 80, 255), (40, 200, 220)],
         band=(255, 120, 200)),
    dict(top=(18, 8, 44), mid=(56, 22, 96), low=(10, 6, 28),
         blobs=[(40, 200, 220), (255, 90, 200), (130, 80, 255), (255, 170, 80)],
         band=(90, 60, 180)),
    dict(top=(8, 8, 40), mid=(30, 16, 74), low=(14, 8, 34),
         blobs=[(255, 90, 200), (80, 140, 255), (130, 80, 255)],
         band=(90, 60, 180)),
    dict(top=(12, 6, 36), mid=(48, 18, 88), low=(8, 4, 24),
         blobs=[(255, 170, 80), (255, 90, 200), (130, 80, 255), (220, 200, 255)],
         band=(90, 60, 180)),
    dict(top=(20, 10, 44), mid=(64, 26, 84), low=(40, 14, 40),
         blobs=[(255, 170, 80), (255, 120, 70), (255, 90, 200), (130, 80, 255)],
         band=(255, 140, 90)),
]

GOLD = (255, 205, 110)
CYAN = (130, 230, 255)
PINK = (255, 130, 220)
ICE = (190, 235, 255)

print("painting nebula plates...", flush=True)
BGS = [nebula_background(PALETTES[i], seed=SEED + 17 * i, bands=(i == 3))
       for i in range(N_SCENES)]
STARS = [star_layer(SEED + 101 * i, count=300 if i != 5 else 200)
         for i in range(N_SCENES)]

SIG_PORTAL = sigil_sprite(560, GOLD, seed=11, rings=3, glyph_count=12)
SIG_PORTAL_IN = sigil_sprite(420, CYAN, seed=23, rings=2, glyph_count=9)
SIG_BIG = sigil_sprite(520, GOLD, seed=31, rings=3, glyph_count=11, core="star")
SIG_BIG_IN = sigil_sprite(340, PINK, seed=41, rings=2, glyph_count=8)
SIG_SMALL = sigil_sprite(150, CYAN, seed=53, rings=2, glyph_count=7)
SIG_ORBIT = sigil_sprite(96, ICE, seed=67, rings=2, glyph_count=6, core="star")
SIG_RING = sigil_sprite(116, GOLD, seed=71, rings=2, glyph_count=7, core="star")


def frame_base(scene_idx, t):
    """Background plate with a slow push-in and parallax stars."""
    prog = t / SCENE_LEN
    zoom = 1.0 + 0.055 * prog
    cw, ch = BW / zoom, BH / zoom
    cx = BW / 2 + 16 * math.sin(prog * 2.2 + scene_idx * 1.7)
    cy = BH / 2 + 12 * math.cos(prog * 1.9 + scene_idx)
    x0 = min(max(cx - cw / 2, 0), BW - cw)
    y0 = min(max(cy - ch / 2, 0), BH - ch)
    img = BGS[scene_idx].crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch)))
    img = img.resize((W, H), Image.BILINEAR).convert("RGBA")
    sx = min(max(x0 * 1.35 - 20, 0), BW - cw)
    sy = min(max(y0 * 1.35 - 14, 0), BH - ch)
    stars = STARS[scene_idx].crop((int(sx), int(sy), int(sx + cw), int(sy + ch)))
    stars = stars.resize((W, H), Image.BILINEAR)
    tw = 0.82 + 0.18 * math.sin(t * 1.7 + scene_idx * 2.0)
    a = stars.getchannel("A").point(lambda v: int(v * tw))
    stars.putalpha(a)
    img.alpha_composite(stars)
    return img


def rot(img, angle_deg):
    return img.rotate(angle_deg, resample=Image.BILINEAR, expand=False)


def center_paste(base, sprite, cx, cy, scale_alpha=1.0):
    if scale_alpha < 1.0:
        sprite = sprite.copy()
        a = sprite.getchannel("A").point(lambda v: int(v * scale_alpha))
        sprite.putalpha(a)
    base.alpha_composite(sprite, (int(cx - sprite.width / 2),
                                  int(cy - sprite.height / 2)))


def ray_fan(cx, cy, length, count, angle0, spread, color, alpha):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k in range(count):
        a = angle0 + spread * k / max(count - 1, 1)
        wdt = 0.045
        pts = [(cx, cy),
               (cx + length * math.cos(a - wdt), cy + length * math.sin(a - wdt)),
               (cx + length * math.cos(a + wdt), cy + length * math.sin(a + wdt))]
        d.polygon(pts, fill=color + (alpha,))
    return layer.filter(ImageFilter.GaussianBlur(6))


# --------------------------------------------------------------------------
# Scenes 1-4
# --------------------------------------------------------------------------
def scene1(t):
    img = frame_base(0, t)
    cx, cy = 360, 452
    paste_glow(img, (cx, cy), 880, (150, 90, 255), 0.55 + 0.2 * pulse(t, 5.0))
    paste_glow(img, (cx, cy), 520, (255, 170, 90), 0.5 + 0.25 * pulse(t, 3.7))
    rays = ray_fan(cx, cy, 620, 12, math.radians(t * 4 - 90), 2 * math.pi,
                   (255, 240, 200), 30)
    img.alpha_composite(rays)
    center_paste(img, rot(SIG_PORTAL, t * 5.0), cx, cy)
    center_paste(img, rot(SIG_PORTAL_IN, -t * 7.0), cx, cy,
                 0.9 + 0.1 * pulse(t, 3.7))
    # Mist at the traveller's feet.
    mist = Image.new("RGBA", (W, 190), (0, 0, 0, 0))
    md = ImageDraw.Draw(mist)
    md.ellipse([-80, 40, W + 80, 210], fill=(190, 160, 255, 66))
    img.alpha_composite(mist.filter(ImageFilter.GaussianBlur(28)), (0, 1090))
    paste_glow(img, (360, 1246), 380, (120, 200, 255), 0.35)
    place_figure(img, "stand", 548, 360, 1256, t)
    return img


def scene2(t):
    img = frame_base(1, t)
    d = ImageDraw.Draw(img)
    # Temple pyramids.
    big = chrome_pyramid(560, 330)
    img.alpha_composite(big, (80, 806))
    left = chrome_pyramid(300, 190)
    img.alpha_composite(left, (18, 946))
    right = chrome_pyramid(300, 190)
    img.alpha_composite(right, (402, 946))
    paste_glow(img, (360, 1150), 620, (90, 200, 255), 0.30)
    # Floating chrome spheres, bobbing.
    for (sx, sy, dia, ph) in ((140, 300, 74, 0.0), (586, 262, 58, 2.1),
                              (540, 590, 44, 4.2)):
        sph = chrome_sphere(dia)
        bob = 12 * math.sin(t * 0.9 + ph)
        img.alpha_composite(sph, (int(sx - dia / 2), int(sy + bob - dia / 2)))
    # The great chrome torus, breathing; its heart-glow sits behind it.
    breathe = 1.0 + 0.012 * math.sin(t * 0.8)
    paste_glow(img, (360, 448), 250, (255, 150, 230),
               0.30 + 0.18 * pulse(t, 4.0))
    torus = chrome_torus(int(430 * breathe))
    center_paste(img, torus, 360, 448)
    center_paste(img, rot(SIG_SMALL, t * 9.0), 360, 168,
                 0.85 + 0.15 * pulse(t, 2.6))
    return img


def scene3(t):
    img = frame_base(2, t)
    paste_glow(img, (360, 1260), 560, (255, 170, 90), 0.22)
    place_figure(img, "raise", 786, 330, 1274, t)
    hx, hy = 498, 542          # the crystal, in canvas coordinates
    p = pulse(t, 2.8)
    paste_glow(img, (hx, hy), int(300 + 60 * p), (170, 240, 255), 0.55 + 0.4 * p)
    # Star-burst rays from the crystal.
    rays = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rays)
    for k in range(8):
        a = math.radians(k * 45 + t * 6)
        ln = 96 + 44 * ((k % 2) + p)
        rd.line([hx, hy, hx + ln * math.cos(a), hy + ln * math.sin(a)],
                fill=(220, 250, 255, 170), width=4)
    img.alpha_composite(rays)
    # Small sigils orbit the crystal.
    for k in range(3):
        a = math.radians(t * 42 + k * 120)
        ox, oy = hx + 138 * math.cos(a), hy + 138 * math.sin(a) * 0.82
        center_paste(img, rot(SIG_ORBIT, t * 20 + k * 40), ox, oy, 0.92)
    return img


def scene4(t):
    img = frame_base(3, t)
    # A small turning sigil, far away.
    center_paste(img, rot(SIG_SMALL, -t * 8.0), 138, 296, 0.8)
    # The chrome ringed planet.
    planet = ringed_planet(340)
    drift = 8 * math.sin(t * 0.35)
    img.alpha_composite(planet, (3, int(252 + drift)))
    paste_glow(img, (360, 500), 440, (120, 170, 255), 0.30)
    # A comet crosses the upper sky.
    prog = (t % SCENE_LEN) / SCENE_LEN
    hx = 90 + prog * 560
    hy = 168 + prog * 168
    tail = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(tail)
    td.polygon([(hx, hy), (hx - 190, hy - 64), (hx - 176, hy - 26)],
               fill=(170, 225, 255, 130))
    img.alpha_composite(tail.filter(ImageFilter.GaussianBlur(3)))
    paste_glow(img, (hx, hy), 120, (200, 240, 255), 0.9)
    d = ImageDraw.Draw(img)
    d.ellipse([hx - 7, hy - 7, hx + 7, hy + 7], fill=(255, 255, 255, 255))
    # A small chrome moon low in the frame.
    moon = chrome_sphere(96)
    img.alpha_composite(moon, (566, 1018))
    paste_glow(img, (614, 1066), 190, (255, 150, 220), 0.28)
    return img


# --------------------------------------------------------------------------
# Scenes 5-8
# --------------------------------------------------------------------------
def reaching_hand():
    """A robed arm and an elegant hand reaching up into the sigil's ring."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ink = (13, 9, 32, 255)
    # Robe sleeve: a great cone rising from the lower-left corner.
    d.polygon([(0, 1280), (0, 1000), (286, 824), (428, 872), (338, 1012),
               (196, 1280)], fill=ink)
    d.line([(286, 824), (428, 872)], fill=(255, 205, 110, 220), width=7)
    # Fingers first (they start behind the palm), each two segments.
    fingers = [
        [(452, 672), (472, 570), (484, 522)],
        [(428, 664), (437, 550), (445, 500)],
        [(404, 666), (402, 568), (405, 524)],
        [(382, 680), (371, 602), (367, 564)],
    ]
    thumb = [(384, 736), (330, 694), (304, 642)]
    for dx, col, wd in ((-3, (64, 220, 255, 90), 20), (3, (255, 92, 210, 90), 20),
                        (0, ink, 17)):
        for f in fingers + [thumb]:
            pts = [(x + dx, y) for (x, y) in f]
            d.line(pts, fill=col, width=wd, joint="curve")
            for (x, y) in pts[1:]:
                d.ellipse([x + dx - wd / 2, y - wd / 2, x + dx + wd / 2,
                           y + wd / 2], fill=col)
    # Palm.
    d.polygon([(366, 730), (372, 660), (398, 640), (458, 646), (492, 690),
               (486, 762), (440, 800), (392, 788)], fill=ink)
    return layer


def scene5(t):
    img = frame_base(4, t)
    paste_glow(img, (450, 470), 760, (150, 90, 255), 0.5)
    center_paste(img, rot(SIG_BIG, t * 6.0), 450, 470)
    center_paste(img, rot(SIG_BIG_IN, -t * 9.0), 450, 470,
                 0.9 + 0.1 * pulse(t, 3.1))
    img.alpha_composite(reaching_hand())
    # Starlight gathers at the middle fingertip.
    p = pulse(t, 2.4)
    paste_glow(img, (445, 500), int(120 + 50 * p), (220, 250, 255), 0.6 + 0.4 * p)
    center_paste(img, rot(SIG_ORBIT, -t * 16.0), 128, 300, 0.85)
    center_paste(img, rot(SIG_ORBIT, t * 13.0), 618, 1030, 0.8)
    return img


def grid_floor(horizon, t, line_a=(90, 220, 255), line_b=(255, 110, 220),
               speed=0.55):
    """A retro perspective grid from the horizon to the frame's foot."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rectangle([0, horizon, W, H], fill=(16, 7, 30, 205))
    vx = W / 2
    for i in range(-12, 13):
        d.line([vx + i * 92, H, vx + i * 7, horizon],
               fill=line_a + (130,), width=2)
    phase = (t * speed) % 1.0
    for k in range(14):
        p = (k + phase) / 14.0
        y = horizon + (H - horizon) * (p ** 2.3)
        a = int(50 + 130 * p)
        d.line([0, y, W, y], fill=line_b + (a,), width=2 if p < 0.7 else 3)
    return layer


def moon(cx, cy, r, tint=(228, 238, 255)):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=tint + (255,))
    for (ox, oy, orr) in ((-0.3, -0.15, 0.22), (0.25, 0.3, 0.16),
                          (0.05, -0.42, 0.12)):
        d.ellipse([cx + (ox - orr) * r, cy + (oy - orr) * r,
                   cx + (ox + orr) * r, cy + (oy + orr) * r],
                  fill=(178, 190, 224, 90))
    return layer


def scene6(t):
    img = frame_base(5, t)
    paste_glow(img, (196, 296), 300, (200, 220, 255), 0.5)
    img.alpha_composite(moon(196, 296, 56))
    paste_glow(img, (524, 214), 210, (200, 220, 255), 0.45)
    img.alpha_composite(moon(524, 214, 38))
    # A jagged ridge of dark mountains.
    d = ImageDraw.Draw(img)
    ridge = [(0, 742), (0, 690), (90, 648), (170, 700), (258, 630), (330, 692),
             (420, 644), (505, 700), (590, 652), (660, 698), (720, 668),
             (720, 742)]
    d.polygon(ridge, fill=(9, 5, 24, 255))
    d.line(ridge[1:-1], fill=(120, 230, 255, 150), width=2)
    img.alpha_composite(grid_floor(742, t))
    paste_glow(img, (360, 742), 560, (255, 140, 220), 0.30)
    bob = 4.0 * math.sin(t * 2.4)
    place_figure(img, "stand", 302, 360, 1156, t, bob=bob)
    paste_glow(img, (360, 1164), 220, (120, 220, 255), 0.30)
    return img


def scene7(t):
    img = frame_base(6, t)
    cx, cy = 360, 556
    ring_r = 252
    rot_a = math.radians(t * 5.0)
    positions = []
    for k in range(8):
        a = rot_a + 2 * math.pi * k / 8
        positions.append((cx + ring_r * math.cos(a), cy + ring_r * math.sin(a)))
    # Beams converge from the ring into the core.
    beams = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beams)
    for (x, y) in positions:
        bd.line([x, y, cx, cy], fill=(255, 230, 170, 95), width=15)
    img.alpha_composite(beams.filter(ImageFilter.GaussianBlur(5)))
    p = pulse(t, 2.2)
    paste_glow(img, (cx, cy), int(640 + 90 * p), (255, 214, 130), 0.55 + 0.3 * p)
    paste_glow(img, (cx, cy), 330, (255, 255, 244), 0.75)
    for k, (x, y) in enumerate(positions):
        center_paste(img, rot(SIG_RING, t * 14 + k * 30), x, y, 0.95)
    # Rising sparks of starlight.
    d = ImageDraw.Draw(img)
    for i in range(42):
        x = (i * 97 + 31) % W
        y = H - ((t * 62 + i * 173) % (H + 60)) + 30
        a = int(90 + 120 * (0.5 + 0.5 * math.sin(t * 3 + i)))
        d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 240, 200, a))
    place_figure(img, "stand", 252, 360, 1258, t)
    return img


def star_sun_sprite():
    """A chrome star-sun: sixteen points, the long one reaching up."""
    S = 760
    mask = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(mask)
    c = S / 2
    pts = []
    for k in range(16):
        a = -math.pi / 2 + math.pi * k / 8
        if k % 2 == 0:
            rad = S * 0.30
            if k == 0:
                rad = S * 0.485      # the upward ray
            elif k == 8:
                rad = S * 0.36
        else:
            rad = S * 0.155
        pts += [c + rad * math.cos(a), c + rad * math.sin(a)]
    d.polygon(pts, fill=255)
    return chrome_fill(mask, CHROME_WARM)


def scene8(t):
    img = frame_base(7, t)
    horizon = 806
    center_paste(img, star_sun_sprite(), 360, horizon)
    sun = chrome_sphere(296, CHROME_WARM)
    img.alpha_composite(sun, (360 - 148, horizon - 148))
    paste_glow(img, (360, horizon), 940, (255, 160, 80), 0.42 + 0.12 * pulse(t, 4.4))
    img.alpha_composite(grid_floor(horizon, t, line_a=(255, 190, 110),
                                     line_b=(255, 110, 190), speed=0.35))
    paste_glow(img, (360, horizon), 520, (255, 190, 100), 0.35)
    place_figure(img, "stand", 516, 360, 1248, t)
    return img


SCENES = [scene1, scene2, scene3, scene4, scene5, scene6, scene7, scene8]
FADE = 0.6


def render_frame(f):
    t = f / FPS
    si = min(int(t // SCENE_LEN), N_SCENES - 1)
    lt = t - si * SCENE_LEN
    img = SCENES[si](lt)
    if lt > SCENE_LEN - FADE and si < N_SCENES - 1:
        nxt = SCENES[si + 1](lt - (SCENE_LEN - FADE))
        a = smooth((lt - (SCENE_LEN - FADE)) / FADE)
        img = Image.blend(img.convert("RGB"), nxt.convert("RGB"), a)
        return img
    return img.convert("RGB")


# --------------------------------------------------------------------------
# The score: original synth pads and a sparse arpeggio, all from numpy
# --------------------------------------------------------------------------
SR = 44100
CHORDS = [
    [130.81, 164.81, 196.00, 246.94, 293.66],          # Cmaj9
    [110.00, 164.81, 196.00, 246.94, 261.63],          # Am9
    [87.31, 130.81, 164.81, 196.00, 220.00],           # Fmaj9
    [98.00, 146.83, 196.00, 246.94, 293.66],           # Gadd9
    [82.41, 123.47, 146.83, 185.00, 196.00],           # Em9
    [110.00, 164.81, 196.00, 246.94, 261.63],          # Am9
    [87.31, 130.81, 164.81, 196.00, 220.00, 329.63],   # Fmaj9, lit
    [130.81, 164.81, 196.00, 246.94, 293.66, 392.00],  # Cmaj9, home
]
PENTA = [523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]


def pad_segment(freqs, seconds, root):
    """One chord as a slowly breathing stack of sine partials."""
    n = int(seconds * SR)
    tt = np.arange(n) / SR
    env = np.ones(n)
    atk = int(2.4 * SR)
    rel = int(2.4 * SR)
    env[:atk] = np.linspace(0, 1, atk) ** 1.6
    env[-rel:] = np.linspace(1, 0, rel) ** 1.6
    out = np.zeros(n)
    for j, f in enumerate(freqs):
        voice = np.zeros(n)
        for harm, amp in ((1, 1.0), (2, 0.42), (3, 0.16), (4, 0.06)):
            voice += amp * np.sin(2 * np.pi * f * harm * tt
                                  + 0.35 * np.sin(2 * np.pi * 0.05 * tt + j))
        out += voice * (0.16 / (1 + 0.12 * j))
    out += 0.30 * np.sin(2 * np.pi * root * tt)         # sub root
    lfo = 1.0 + 0.13 * np.sin(2 * np.pi * 0.09 * tt)
    return out * env * lfo


def make_audio(path):
    total_n = int(TOTAL * SR)
    mix = np.zeros(total_n + int((SCENE_LEN + 2.4) * SR))  # room for tails
    for i, chord in enumerate(CHORDS):
        seg = pad_segment(chord, SCENE_LEN + 2.4, chord[0] / 2)
        start = int(i * SCENE_LEN * SR)
        mix[start:start + len(seg)] += seg
    # Sparse arpeggio sparkle, a slow walk up and down the pentatonic ladder.
    walk = [0, 2, 4, 5, 4, 3, 1, 2, 4, 5, 3, 2]
    step = 0
    tt = np.arange(int(1.6 * SR)) / SR
    pluck_env = np.exp(-tt / 0.45)
    for beat in np.arange(1.2, TOTAL - 1.0, 0.8):
        f = PENTA[walk[step % len(walk)] % len(PENTA)]
        step += 1
        pluck = (np.sin(2 * np.pi * f * tt)
                 + 0.3 * np.sin(2 * np.pi * 2 * f * tt)) * pluck_env * 0.055
        s = int(beat * SR)
        mix[s:s + len(pluck)] += pluck
    mix = mix[:total_n]
    mix = np.tanh(mix * 1.15)
    peak = np.max(np.abs(mix)) or 1.0
    mix = mix / peak * 0.86
    fade = int(1.2 * SR)
    mix[:fade] *= np.linspace(0, 1, fade)
    mix[-fade:] *= np.linspace(1, 0, fade)
    delay = int(0.011 * SR)
    right = np.concatenate([np.zeros(delay), mix])[:total_n] * 0.92
    stereo = np.stack([mix, right], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def render_stills():
    outdir = "/tmp/astral-stills"
    os.makedirs(outdir, exist_ok=True)
    for i in range(N_SCENES):
        f = int((i + 0.5) * SCENE_LEN * FPS)
        img = render_frame(f)
        p = os.path.join(outdir, f"check-{i}.png")
        img.save(p)
        print("still", p, flush=True)


def render_video():
    wav = "/tmp/astral-audio.wav"
    print("synthesising score...", flush=True)
    make_audio(wav)
    out = os.path.join(HERE, "video.mp4")
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-",
        "-i", wav,
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", "-shortest", out,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    total_frames = int(TOTAL * FPS)
    for f in range(total_frames):
        frame = render_frame(f)
        proc.stdin.write(frame.tobytes())
        if f % 240 == 0:
            print(f"frame {f}/{total_frames}", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise SystemExit(f"ffmpeg failed with code {rc}")
    print("wrote", out, os.path.getsize(out), "bytes", flush=True)


if __name__ == "__main__":
    if "--stills" in sys.argv:
        render_stills()
    else:
        render_video()
