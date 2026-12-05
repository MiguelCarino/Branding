#!/usr/bin/env python3
"""Carino Systems test cards: wallpapers that are also measuring instruments.

    make_testcards.py                     every card at every canvas -> out/testcards/<W>x<H>/
    make_testcards.py --size 1920x1080    one canvas instead (repeatable)
    make_testcards.py --only color,chroma some cards (a name or part of one)
    make_testcards.py --dicom             the DICOM versions -> out/testcards/dicom/ (uncompressed)
                                          and out/testcards/dicom-rle/ (RLE Lossless)

What each card measures, and the ways to use it (desktop, monitor and DICOM QC,
transcoding, frame interpolation, scaling) are in TESTCARDS.md, next to this file.

Unlike the wallpapers, nothing here is dithered, lit or blended: every test
patch is the exact code value written on it, so a card only works shown 1:1,
at its own size, with no scaling. The brand lives in the header strip; the
uniformity fields carry nothing at all.

Same dependencies and fonts as make_meet.py (see its docstring for the
container command); --dicom also needs pydicom.
"""
import argparse
import colorsys
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_wallpapers as W    # noqa: E402
import make_meet as M          # noqa: E402
from make_wallpapers import Text, MONO   # noqa: E402

OUT = os.path.join(W.OUT, "testcards")
SIZES = M.CANVASES + [(4096, 2160)]          # every Meet canvas, plus DCI 4K
# 1 MP, a 3 MP portrait diagnostic display, a 5 MP mammography display
DICOM_SIZES = [(1024, 1024), (1536, 2048), (2048, 2560)]


def c8(v):
    """An 8-bit code value as the card's 0..1 fraction."""
    return v / 255.0


def hexf(h):
    return np.array(W.rgb8(h), np.float32) / 255.0


BLACK, WHITE = 0.0, 1.0
FIELD, RULE = hexf("#050505"), hexf("#262626")
SEC, MUTED = hexf("#a3a3a3"), hexf("#8a8a8a")
GOLDF = hexf(W.GOLD)
PRIMARIES = [("white", (1, 1, 1)), ("yellow", (1, 1, 0)), ("cyan", (0, 1, 1)), ("green", (0, 1, 0)),
             ("magenta", (1, 0, 1)), ("red", (1, 0, 0)), ("blue", (0, 0, 1)), ("black", (0, 0, 0))]

# The classic 24-patch colour chart, as commonly published sRGB approximations
# (D65, 8-bit). Close enough to judge a display by eye, not to calibrate one.
CHART = [
    ("dark skin", (115, 82, 68)), ("light skin", (194, 150, 130)), ("blue sky", (98, 122, 157)),
    ("foliage", (87, 108, 67)), ("blue flower", (133, 128, 177)), ("bluish green", (103, 189, 170)),
    ("orange", (214, 126, 44)), ("purplish blue", (80, 91, 166)), ("moderate red", (193, 90, 99)),
    ("purple", (94, 60, 108)), ("yellow green", (157, 188, 64)), ("orange yellow", (224, 163, 46)),
    ("blue", (56, 61, 150)), ("green", (70, 148, 73)), ("red", (175, 54, 60)),
    ("yellow", (231, 199, 31)), ("magenta", (187, 86, 149)), ("cyan", (8, 133, 161)),
    ("white 9.5", (243, 243, 242)), ("neutral 8", (200, 200, 200)), ("neutral 6.5", (160, 160, 160)),
    ("neutral 5", (122, 122, 121)), ("neutral 3.5", (85, 85, 85)), ("black 2", (52, 52, 52)),
]


# ---- geometry: rectangles are (x0, y0, x1, y1) in whole pixels, x1/y1 exclusive
def split(a, fracs, axis):
    x0, y0, x1, y1 = a
    n = (y1 - y0) if axis == "y" else (x1 - x0)
    s = np.cumsum([0.0] + list(fracs))
    cuts = [int(round(v / s[-1] * n)) for v in s]
    if axis == "y":
        return [(x0, y0 + cuts[i], x1, y0 + cuts[i + 1]) for i in range(len(fracs))]
    return [(x0 + cuts[i], y0, x0 + cuts[i + 1], y1) for i in range(len(fracs))]


def grid(a, cols, rows):
    return [c for r in split(a, [1] * rows, "y") for c in split(r, [1] * cols, "x")]


def inset(a, p):
    p = int(round(p))
    return (a[0] + p, a[1] + p, a[2] - p, a[3] - p)


def square(a):
    """The largest square centred in a."""
    x0, y0, x1, y1 = a
    s = min(x1 - x0, y1 - y0)
    x, y = x0 + (x1 - x0 - s) // 2, y0 + (y1 - y0 - s) // 2
    return (x, y, x + s, y + s)


def wide(a):
    return (a[2] - a[0]) >= (a[3] - a[1])


def size(a):
    return a[2] - a[0], a[3] - a[1]


# ---- the card ----------------------------------------------------------------
class Card:
    """An image in 0..1 fractions of full scale (8-bit: x255, 12-bit: x4095)
    plus the text and mark helpers of the wallpapers."""

    def __init__(self, w, h, bg=0.0):
        self.W, self.H = w, h
        self.img = np.empty((h, w, 3), np.float32)
        self.img[:] = bg
        self.cv = W.Canvas(w, h)
        self.queue = []
        self.s = min(w, h)
        self.yy, self.xx = np.mgrid[0:h, 0:w].astype(np.float32)

    def fill(self, a, c):
        x0, y0, x1, y1 = a
        self.img[max(0, y0):y1, max(0, x0):x1] = c

    def put(self, a, v):
        """Write an array (h, w) or (h, w, 3) of fractions into rectangle a."""
        x0, y0, x1, y1 = a
        v = np.asarray(v, np.float32)
        self.img[y0:y1, x0:x1] = v if v.ndim == 3 else v[..., None]

    def coords(self, a):
        """Pixel-centre coordinates relative to a's corner: (x, y), each (h, w)."""
        x0, y0, x1, y1 = a
        return self.xx[y0:y1, x0:x1] - x0 + 0.5, self.yy[y0:y1, x0:x1] - y0 + 0.5

    def over(self, cov, c):
        self.img += (np.asarray(c, np.float32) - self.img) * cov[..., None]

    def text(self, s, x, base, px, c, anchor="l", weight=500, tracking=0.04, clip=None):
        """Queue a label; flush() draws every queued label of a colour (and clip
        rectangle) in one pass."""
        t = Text(s, MONO, max(7.0, px), weight, tracking)
        c = tuple(np.atleast_1d(np.asarray(c, np.float32)).tolist())
        self.queue.append((t, x, base, anchor, c if len(c) == 3 else c * 3, clip))
        return t

    def fit_text(self, s, a, px, c, anchor="l", margin=0.06):
        """A label at the bottom of a, shrunk until it fits a's width less a
        margin each side."""
        w, _ = size(a)
        room = w * (1 - 2 * margin)
        t = Text(s, MONO, px, 500, 0.04)
        if t.w > room:
            px = max(7.0, px * room / max(1.0, t.w))
        x = {"l": a[0] + margin * w, "c": (a[0] + a[2]) / 2, "r": a[2] - margin * w}[anchor]
        return self.text(s, x, a[3] - 0.45 * px, px, c, anchor)

    def flush(self):
        by = {}
        for t, x, base, anchor, c, clip in self.queue:
            by.setdefault((c, clip), []).append((t, x, base, anchor))
        for (c, clip), items in by.items():
            def draw(cr, items=items, clip=clip):
                if clip:
                    cr.rectangle(clip[0], clip[1], clip[2] - clip[0], clip[3] - clip[1])
                    cr.clip()
                for t, x, base, anchor in items:
                    t.path(cr, x, base, anchor)
                cr.fill()
            self.over(self.cv.mask(draw), c)
        self.queue = []


def contrast(v):
    """Black or white, whichever reads on a background of value v."""
    return BLACK if np.mean(v) > 0.45 else WHITE


# ---- frame and header -----------------------------------------------------------
def frame(k, header=None):
    """The overscan frame: black band, its outermost pixel white, ticks every 1 %
    of the side (long at 5 % and 10 %). Then the header strip with the lockup.
    Returns the test area inside both."""
    e = max(8, int(round(0.014 * k.s)))
    k.fill((0, 0, k.W, k.H), BLACK)
    t = k.img
    for n, horizontal in ((k.W, True), (k.H, False)):
        for i in range(1, 100):
            p = int(round(i * n / 100.0))
            ln = e if i % 10 == 0 else (int(0.65 * e) if i % 5 == 0 else int(0.35 * e))
            if horizontal:
                t[:ln, p] = WHITE
                t[k.H - ln:, p] = WHITE
            else:
                t[p, :ln] = WHITE
                t[p, k.W - ln:] = WHITE
    t[0, :] = t[-1, :] = WHITE
    t[:, 0] = t[:, -1] = WHITE
    area = (e, e, k.W - e, k.H - e)
    if header is None:
        return area
    hh = max(30, int(round(0.05 * k.s)))
    head = (area[0], area[1], area[2], area[1] + hh)
    k.fill(head, FIELD)
    k.fill((head[0], head[3] - 1, head[2], head[3]), RULE)
    m = 0.62 * hh
    x0 = head[0] + 0.45 * hh
    lock_end = lockup(k, x0, head[1] + hh / 2, m)
    room = head[2] - 0.45 * hh - lock_end - 0.6 * hh
    note = f"{header} · {k.W}×{k.H} · sRGB · show 1:1"
    px = 0.30 * hh
    for s in (note, f"{header} · {k.W}×{k.H}", f"{k.W}×{k.H}"):
        if Text(s, MONO, px, 500, 0.04).w <= room:
            k.text(s, head[2] - 0.45 * hh, head[1] + hh / 2 + 0.36 * px, px, SEC, "r")
            break
    return (area[0], head[3], area[2], area[3])


def lockup(k, x, cy, m):
    """The lockup's coverage put straight onto the card (PROMPT 3.4 geometry)."""
    a, b, size_ = W._lockup_words(m)
    bx = x - W.INK[0] / 100 * m
    mark, _ = W.mark_cov(k.cv, bx + m / 2, cy, m)
    tx = bx + W.INK[1] / 100 * m + 0.363 * m - a.ink_x
    base = cy + 0.35 * size_
    gold = np.maximum(mark, k.cv.mask(lambda cr: (a.path(cr, tx, base), cr.fill())))
    white = k.cv.mask(lambda cr: (b.path(cr, tx + a.adv, base), cr.fill()))
    k.over(gold, GOLDF)
    k.over(white, WHITE)
    return tx + a.adv + b.ink_x + b.ink_w


# ---- building blocks --------------------------------------------------------------
def bars(k, a, level):
    for (_, c), r in zip(PRIMARIES, split(a, [1] * 8, "x")):
        k.fill(r, np.array(c, np.float32) * level)


def steps(k, a, n, label=True):
    cells = split(a, [1] * n, "x")
    px = min(0.28 * size(a)[1], 0.30 * size(cells[0])[0])
    for i, r in enumerate(cells):
        v = c8(round(255 * i / (n - 1)))
        k.fill(r, v)
        if label:
            k.fit_text(f"{round(100 * i / (n - 1))}%", r, px, contrast(v), "c")


def ramp(k, a, rgb, lo=0.0, hi=1.0, levels=None, vertical=False):
    """A ramp from lo to hi. Without levels, every 8-bit code between them gets
    an equal share of the width (as long as the ramp is wide enough), so
    banding in the output is the pipeline's, not the card's."""
    x, y = k.coords(a)
    w, h = size(a)
    t = (y / h) if vertical else (x / w)
    if levels:
        t = np.minimum(np.floor(t * levels), levels - 1) / (levels - 1)
        v = lo + (hi - lo) * t
    else:
        c_lo, c_hi = round(lo * 255), round(hi * 255)
        v = np.minimum(np.floor(c_lo + t * (c_hi - c_lo + 1)), c_hi) / 255.0
    k.put(a, v[..., None] * np.array(rgb, np.float32))


def near(k, a, bg, codes):
    """Patches a few code values off bg, numbered: black and white clipping (PLUGE)."""
    k.fill(a, c8(bg))
    cols = 4 if wide(a) or len(codes) <= 4 else 2
    rows = -(-len(codes) // cols)
    lab = MUTED if bg < 128 else hexf("#5f6368")
    for code, cell in zip(codes, grid(a, cols, rows)):
        w, h = size(cell)
        pad = 0.14 * min(w, h)
        k.fill((cell[0] + int(pad), cell[1] + int(pad), cell[2] - int(pad), cell[3] - int(0.34 * h)), c8(code))
        k.fit_text(str(code), cell, 0.17 * h, lab, "c")


def pattern(k, a, kind, c0=(0, 0, 0), c1=(1, 1, 1)):
    """Pixel patterns, registered to the screen (not the cell), so they are exact."""
    x0, y0, x1, y1 = a
    X, Y = k.xx[y0:y1, x0:x1].astype(np.int32), k.yy[y0:y1, x0:x1].astype(np.int32)
    on = {"check1": (X + Y) % 2, "check2": (X // 2 + Y // 2) % 2, "check4": (X // 4 + Y // 4) % 2,
          "h1": Y % 2, "v1": X % 2, "h2": (Y // 2) % 2, "v2": (X // 2) % 2,
          "h3": (Y % 3 == 0), "v3": (X % 3 == 0)}[kind].astype(np.float32)
    c0, c1 = np.array(c0, np.float32), np.array(c1, np.float32)
    k.put(a, c0 + (c1 - c0) * on[..., None])


def labelled_patterns(k, a, kinds, cols, rows, bg=FIELD, c0=(0, 0, 0), c1=(1, 1, 1), label=SEC):
    k.fill(a, bg)
    for (kind, name), cell in zip(kinds, grid(a, cols, rows)):
        w, h = size(cell)
        p = 0.08 * min(w, h)
        pattern(k, (cell[0] + int(p), cell[1] + int(p), cell[2] - int(p), cell[3] - int(0.30 * h)), kind, c0, c1)
        k.fit_text(name, cell, 0.11 * h, label, "c")


def circle(k, cx, cy, r, width=2.0):
    d = np.abs(np.sqrt((k.xx + 0.5 - cx) ** 2 + (k.yy + 0.5 - cy) ** 2) - r)
    k.over(np.clip(width / 2 + 1.5 - d, 0, 1) * (d > width / 2 - 0.5), BLACK)   # a black keyline...
    k.over(np.clip(width / 2 + 0.5 - d, 0, 1), WHITE)                          # ...under the white


def crosshair(k, cx, cy, n):
    cx, cy = int(cx), int(cy)
    k.img[cy - n:cy + n + 1, cx] = WHITE
    k.img[cy, cx - n:cx + n + 1] = WHITE


# ---- the cards ------------------------------------------------------------------------
def card_calibration(k, area):
    """One-look check: bars, steps, black and white clipping, pixel patterns,
    aspect (the circle), centring (crosshair), overscan (the frame), ramps."""
    r = split(area, [15, 6, 11, 50, 18], "y")
    bars(k, r[0], 1.0)
    bars(k, r[1], c8(191))
    steps(k, r[2], 11)
    mid = r[3]
    if wide(mid):
        left, centre, right = split(mid, [1, 1.3, 1], "x")
    else:
        left, right = split(mid, [1, 1], "x")
        centre = None
    blk, wht = split(left, [1, 1], "y")
    near(k, blk, 0, [1, 2, 3, 4, 6, 8, 12, 16])
    near(k, wht, 255, [254, 253, 252, 251, 249, 247, 243, 239])
    if centre:
        k.fill(centre, c8(38))
        g = max(8, int(round(k.s / 24)))
        X, Y = k.coords(centre)
        gx = ((X - 0.5 + centre[0] - k.W // 2) % g == 0) | ((Y - 0.5 + centre[1] - k.H // 2) % g == 0)
        k.put(centre, np.where(gx, c8(110), c8(38)))
    labelled_patterns(k, right, [("check1", "1px checker"), ("check2", "2px checker"),
                                 ("h1", "1px rows"), ("v1", "1px columns"),
                                 ("h2", "2px rows"), ("v2", "2px columns")], 2, 3)
    for rgb, rr in zip([(1, 1, 1), (1, 0, 0), (0, 1, 0), (0, 0, 1)], split(r[4], [1] * 4, "y")):
        ramp(k, rr, rgb)
    cx, cy = k.W / 2, (area[1] + area[3]) / 2
    circle(k, cx, cy, 0.46 * min(size(area)), max(2.0, k.s / 540))
    crosshair(k, cx, cy, int(0.03 * k.s))


def card_ramps(k, area):
    """Gradients and steps: banding, bit depth, encoder quantisation, range."""
    bands = [("gray 0-255", (1, 1, 1), 0, 255, None), ("red", (1, 0, 0), 0, 255, None),
             ("green", (0, 1, 0), 0, 255, None), ("blue", (0, 0, 1), 0, 255, None),
             ("64 steps", (1, 1, 1), 0, 255, 64), ("32 steps", (1, 1, 1), 0, 255, 32),
             ("16 steps", (1, 1, 1), 0, 255, 16), ("near black 0-31", (1, 1, 1), 0, 31, None),
             ("near white 224-255", (1, 1, 1), 224, 255, None),
             ("video range 16-235", (1, 1, 1), 16, 235, None)]
    lw = int(round(0.10 * (area[2] - area[0]))) if wide(area) else int(round(0.16 * (area[2] - area[0])))
    labels, body = split(area, [lw, (area[2] - area[0]) - lw], "x")
    k.fill(labels, FIELD)
    rows_l = split(labels, [1] * len(bands), "y")
    bh = rows_l[0][3] - rows_l[0][1]
    room = 0.86 * (labels[2] - labels[0])
    px = min([0.22 * bh] + [0.22 * bh * room / Text(b[0], MONO, 0.22 * bh, 500, 0.04).w for b in bands])
    for (name, rgb, lo, hi, lv), lr, br in zip(bands, rows_l, split(body, [1] * len(bands), "y")):
        ramp(k, br, rgb, c8(lo), c8(hi), lv)
        k.text(name, lr[0] + 0.07 * (lr[2] - lr[0]), (lr[1] + lr[3]) / 2 + 0.35 * px, px, SEC)


def card_radiology(k, area, low=3):
    """Display QC in the manner of the AAPM TG18 patterns: 18 equal luminance
    steps each with a low-contrast target, 0/5 % and 95/100 % squares,
    high- and low-contrast line pairs, and contrast-threshold numerals."""
    k.fill(area, c8(128))
    S = inset(square(area), 0.03 * min(size(area)))
    s = S[2] - S[0]
    top, mid, bot = split(S, [11, 78, 11], "y")
    levels = [c8(15 * i) for i in range(18)]
    for i, cell in enumerate(split(top, [1] * 9, "x") + split(bot, [1] * 9, "x")):
        v = levels[i]
        k.fill(cell, v)
        w, h = size(cell)
        d = c8(low) if v < 0.5 else -c8(low)
        q = int(0.17 * min(w, h))
        cx, cy = (cell[0] + cell[2]) // 2, (cell[1] + cell[3]) // 2
        k.fill((cx - q, cy - q, cx + q, cy + q), v + d)
        k.text(str(15 * i), cell[0] + 0.08 * w, cell[3] - 0.10 * h, 0.16 * h, contrast(v))
    lr, centre, rr = split(mid, [10, 80, 10], "x")
    ramp(k, inset(lr, 0.02 * s), (1, 1, 1), vertical=True)
    x, y = k.coords(inset(rr, 0.02 * s))
    k.put(inset(rr, 0.02 * s), 1.0 - np.minimum(np.floor(y / size(inset(rr, 0.02 * s))[1] * 256), 255)[..., None] / 255.0)
    cells = grid(inset(centre, 0.02 * s), 3, 3)
    lp = [("h1", "1px rows"), ("v1", "1px columns"), ("check1", "1px checker")]
    hi_cells, mid_cells, lo_cells = cells[0:3], cells[3:6], cells[6:9]
    ink = hexf("#1f1f1f")
    for (kind, name), c in zip(lp, hi_cells):
        labelled_patterns(k, c, [(kind, name)], 1, 1, bg=c8(128), label=ink)
    for (kind, name), c in zip(lp, lo_cells):
        labelled_patterns(k, c, [(kind, name + " 124/132")], 1, 1, bg=c8(128), label=ink,
                          c0=(c8(124),) * 3, c1=(c8(132),) * 3)
    # 0 % with 5 % inside, the threshold numerals, 100 % with 95 % inside
    a, b, c = mid_cells
    for cell, outer, inner, name in ((a, 0, 13, "0% / 5%"), (c, 255, 242, "100% / 95%")):
        sq = inset(square(cell), 0.06 * min(size(cell)))
        k.fill(sq, c8(outer))
        k.fill(inset(sq, 0.30 * (sq[2] - sq[0])), c8(inner))
        k.fit_text(name, (sq[0], sq[1], sq[2], sq[1] + int(0.18 * (sq[3] - sq[1]))),
                   0.10 * (sq[3] - sq[1]), MUTED if outer == 0 else hexf("#5f6368"), "c")
    dark, light = split(inset(b, 0.04 * min(size(b))), [1, 1], "y")
    for half, bg, sign in ((dark, 26, 1), (light, 230, -1)):
        k.fill(half, c8(bg))
        nums = [32, 16, 8, 4, 2, 1]
        for n, cell in zip(nums, grid(inset(half, 0.04 * min(size(half))), 3, 2)):
            w, h = size(cell)
            px = min(0.70 * h, 0.55 * w)
            k.text(str(n), (cell[0] + cell[2]) / 2, (cell[1] + cell[3]) / 2 + 0.36 * px, px, c8(bg + sign * n), "c", 700)
    crosshair(k, (area[0] + area[2]) / 2, (area[1] + area[3]) / 2, int(0.012 * k.s))


def card_sharpness(k, area):
    """Resolution and resampling: a zone plate reaching 1 cycle per 2 px at its
    edge, a sine Siemens star, a 5 degree slanted edge (ISO 12233 style), and
    multiburst gratings from 0.05 to 0.5 cycles per pixel."""
    k.fill(area, c8(128))
    zp = square(area) if not wide(area) else (area[0], area[1], area[0] + min(size(area)), area[3])
    zp = square(zp)
    X, Y = k.coords(zp)
    R = (zp[2] - zp[0]) / 2
    r2 = (X - R) ** 2 + (Y - R) ** 2
    kk = 0.5 * np.pi / R
    k.put(zp, 0.5 + 0.5 * np.cos(kk * r2))
    if wide(area):
        rest = (zp[2], area[1], area[2], area[3])
    else:
        rest = (area[0], zp[3], area[2], area[3])
    w, h = size(rest)
    if min(w, h) < 0.30 * min(size(area)):     # a sliver beside the zone plate: leave it grey
        return
    first, second = split(rest, [1, 1], "x" if w >= h else "y")
    star, edge = split(first, [1, 1], "x" if size(first)[0] >= size(first)[1] else "y")
    sq = inset(square(star), 0.04 * min(size(star)))
    X, Y = k.coords(sq)
    R = (sq[2] - sq[0]) / 2
    rr = np.sqrt((X - R) ** 2 + (Y - R) ** 2)
    th = np.arctan2(Y - R, X - R)
    v = np.where(rr <= R, 0.5 + 0.5 * np.sin(72 * th), c8(128))
    k.put(sq, v)
    sq = inset(square(edge), 0.06 * min(size(edge)))
    X, Y = k.coords(sq)
    c = (sq[2] - sq[0]) / 2
    ang = np.radians(5.0)
    d = (X - c) * np.cos(ang) + (Y - c) * np.sin(ang)       # signed distance to a line 5 deg off vertical
    k.put(sq, c8(51) + (c8(204) - c8(51)) * np.clip(0.5 + d, 0, 1))
    freqs = [0.05, 0.1, 0.15, 0.2, 0.25, 1 / 3, 0.4, 0.5]
    rows = split(second, [1, 1], "y" if size(second)[0] >= size(second)[1] * 0.8 else "x")
    for vertical_lines, row in zip((True, False), rows):
        cells = split(row, [1] * 8, "x") if size(row)[0] >= size(row)[1] else split(row, [1] * 8, "y")
        for f, cell in zip(freqs, cells):
            lab_h = max(12, int(0.14 * min(size(cell)[1], 3 * size(cell)[0])))
            g = (cell[0], cell[1], cell[2], cell[3] - lab_h)
            x0, y0, x1, y1 = g
            if x1 <= x0 or y1 <= y0:
                continue
            Xa, Ya = k.xx[y0:y1, x0:x1], k.yy[y0:y1, x0:x1]
            u = Xa if vertical_lines else Ya
            k.put(g, 0.5 + 0.5 * np.cos(2 * np.pi * f * u))
            k.fill((cell[0], cell[3] - lab_h, cell[2], cell[3]), FIELD)
            k.fit_text(f"{f:.2f}".rstrip("0").rstrip("."), (cell[0], cell[3] - lab_h, cell[2], cell[3]),
                       0.62 * lab_h, SEC, "c")


def card_chroma(k, area):
    """Chroma subsampling (4:2:0, 4:2:2) and colour bleed: coloured text,
    one-pixel colour patterns and lines, hue ramps and saturated edges."""
    r = split(area, [20, 26, 18, 18, 18], "y")
    pairs = [((1, 0, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0)), ((0, 1, 0), (1, 0, 1)),
             ((1, 1, 0), (0, 0, 1)), ((1, 1, 1), (1, 0, 0)), ((0, 0, 0), (0, 1, 1))]
    cols = 6 if wide(area) else 3
    for (fg, bg), cell in zip(pairs, grid(r[0], cols, 6 // cols)):
        k.fill(cell, bg)
        w, h = size(cell)
        k.fit_text("Carino 4:2:0", (cell[0], cell[1], cell[2], cell[1] + int(0.55 * h)), 0.34 * h, fg, "c")
        k.fit_text("chroma bleed test 0123", (cell[0], cell[1], cell[2], cell[1] + int(0.90 * h)), 0.17 * h, fg, "c")
    R, G, B, C, Mg, Y = (1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 1, 1), (1, 0, 1), (1, 1, 0)
    kinds = [("v1", "red/blue columns", R, B), ("h1", "red/blue rows", R, B),
             ("check1", "red/green checker", R, G), ("check2", "magenta/green 2px", Mg, G),
             ("v1", "red/cyan columns", R, C), ("h1", "blue/yellow rows", B, Y)]
    cols = 6 if wide(area) else 3
    k.fill(r[1], FIELD)
    for (kind, name, c0, c1), cell in zip(kinds, grid(r[1], cols, 6 // cols)):
        w, h = size(cell)
        p = 0.07 * min(w, h)
        pattern(k, (cell[0] + int(p), cell[1] + int(p), cell[2] - int(p), cell[3] - int(0.24 * h)), kind, c0, c1)
        k.fit_text(name, cell, 0.09 * h, SEC, "c")
    left, right = split(r[2], [1, 1], "x")
    for a, horizontal in ((left, True), (right, False)):
        k.fill(a, c8(128))
        x0, y0, x1, y1 = a
        cs = [R, G, B, Mg, Y, C]
        n = 0
        for p in range((y0 if horizontal else x0) + 4, (y1 if horizontal else x1) - 2, 6):
            c = cs[n % 6]
            n += 1
            if horizontal:
                k.img[p, x0:x1] = c
            else:
                k.img[y0:y1, p] = c
    for (s_, v_), band in zip([(1, 1), (0.5, 1), (1, 0.5)], split(r[3], [1, 1, 1], "y")):
        bw, bh = size(band)
        row = np.array([colorsys.hsv_to_rgb((i + 0.5) / bw, s_, v_) for i in range(bw)], np.float32)
        k.put(band, np.broadcast_to(row, (bh, bw, 3)))
    seq = [R, G, B, Y, Mg, C, R, B, G, Mg, Y, C]
    for c, cell in zip(seq, split(r[4], [1] * 12, "x")):
        k.fill(cell, c)


def card_color(k, area):
    """Colour: the 24-patch chart, primaries and secondaries at four levels,
    and gamma: stripes of black and white beside the solid grey that matches
    them at gamma 1.8 to 2.6 and on the sRGB curve."""
    chart, rest = split(area, [1.25, 1], "x") if wide(area) else split(area, [1, 1.2], "y")
    k.fill(chart, FIELD)
    for (name, rgb), cell in zip(CHART, grid(inset(chart, 0.015 * k.s), 6, 4)):
        w, h = size(cell)
        p = int(0.05 * min(w, h))
        k.fill((cell[0] + p, cell[1] + p, cell[2] - p, cell[3] - int(0.20 * h)), np.array(rgb, np.float32) / 255)
        k.fit_text(name, cell, 0.10 * h, SEC, "c")
    prim, gam = split(rest, [1, 0.8], "y")
    k.fill(prim, FIELD)
    cols = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 1, 1), (1, 0, 1), (1, 1, 0)]
    lv = [255, 191, 128, 64]
    for i, cell in enumerate(grid(inset(prim, 0.01 * k.s), 6, 4)):
        c, level = cols[i % 6], lv[i // 6]
        p = int(0.04 * min(size(cell)))
        k.fill(inset(cell, p), np.array(c, np.float32) * c8(level))
        if i % 6 == 0:
            k.text(f"{level}", cell[0] + 2 * p, cell[3] - 2.4 * p, 0.18 * size(cell)[1], WHITE)
    k.fill(gam, FIELD)
    gammas = [("1.8", 1.8), ("2.0", 2.0), ("2.2", 2.2), ("2.4", 2.4), ("2.6", 2.6), ("sRGB", None)]
    cols_n = 6 if size(gam)[0] >= 2.2 * size(gam)[1] else 3
    for (name, g), cell in zip(gammas, grid(inset(gam, 0.01 * k.s), cols_n, 6 // cols_n)):
        w, h = size(cell)
        box = (cell[0] + int(0.04 * w), cell[1] + int(0.04 * h), cell[2] - int(0.04 * w), cell[3] - int(0.24 * h))
        pattern(k, box, "h1")
        v = round(255 * 0.5 ** (1 / g)) if g else round(255 * float(W.l2s(np.float32(0.5))))
        q = inset(box, 0.28 * min(size(box)))
        k.fill(q, c8(v))
        k.fit_text(f"γ {name} = {v}" if g else f"sRGB = {v}", cell, 0.13 * h, SEC, "c")


def card_motion(k, area):
    """Texture for motion: what fools motion estimation and frame interpolation
    (repeats, fine lines, text, noise, occlusion edges). Meant to be panned:
    see make_testvideos.sh."""
    cols, rows = (4, 3) if wide(area) else (2, 6)
    cells = grid(area, cols, rows)
    rng = np.random.default_rng(1234)
    for i, cell in enumerate(cells):
        x0, y0, x1, y1 = cell
        w, h = size(cell)
        X, Y = k.xx[y0:y1, x0:x1].astype(np.int32), k.yy[y0:y1, x0:x1].astype(np.int32)
        kind = i % 12
        if kind == 0:     # picket fence: the classic interpolation failure
            k.put(cell, np.where(X % 12 < 4, 0.92, 0.08))
        elif kind == 1:   # blinds
            k.put(cell, np.where(Y % 10 < 3, 0.90, 0.12))
        elif kind == 2:   # 4 px checker
            pattern(k, cell, "check4", (0.1, 0.1, 0.1), (0.9, 0.9, 0.9))
        elif kind == 3:   # rings
            Xf, Yf = k.coords(cell)
            k.put(cell, 0.5 + 0.45 * np.sign(np.cos(np.hypot(Xf - w / 2, Yf - h / 2) / 4.0)))
        elif kind == 4:   # text
            k.fill(cell, FIELD)
            px = max(9.0, h / 14)
            lines = ["Carino Systems 0123456789", "The quick brown fox jumps", "over the lazy dog. 4:2:0",
                     "1px | ||| ||||| motion", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"]
            for j in range(int(h // (1.5 * px))):
                k.text(lines[j % len(lines)], x0 + 0.5 * px, y0 + (j + 1) * 1.5 * px, px,
                       GOLDF if j % 3 == 0 else WHITE, clip=cell)
        elif kind == 5:   # diagonal hatching
            k.put(cell, np.where((X + Y) % 9 < 2, 0.95, 0.10))
        elif kind == 6:   # 1 px grey noise
            k.put(cell, rng.random((h, w), dtype=np.float32))
        elif kind == 7:   # 4 px colour noise
            n = rng.random(((h + 3) // 4, (w + 3) // 4, 3), dtype=np.float32)
            k.put(cell, np.repeat(np.repeat(n, 4, 0), 4, 1)[:h, :w])
        elif kind == 8:   # the mark, big, with its edge against black
            k.fill(cell, FIELD)
            m = 0.8 * min(w, h)
            cov, _ = W.mark_cov(k.cv, x0 + w / 2, y0 + h / 2, m)
            k.over(cov, GOLDF)
        elif kind == 9:   # grid on a gradient
            Xf, _ = k.coords(cell)
            g = (X % 16 == 0) | (Y % 16 == 0)
            k.put(cell, np.where(g, 1.0, 0.15 + 0.6 * Xf / w))
        elif kind == 10:  # bricks
            row = Y // 12
            k.put(cell, np.where((Y % 12 == 0) | ((X + 16 * (row % 2)) % 32 == 0), 0.85, 0.35))
        else:             # small star
            Xf, Yf = k.coords(cell)
            th = np.arctan2(Yf - h / 2, Xf - w / 2)
            k.put(cell, 0.5 + 0.5 * np.sign(np.sin(36 * th)))
        k.fill((x0, y0, x1, y0 + 1), BLACK)
        k.fill((x0, y0, x0 + 1, y1), BLACK)


UNIFORM = [("black", 0, 0, 0), ("white", 255, 255, 255), ("gray-50", 128, 128, 128),
           ("gray-20", 51, 51, 51), ("gray-10", 26, 26, 26), ("red", 255, 0, 0),
           ("green", 0, 255, 0), ("blue", 0, 0, 255)]

CARDS = [("01-calibration", card_calibration, "calibration"), ("02-ramps", card_ramps, "ramps"),
         ("03-radiology-qc", card_radiology, "radiology QC"), ("04-sharpness", card_sharpness, "sharpness"),
         ("05-chroma", card_chroma, "chroma"), ("06-color", card_color, "colour"),
         ("07-motion", card_motion, "motion")]


def render(fn, title, w, h, header=True):
    k = Card(w, h)
    area = frame(k, title if header else None)
    fn(k, area)
    k.flush()
    return k.img


def to8(img):
    return np.clip(np.floor(img * 255 + 0.5), 0, 255).astype(np.uint8)


# ---- DICOM -----------------------------------------------------------------------------------
def write_dicom(img, path, name, title, rgb, rle=False):
    """Secondary Capture: 12-bit MONOCHROME2 for the grey cards, 8-bit RGB for
    the colour ones; uncompressed, or RLE Lossless to test a viewer's decoder.
    UIDs are derived from the name, so a re-run is identical."""
    from pydicom.dataset import Dataset, FileMetaDataset
    from pydicom.uid import ExplicitVRLittleEndian, RLELossless, generate_uid
    name = name + (":rle" if rle else "")
    SC = "1.2.840.10008.5.1.4.1.1.7"
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = SC
    meta.MediaStorageSOPInstanceUID = generate_uid(entropy_srcs=["carino-test", name])
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds = Dataset()
    ds.file_meta = meta
    ds.SOPClassUID = SC
    ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    ds.StudyInstanceUID = generate_uid(entropy_srcs=["carino-test", "study"])
    ds.SeriesInstanceUID = generate_uid(entropy_srcs=["carino-test", "series", title])
    ds.PatientName, ds.PatientID = "Carino^Test Cards", "CARINO-QC"
    ds.PatientBirthDate, ds.PatientSex = "", "O"
    ds.StudyDate = ds.SeriesDate = ds.ContentDate = "20261205"
    ds.StudyTime = ds.SeriesTime = ds.ContentTime = "120000"
    ds.StudyID, ds.SeriesNumber, ds.InstanceNumber = "1", 1, 1
    ds.AccessionNumber, ds.ReferringPhysicianName = "", ""
    ds.Modality, ds.ConversionType = "OT", "WSD"
    ds.Manufacturer = ds.InstitutionName = "Carino Systems"
    ds.StudyDescription = "Carino test cards"
    ds.SeriesDescription = title
    h, w = img.shape[:2]
    ds.Rows, ds.Columns = h, w
    ds.PixelRepresentation = 0
    if rgb:
        ds.SamplesPerPixel, ds.PhotometricInterpretation, ds.PlanarConfiguration = 3, "RGB", 0
        ds.BitsAllocated, ds.BitsStored, ds.HighBit = 8, 8, 7
        ds.PixelData = to8(img).tobytes()
    else:
        ds.SamplesPerPixel, ds.PhotometricInterpretation = 1, "MONOCHROME2"
        ds.BitsAllocated, ds.BitsStored, ds.HighBit = 16, 12, 11
        ds.WindowCenter, ds.WindowWidth = 2048, 4096
        ds.RescaleIntercept, ds.RescaleSlope, ds.RescaleType = 0, 1, "US"
        ds.PixelData = np.clip(np.floor(img[..., 0] * 4095 + 0.5), 0, 4095).astype("<u2").tobytes()
    if rle:
        ds.compress(RLELossless)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ds.save_as(path, enforce_file_format=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", action="append", default=[], help="WxH; repeatable (default: every canvas)")
    ap.add_argument("--only", default="", help="comma-separated card names, or parts of them (uniformity too)")
    ap.add_argument("--dicom", action="store_true", help="write the DICOM versions instead")
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()
    want = [s for s in args.only.split(",") if s]
    pick = (lambda n: not want or any(s in n for s in want))
    if args.dicom:
        jobs = [("03-radiology-qc", False), ("04-sharpness", False), ("02-ramps", True),
                ("01-calibration", True), ("05-chroma", True), ("06-color", True)]
        for w, h in [tuple(int(v) for v in s.lower().split("x")) for s in args.size] or DICOM_SIZES:
            for name, rgb in jobs:
                if not pick(name):
                    continue
                _, fn, title = next(c for c in CARDS if c[0] == name)
                img = render(fn, title, w, h, header=False)
                for folder, rle in (("dicom", False), ("dicom-rle", True)):
                    path = os.path.join(args.out, folder, f"{w}x{h}", f"carino-test-{name}.dcm")
                    write_dicom(img, path, f"{name}:{w}x{h}", title, rgb, rle)
                    print(path, flush=True)
        return
    sizes = [tuple(int(v) for v in s.lower().split("x")) for s in args.size] or SIZES
    for w, h in sizes:
        d = os.path.join(args.out, f"{w}x{h}")
        for name, fn, title in CARDS:
            if pick(name):
                W.save(to8(render(fn, title, w, h)), os.path.join(d, f"carino-test-{name}.png"))
                print(os.path.join(d, f"carino-test-{name}.png"), flush=True)
        for name, r, g, b in UNIFORM:
            if pick("08-uniformity-" + name):
                img = np.empty((h, w, 3), np.uint8)
                img[:] = (r, g, b)
                W.save(img, os.path.join(d, f"carino-test-08-uniformity-{name}.png"))


if __name__ == "__main__":
    main()
