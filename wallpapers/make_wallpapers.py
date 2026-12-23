#!/usr/bin/env python3
"""Carino Systems wallpapers: the implementation of PROMPT.md, in this folder.

    make_wallpapers.py                      every design at every canvas -> out/<W>x<H>/
    make_wallpapers.py --only echo,fleet    some designs (a name, part of one, or a group:
                                            medical, telecom, security, geography,
                                            space, geology, chemistry, maths, logic,
                                            colour, gaming, industry)
    make_wallpapers.py --collection white   one collection: dark, white, blue or pink (default: all;
                                            --install: dark, the desktop's own)
    make_wallpapers.py --size 1720x720      one canvas instead (repeatable)
    make_wallpapers.py --screens            the connected screens instead, as they are seen
    make_wallpapers.py --install            the connected screens, into
                                            ~/Pictures/Wallpapers/<OUTPUT>/ (the desktop's folders)
    make_wallpapers.py --check              the acceptance checks of PROMPT.md section 9, on out/
    make_wallpapers.py --sheet              out/preview.jpg, a contact sheet of the set

Everything about the brand is read from where it lives, not retyped: the mark
is rasterised from ../marks/carino.svg, its numbers and the product pictograms
come from ../marks/marks.py, and the type is loaded from ../fonts.

Needs python3 with numpy, pycairo, PyGObject (Pango, PangoCairo, Rsvg) and
Pillow. No network, no GPU.
"""
import argparse
import hashlib
import heapq
import json
import math
import os
import re
import subprocess
import sys
import time
import zlib

import numpy as np
import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
gi.require_version("Rsvg", "2.0")
from gi.repository import Pango, PangoCairo, Rsvg   # noqa: E402
from PIL import Image, PngImagePlugin                # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
BRAND = os.path.dirname(HERE)
OUT = os.path.join(HERE, "out")

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(BRAND, "marks"))
import marks as MARKS_PY                             # noqa: E402

# ---- the mark, as numbers (PROMPT 3.1), read back off marks.py -------------
_m = re.search(r'd="M ([\d.]+) ([\d.]+) A ([\d.]+) [\d.]+ 0 1 0 ([\d.]+) ([\d.]+)"'
               r'.*?stroke-width="([\d.]+)"', MARKS_PY.BARE_C)
X1, Y1, RC, X2, Y2, SW = (float(v) for v in _m.groups())
CX, CY = MARKS_PY.CX, MARKS_PY.CY           # ring centre, box units
RO, RI = RC + SW / 2, RC - SW / 2           # outer radius, bowl radius
THETA = math.atan2(Y2 - CY, X2 - CX)        # half the mouth, radians
INK = (CX - RO, CX + RO * math.cos(THETA), CY - RO, CY + RO)   # x0, x1, y0, y1
PATH_D = re.search(r'd="([^"]+)"', MARKS_PY.BARE_C).group(1)

# ---- colour tokens (PROMPT 3.2) --------------------------------------------
GOLD, BG, ELEV, BORDER = "#eab308", "#050505", "#0d0d0d", "#262626"
TEXT, SEC, MUTED, RULE = "#ffffff", "#a3a3a3", "#8a8a8a", "#525252"
WM_OPACITY = 0.095
MACRO_TONE = 0.05

CANVASES = [(3440, 1440), (2560, 1080), (1600, 900), (1080, 1920), (3840, 2160),
            (2560, 1440), (1920, 1080), (1366, 768), (2560, 1600), (1920, 1200), (5120, 1440)]


def s2l(v):
    """sRGB-encoded 0..1 to linear light, the exact piecewise curve."""
    v = np.asarray(v, np.float32)
    return np.where(v <= 0.04045, v / 12.92, np.power((v + 0.055) / 1.055, 2.4)).astype(np.float32)


def l2s(v):
    v = np.clip(v, 0.0, 1.0)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(v, 1 / 2.4) - 0.055).astype(np.float32)


def rgb8(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lin(h):
    """'#rrggbb' as linear-light float32[3]."""
    return s2l(np.array(rgb8(h), np.float32) / 255.0)


def css(alpha, h="#ffffff"):
    """A CSS opacity (what rgba() gives over black on the site) as the linear
    coverage that produces the same value in the colour's strongest channel."""
    c = max(rgb8(h)) / 255.0
    return float(s2l(alpha * c) / s2l(c))


def mix(a, b, t):
    """Mix two hex colours in sRGB space, as CSS color-mix(in srgb) does; t is b's share."""
    a, b = rgb8(a), rgb8(b)
    return "#%02x%02x%02x" % tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ---- noise: a function of position, so every canvas sees the same field -----
def _hash(ix, iy, seed):
    h = (ix.astype(np.uint32) * np.uint32(374761393)) ^ (iy.astype(np.uint32) * np.uint32(668265263))
    h = h ^ np.uint32((seed * 2246822519 + 3266489917) & 0xFFFFFFFF)
    h = (h ^ (h >> np.uint32(13))) * np.uint32(1274126177)
    return h ^ (h >> np.uint32(16))


def perlin(x, y, seed=0):
    """Gradient noise, about -0.7..0.7, period-free."""
    x0, y0 = np.floor(x), np.floor(y)
    fx, fy = (x - x0).astype(np.float32), (y - y0).astype(np.float32)
    ix, iy = x0.astype(np.int32), y0.astype(np.int32)

    def corner(dx, dy):
        a = _hash(ix + dx, iy + dy, seed).astype(np.float32) * np.float32(2 * math.pi / 4294967296.0)
        return np.cos(a) * (fx - dx) + np.sin(a) * (fy - dy)

    u = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
    v = fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    top = corner(0, 0) + u * (corner(1, 0) - corner(0, 0))
    bot = corner(0, 1) + u * (corner(1, 1) - corner(0, 1))
    return top + v * (bot - top)


def fbm(x, y, octaves=5, seed=0, gain=0.5, lacunarity=2.0):
    """Fractal sum; each octave is turned 37 degrees so the lattice never lines up."""
    out, amp, total = 0.0, 1.0, 0.0
    c, s = math.cos(math.radians(37)), math.sin(math.radians(37))
    for i in range(octaves):
        out = out + amp * perlin(x, y, seed + i * 101)
        total += amp
        x, y = (x * c - y * s) * lacunarity, (x * s + y * c) * lacunarity
        amp *= gain
    return out / total


# ---- type -------------------------------------------------------------------
_FONTS = False
DISPLAY, MONO, SANS = "Red Hat Display", "IBM Plex Mono", "IBM Plex Sans"


def _fonts():
    global _FONTS
    if _FONTS:
        return
    fm = PangoCairo.FontMap.get_default()
    names = ["RedHatDisplay-900-latin.woff2"]
    names += [f"IBMPlex{fam}-{w}-latin.woff2" for fam in ("Mono", "Sans") for w in (400, 500, 600, 700)]
    for n in names:
        p = os.path.join(BRAND, "fonts", n)
        if os.path.exists(p):
            fm.add_font_file(p)
    _FONTS = True


_MEASURE = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 8, 8))


class Text:
    """One line of text as outlines: family, size in px, weight, tracking in em."""

    def __init__(self, text, family, px, weight=400, tracking=0.0):
        _fonts()
        lay = PangoCairo.create_layout(_MEASURE)
        ctx = lay.get_context()
        PangoCairo.context_set_resolution(ctx, 72)
        fo = cairo.FontOptions()
        fo.set_hint_style(cairo.HINT_STYLE_NONE)
        fo.set_hint_metrics(cairo.HINT_METRICS_OFF)
        PangoCairo.context_set_font_options(ctx, fo)
        d = Pango.FontDescription()
        d.set_family(family)
        d.set_absolute_size(px * Pango.SCALE)
        d.set_weight(weight)
        if family == DISPLAY:
            d.set_variations(f"wght={weight}")
        lay.set_font_description(d)
        self.track = tracking * px
        if tracking:
            al = Pango.AttrList()
            al.insert(Pango.attr_letter_spacing_new(int(round(self.track * Pango.SCALE))))
            lay.set_attributes(al)
        lay.set_text(text, -1)
        ink, log = lay.get_extents()
        k = Pango.SCALE
        self.lay, self.px = lay, px
        self.ink_x, self.ink_w = ink.x / k, ink.width / k
        self.ink_y, self.ink_h = ink.y / k, ink.height / k
        self.adv = log.width / k                 # advance, trailing tracking included
        self.w = self.adv - self.track           # width without the trailing tracking
        self.base = lay.get_baseline() / k

    def path(self, cr, x, baseline, anchor="l"):
        """Add the outlines to cr with the given anchor on the baseline."""
        if anchor == "c":
            x -= self.w / 2
        elif anchor == "r":
            x -= self.w
        cr.save()
        cr.translate(x, baseline - self.base)
        PangoCairo.update_layout(cr, self.lay)
        PangoCairo.layout_path(cr, self.lay)
        cr.restore()


# ---- the canvas -------------------------------------------------------------
class Canvas:
    """A float32 linear-light image and the helpers that draw on it."""

    def __init__(self, W, H, field=BG, pal="dark"):
        self.W, self.H = W, H
        self.pal, self.P = pal, PALETTES[pal]
        self.ink = self.P["ink"]
        self.dot_gain = self.P["dot_gain"]
        self.s = float(min(W, H))
        self.u = self.s / 1440.0
        a = W / H
        self.shape = "portrait" if a < 1 else ("ultrawide" if a >= 2.1 else "wide")
        self.x = (np.arange(W, dtype=np.float32) + 0.5)[None, :]
        self.y = (np.arange(H, dtype=np.float32) + 0.5)[:, None]
        self.img = np.empty((H, W, 3), np.float32)
        self.img[:] = lin(field)
        self.exact = np.zeros((H, W), np.float32)     # coverage of brand solids: no dither there
        self.calm = smoothstep(0.03 * H, 0.12 * H, self.y)    # (H,1): decoration fades to the top
        self.F = (0.5 * W, (0.42 if self.shape == "portrait" else 0.5) * H)
        self.meta = {"field": field}

    @property
    def light(self):
        """A paper collection: a pale field that cannot be lit (white, pink)."""
        return self.pal in ("white", "pink")

    @property
    def mark(self):
        """The colour the mark is painted in (PROMPT 3.5)."""
        return MARK[self.pal]

    def px(self, units):
        """A stroke width in px from design units, never thinner than 0.9 px."""
        return max(0.9, units * self.u)

    def over(self, cov, colour, alpha=1.0):
        a = np.asarray(cov, np.float32) * np.float32(alpha)
        if a.ndim == 2:
            a = a[..., None]
        self.img += (lin(colour) - self.img) * a

    def add(self, cov, colour, amount):
        """Light: added, not painted over."""
        c = np.asarray(cov, np.float32)
        if c.ndim == 2:
            c = c[..., None]
        self.img += c * (lin(colour) * np.float32(amount))

    def a(self, alpha):
        """A design opacity (stated for gold on black) as coverage of this
        collection's ink (PROMPT 3.5)."""
        if self.pal == "dark":
            return css(alpha, GOLD)
        return min(1.0, 1.9 * alpha) if self.light else min(0.90, 1.5 * alpha)

    def glow(self, cov, amount):
        """Light on the field: gold on black, a little white on the blue
        paper, and none on white or pink paper, which cannot be lit."""
        if self.pal == "dark":
            self.add(cov, GOLD, amount)
        elif self.pal == "blue":
            self.add(cov, "#ffffff", 3 * amount)

    def dots(self, origin, pitch, radius, strength):
        dot_grid(self, origin, pitch, radius, self.P["dot"],
                 strength if self.dot_gain == 1.0 else strength * self.dot_gain)

    def solid(self, cov, colour):
        """A brand solid: painted over, and exempt from dither where it fully covers."""
        self.over(cov, colour)
        np.maximum(self.exact, cov, out=self.exact)

    def mask(self, draw):
        """Coverage (float32 HxW, 0..1) of whatever draw(cr) fills or strokes."""
        surf = cairo.ImageSurface(cairo.FORMAT_A8, self.W, self.H)
        cr = cairo.Context(surf)
        cr.set_antialias(cairo.ANTIALIAS_BEST)
        cr.set_source_rgba(0, 0, 0, 1)
        draw(cr)
        surf.flush()
        a = np.frombuffer(surf.get_data(), np.uint8).reshape(self.H, surf.get_stride())[:, :self.W]
        return a.astype(np.float32) / 255.0

    def layer(self):
        return Layer(self)

    def dist(self, cx, cy):
        return np.sqrt((self.x - cx) ** 2 + (self.y - cy) ** 2)


class Layer:
    """A transparent float cairo surface, the canvas's size, drawn in linear
    light (premultiplied) and then put over the image. For many-coloured vector work."""

    def __init__(self, cv):
        self.cv = cv
        self.surf = cairo.ImageSurface(cairo.Format.RGBA128F, cv.W, cv.H)
        self.cr = cairo.Context(self.surf)
        self.cr.set_antialias(cairo.ANTIALIAS_BEST)

    def source(self, colour, alpha=1.0):
        r, g, b = (float(v) for v in lin(colour))
        self.cr.set_source_rgba(r, g, b, alpha)

    def put(self, fade=None):
        self.surf.flush()
        a = np.frombuffer(self.surf.get_data(), np.float32).reshape(self.cv.H, self.cv.W, 4)
        if fade is not None:
            a = a * np.asarray(fade, np.float32)[..., None]
        self.cv.img *= (1.0 - a[..., 3:4])
        self.cv.img += a[..., :3]


class SvgMask:
    """Coverage of SVG drawings rasterised by librsvg at given boxes; only the
    alpha is kept, so the pipeline colours it (PROMPT 5.3)."""

    def __init__(self, cv):
        self.cv = cv
        self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, cv.W, cv.H)
        self.cr = cairo.Context(self.surf)

    def draw(self, handle, x, y, w, h):
        vp = Rsvg.Rectangle()
        vp.x, vp.y, vp.width, vp.height = x, y, w, h
        handle.render_document(self.cr, vp)

    def array(self):
        self.surf.flush()
        a = np.frombuffer(self.surf.get_data(), np.uint8).reshape(self.cv.H, self.cv.W, 4)[..., 3]
        return a.astype(np.float32) / 255.0


_MARK = None


def mark_cov(cv, x, y, m, anchor="box", solid=True):
    """The mark's coverage with its box centre (anchor 'box') or its ring
    centre (anchor 'ring') on (x, y). Returns (coverage, ring centre)."""
    global _MARK
    if _MARK is None:
        _MARK = Rsvg.Handle.new_from_file(os.path.join(BRAND, "marks", "carino.svg"))
    bx, by = (x - m / 2, y - m / 2) if anchor == "box" else (x - CX / 100 * m, y - CY / 100 * m)
    sm = SvgMask(cv)
    sm.draw(_MARK, bx, by, m, m)
    cv.meta["mark"] = {"x": bx, "y": by, "m": m, "solid": solid}
    return sm.array(), (bx + CX / 100 * m, by + CY / 100 * m)


# ---- shared pieces ----------------------------------------------------------
def gold_field(cv, F=None, sigma=0.62):
    """The collection's field: #050505 lifted to #0d0d0d round F, the pale
    page lifted to white, or the blue paper darkened toward the corners.
    Returns the squared distance to F."""
    F = F or cv.F
    r2 = (cv.x - F[0]) ** 2 + (cv.y - F[1]) ** 2
    if cv.light:
        v = l2s(cv.img)                              # blend as the site's CSS does
        v += (1.0 - v) * np.exp(-r2 / (2 * (0.50 * cv.s) ** 2))[..., None]
        cv.img[:] = s2l(v)
        return r2
    if cv.pal == "blue":
        far = np.sqrt((cv.x - cv.W / 2) ** 2 + (cv.y - cv.H / 2) ** 2) / (0.5 * math.hypot(cv.W, cv.H))
        cv.img[:] = s2l(l2s(cv.img) * (1 - 0.20 * smoothstep(0.35, 1.0, far))[..., None])
        return r2
    g = np.exp(-r2 / (2 * (sigma * cv.s) ** 2))
    cv.img[:] = lin(BG) + (lin(ELEV) - lin(BG)) * g[..., None]
    return r2


def dot_grid(cv, origin, pitch, radius, colour, strength):
    """Dots on a square lattice registered to origin. Pitch and origin are
    snapped to whole pixels so that every dot is the same dot."""
    pitch = max(4, int(round(pitch)))
    ox, oy = math.floor(origin[0]) + 0.5, math.floor(origin[1]) + 0.5
    gx = np.mod(cv.x - ox + pitch / 2, pitch) - pitch / 2
    gy = np.mod(cv.y - oy + pitch / 2, pitch) - pitch / 2
    d = np.sqrt(gx * gx + gy * gy)
    cv.over(np.clip(0.5 + radius - d, 0, 1) * strength, colour)


def box_dist(cv, x0, y0, x1, y1):
    """Distance from each pixel to the rectangle (0 inside)."""
    dx = np.maximum(np.maximum(x0 - cv.x, cv.x - x1), 0)
    dy = np.maximum(np.maximum(y0 - cv.y, cv.y - y1), 0)
    return np.sqrt(dx * dx + dy * dy)


def echo(cv, C, m, colour, strength=1.0, sheen=True, width=1.5, fade=None):
    """Concentric arcs round the mark's centre C, each with the mark's own
    mouth (PROMPT 7.3). Evaluated per pixel: no polygon, no supersampling."""
    dx, dy = cv.x - C[0], cv.y - C[1]
    r = np.sqrt(dx * dx + dy * dy)
    phi = np.arctan2(dy, dx)
    R, g1, q = RO / 100 * m, 0.115 * m, 1.085
    t = np.maximum(1 + (r - R) * (q - 1) / g1, 1e-6)
    k = np.rint(np.log(t) / math.log(q))
    rho = R + g1 * (np.power(q, k) - 1) / (q - 1)
    w = cv.px(width)
    cov = np.clip(0.5 + w / 2 - np.abs(r - rho), 0, 1) * (k >= 1)
    # the butt ends: distance to the nearer ray of the mouth, positive outside the wedge
    edge = r * np.sin(np.clip(np.abs(phi) - THETA, -math.pi / 2, math.pi / 2))
    cov *= np.clip(0.5 + edge, 0, 1)
    cov *= 0.70 * np.exp(-k / 7.0) + 0.05
    if sheen:
        cov *= 0.30 + 0.70 * np.power(np.maximum(0, np.cos(phi + math.radians(135))), 1.5)
    if fade is not None:
        cov *= fade
    cv.over(cov * strength, colour)
    return r, phi


# ---- the lockup (PROMPT 3.4) ------------------------------------------------
def _lockup_words(m):
    size = 0.585 * m
    return Text("Carino ", DISPLAY, size, 900, -0.01), Text("Systems", DISPLAY, size, 900, -0.01), size


def lockup_width(m=1.0):
    """The lockup's ink width for a mark of box side m (measured at a large
    size: font metrics are too coarse to trust at 1 px)."""
    ref = 1000.0
    a, b, _ = _lockup_words(ref)
    ink_w = (INK[1] - INK[0]) / 100 * ref
    return (ink_w + 0.363 * ref + a.adv + b.ink_x + b.ink_w) * m / ref


def lockup(cv, x, cy, m, second=TEXT):
    """The lockup with its ink starting at x and its centre line at cy.
    Returns its ink box (x0, y0, x1, y1)."""
    a, b, size = _lockup_words(m)
    bx = x - INK[0] / 100 * m
    cov, _ = mark_cov(cv, bx + m / 2, cy, m)
    tx = bx + INK[1] / 100 * m + 0.363 * m - a.ink_x
    base = cy + 0.35 * size
    gold = cv.mask(lambda cr: (a.path(cr, tx, base), cr.fill()))
    white = cv.mask(lambda cr: (b.path(cr, tx + a.adv, base), cr.fill()))
    cv.solid(cov, cv.mark)
    cv.solid(gold, cv.mark)
    cv.solid(white, second)
    x1 = tx + a.adv + b.ink_x + b.ink_w
    return (x, cy - RO / 100 * m, x1, cy + RO / 100 * m)


# ---- the designs (PROMPT 7) -------------------------------------------------
def d_sharp_gold(cv):
    F, m = cv.F, 0.34 * cv.s
    r2 = gold_field(cv)
    r = np.sqrt(r2)
    cv.glow(np.exp(-r2 / (2 * (0.30 * cv.s) ** 2)) * cv.calm, 0.0092)
    strength = (1 - smoothstep(0.45 * cv.s, 1.25 * cv.s, r)) * smoothstep(0.62 * m, 0.90 * m, r) * cv.calm
    cv.dots(F, 40 * cv.u, 1.25 * cv.u, strength)
    cov, _ = mark_cov(cv, F[0], F[1], m)
    cv.solid(cov, cv.mark)


def d_lockup(cv):
    F = cv.F
    k = lockup_width(1.0)
    m = min(0.150 * cv.s, 0.78 * cv.W / k)
    r2 = gold_field(cv)
    r = np.sqrt(r2)
    half = k * m / 2
    ex = np.exp(-(((cv.x - F[0]) / (0.30 * cv.s + 0.55 * half)) ** 2 + ((cv.y - F[1]) / (0.30 * cv.s)) ** 2) / 2)
    cv.glow(ex * cv.calm, 0.0092)
    clear = box_dist(cv, F[0] - half, F[1] - 0.5 * m, F[0] + half, F[1] + 0.72 * m)
    strength = (1 - smoothstep(0.45 * cv.s, 1.25 * cv.s, r)) * smoothstep(0.12 * m, 0.40 * m, clear) * cv.calm
    cv.dots(F, 40 * cv.u, 1.25 * cv.u, strength)
    lockup(cv, F[0] - half, F[1], m, cv.P["text"])
    url = Text("carino.systems", MONO, 0.105 * m, 500, 0.16)
    cv.over(cv.mask(lambda cr: (url.path(cr, F[0], F[1] + 0.62 * m, "c"), cr.fill())), cv.P["muted"])


def d_echo(cv):
    F = (0.42 * cv.W, cv.F[1]) if cv.shape == "ultrawide" else cv.F
    m = 0.21 * cv.s
    gold_field(cv, F)
    r, phi = echo(cv, F, m, cv.ink, strength=1.0 if cv.pal == "dark" else 0.85,
                  sheen=cv.pal == "dark", fade=cv.calm)
    # light leaving the mouth
    beam = np.exp(-(phi / math.radians(12)) ** 2 / 2) / (1 + (r / (0.80 * cv.s)) ** 2)
    beam *= smoothstep(0.10 * m, 0.46 * m, r)
    cv.glow(beam * cv.calm, 0.0130)
    cov, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(cov, cv.mark)


def d_contour(cv):
    F, m, s = cv.F, 0.17 * cv.s, cv.s
    r2 = gold_field(cv)
    r = np.sqrt(r2)
    px, py = (cv.x - F[0]) / s, (cv.y - F[1]) / s
    hill = 1.15 * np.exp(-(px * px + py * py) / (2 * 0.30 ** 2))
    f = hill + 0.90 * fbm(px / 0.70 + 11.3, py / 0.70 - 4.1, 4, seed=7, gain=0.42)
    g = f / 0.055                                   # one level per unit
    gy_, gx_ = np.gradient(g)
    slope = np.sqrt(gx_ * gx_ + gy_ * gy_)          # levels per pixel
    n = np.rint(g)
    d = np.abs(g - n) / np.maximum(slope, 1e-6)     # pixels to the nearest level
    index = (np.mod(n, 5) == 0)
    w = np.where(index, cv.px(1.9), cv.px(1.2))
    a = np.where(index, cv.a(0.70), cv.a(0.32))
    cov = np.clip(0.5 + w / 2 - d, 0, 1) * a
    cov *= smoothstep(0.0, 1.0 / (220 * cv.u), slope)         # no blobs where the land is flat
    cov *= 1 - 0.70 * smoothstep(0.30 * s, 1.30 * s, r)
    cov *= smoothstep(0.52 * m, 0.74 * m, r) * cv.calm
    cv.glow(hill * hill * cv.calm, 0.0060)     # a little gold on the high ground
    cv.over(cov, cv.ink)
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


def d_fleet(cv):
    s = cv.s
    F = (cv.F[0] + 0.06 * s, cv.F[1])       # the figure opens to the right, so its centre sits right of the canvas's
    m, g, knock = 0.20 * s, 0.038 * s, 0.031 * s
    gold_field(cv, F)
    radii = [0.190 * s, 0.282 * s, 0.374 * s]
    stems = [(stem, label) for stem, label in MARKS_PY.MARKS if stem in MARKS_PY.P]
    counts = [int(round(len(stems) * r / sum(radii))) for r in radii]
    counts[-1] = len(stems) - sum(counts[:-1])
    span = 2 * math.pi - 2 * THETA
    glyphs, spots, i = SvgMask(cv), [], 0
    for rad, n in zip(radii, counts):
        for j in range(n):
            # from the upper tip, counter-clockwise as seen (y runs down, so the angle falls)
            a = -THETA - span / n * (j + 0.5)
            x, y = F[0] + rad * math.cos(a), F[1] + rad * math.sin(a)
            stem, label = stems[i]
            svg = MARKS_PY.glyph_svg(label, MARKS_PY.P[stem])
            glyphs.draw(Rsvg.Handle.new_from_data(svg.encode()), x - g / 2, y - g / 2, g, g)
            spots.append((x, y))
            i += 1
    holes = cv.mask(lambda cr: [(cr.arc(x, y, knock, 0, 2 * math.pi), cr.fill()) for x, y in spots])
    L = cv.layer()
    L.cr.set_line_width(cv.px(1.2))
    L.cr.set_line_cap(cairo.LINE_CAP_BUTT)
    L.source(cv.ink, cv.a(0.22))
    for rad in radii:
        L.cr.new_sub_path()
        L.cr.arc(F[0], F[1], rad, THETA, 2 * math.pi - THETA)
        L.cr.stroke()
    L.put(fade=(1 - holes) * cv.calm)
    cv.over(glyphs.array() * cv.calm, cv.P["sec"])
    cov, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(cov, cv.mark)
    cv.meta["glyphs"] = len(stems)


def d_construction(cv):
    s, u = cv.s, cv.u
    F = {"ultrawide": (0.40 * cv.W, 0.50 * cv.H), "wide": (0.44 * cv.W, 0.48 * cv.H),
         "portrait": (0.52 * cv.W, 0.38 * cv.H)}[cv.shape]
    m = 0.50 * s
    k = m / 100.0
    bx, by = F[0] - m / 2, F[1] - m / 2

    def P(x, y):
        return bx + x * k, by + y * k

    r = np.sqrt(gold_field(cv, F))
    dot_grid(cv, (bx, by), 10 * k, 1.1 * u, BORDER, (1 - smoothstep(0.40 * s, 1.05 * s, r)) * cv.calm)

    L = cv.layer()
    cr = L.cr
    lw = cv.px(1.2)
    lab, small = max(10.0, 13.5 * u), max(9.0, 11.0 * u)
    dash, dashdot = [7 * u, 6 * u], [16 * u, 5 * u, 2.5 * u, 5 * u]
    cx, cy = P(CX, CY)

    def line(p, q, colour=RULE, pattern=None, width=lw):
        cr.set_line_width(width)
        cr.set_dash(pattern or [])
        L.source(colour)
        cr.move_to(*p)
        cr.line_to(*q)
        cr.stroke()

    def arc(radius, a0, a1, pattern=None, colour=RULE):
        cr.set_line_width(lw)
        cr.set_dash(pattern or [])
        L.source(colour)
        cr.new_sub_path()
        cr.arc(cx, cy, radius * k, a0, a1)
        cr.stroke()

    def arrow(tip, angle):
        """A filled head with its tip at tip, pointing along angle."""
        ln, hw = 9 * u, 2.7 * u
        cr.set_dash([])
        L.source(MUTED)
        cr.save()
        cr.translate(*tip)
        cr.rotate(angle)
        cr.move_to(0, 0)
        cr.line_to(-ln, hw)
        cr.line_to(-ln, -hw)
        cr.close_path()
        cr.fill()
        cr.restore()

    def label(text, x, y, anchor="c", colour="#e5e5e5", size=lab, turn=0.0, weight=500, family=MONO, tracking=0.04):
        t = Text(text, family, size, weight, tracking)
        L.source(colour)
        cr.save()
        cr.translate(x, y)
        cr.rotate(turn)
        t.path(cr, 0, 0, anchor)
        cr.fill()
        cr.restore()
        return t

    # the box, its corner ticks and the centre lines
    cr.set_dash([])
    cr.set_line_width(lw)
    L.source(BORDER)
    cr.rectangle(bx, by, m, m)
    cr.stroke()
    for x, y, sx, sy in ((0, 0, -1, -1), (100, 0, 1, -1), (0, 100, -1, 1), (100, 100, 1, 1)):
        line(P(x, y), P(x + 4 * sx, y))
        line(P(x, y), P(x, y + 4 * sy))
    line(P(-8, CY), P(CX, CY), pattern=dashdot)
    line(P(CX + RC, CY), P(108, CY), pattern=dashdot)
    line(P(CX, -8), P(CX, 108), pattern=dashdot)
    # the three circles, completed across the mouth, and the mouth itself
    for rad in (RO, RC, RI):
        arc(rad, -THETA, THETA, pattern=dash)
    for sgn in (-1, 1):
        line((cx, cy), (cx + 58 * k * math.cos(THETA), cy + sgn * 58 * k * math.sin(THETA)))
    arc(52, -THETA, THETA, colour=MUTED)
    for sgn in (-1, 1):                      # heads on the angle arc, along its tangent
        tip = (cx + 52 * k * math.cos(THETA), cy + sgn * 52 * k * math.sin(THETA))
        arrow(tip, sgn * (THETA + math.pi / 2))
    label(f"{math.degrees(2 * THETA):.1f}°", cx + 55.5 * k * math.cos(math.radians(21)),
          cy - 55.5 * k * math.sin(math.radians(21)) + 0.35 * lab, "l")
    # radius: along the axis, through the mouth, to the centreline
    line((cx, cy), (cx + RC * k, cy), colour=MUTED)
    arrow((cx + RC * k, cy), 0.0)
    label(f"R {RC:.2f}", cx + 0.5 * RC * k, cy - 0.75 * lab, "c")
    label(f"({CX:.2f}, {CY:.2f})", cx - 0.8 * lab, cy + 1.6 * lab, "r", colour=MUTED, size=small)
    cr.set_dash([])
    L.source(MUTED)
    cr.arc(cx, cy, 2.2 * u, 0, 2 * math.pi)
    cr.fill()
    # stroke width: above the box
    ya = -7.0
    for x in (CX - RO, CX - RI):
        line(P(x, CY - RO - 2), P(x, ya - 3), colour=RULE)
    line(P(CX - RO, ya), P(CX - RI, ya), colour=MUTED)
    arrow(P(CX - RO, ya), math.pi)
    arrow(P(CX - RI, ya), 0.0)
    label(f"{SW:.2f}", P((CX - RO + CX - RI) / 2, ya)[0], P(0, ya)[1] - 0.7 * lab, "c")
    # outer diameter: left of the box
    xa = -9.0
    for y in (CY - RO, CY + RO):
        line(P(CX, y), P(xa - 3, y), colour=RULE)
    line(P(xa, CY - RO), P(xa, CY + RO), colour=MUTED)
    arrow(P(xa, CY - RO), -math.pi / 2)
    arrow(P(xa, CY + RO), math.pi / 2)
    px_, py_ = P(xa, CY)
    label(f"Ø {2 * RO:.2f}", px_ - 0.75 * lab, py_, "c", turn=-math.pi / 2)
    # bowl diameter: below the box
    yb = 108.0
    for x in (CX - RI, CX + RI):
        line(P(x, CY + RO + 2), P(x, yb + 3), colour=RULE)
    line(P(CX - RI, yb), P(CX + RI, yb), colour=MUTED)
    arrow(P(CX - RI, yb), math.pi)
    arrow(P(CX + RI, yb), 0.0)
    label(f"Ø {2 * RI:.2f}", P(CX, yb)[0], P(0, yb)[1] + 1.45 * lab, "c")
    label("100 × 100", P(100, 0)[0], P(0, 0)[1] - 0.9 * lab, "r", colour=MUTED, size=small)

    # the title block
    bw, rh = 41 * lab, 2.7 * lab
    tx1, ty1 = cv.W - 0.06 * s, cv.H - 0.075 * s
    if cv.shape == "portrait":
        tx1 = (cv.W + bw) / 2
    tx0, ty0 = tx1 - bw, ty1 - 3 * rh
    cr.set_dash([])
    cr.set_line_width(lw)
    L.source(BORDER)
    cr.rectangle(tx0, ty0, bw, 3 * rh)
    cr.stroke()
    for i in (1, 2):
        cr.move_to(tx0, ty0 + i * rh)
        cr.line_to(tx1, ty0 + i * rh)
        cr.stroke()
    pad = 0.9 * lab

    def cell(col_x, row, head, value, **kw):
        y = ty0 + row * rh
        label(head, col_x + pad, y + 0.95 * lab, "l", colour=MUTED, size=0.70 * lab, tracking=0.14)
        label(value, col_x + pad, y + 2.15 * lab, "l", **kw)

    split = tx0 + 0.56 * bw
    cr.move_to(split, ty0)
    cr.line_to(split, ty0 + rh)
    cr.stroke()
    cell(tx0, 0, "CARINO.SYSTEMS", "CARINO SYSTEMS", family=DISPLAY, weight=900, size=1.25 * lab, tracking=0.02)
    cell(split, 0, "DRAWING", "THE MARK")
    cell(tx0, 1, "PATH", PATH_D)
    thirds = [tx0, tx0 + 0.40 * bw, tx0 + 0.66 * bw]
    for x in thirds[1:]:
        cr.move_to(x, ty0 + 2 * rh)
        cr.line_to(x, ty1)
        cr.stroke()
    cell(thirds[0], 2, "STROKE", f"{SW:.2f} · BUTT")
    cell(thirds[1], 2, "COLOUR", GOLD.upper())
    cell(thirds[2], 2, "1 UNIT", f"{k:.2f} PX")
    L.put(fade=cv.calm)
    cov, _ = mark_cov(cv, F[0], F[1], m)
    cv.solid(cov, cv.mark)


def d_macro(cv):
    W, H, u = cv.W, cv.H, cv.u
    m = {"ultrawide": 1.44 * H, "wide": 1.30 * H, "portrait": 1.22 * W}[cv.shape]
    C = (0.50 * W, 0.46 * H) if cv.shape == "portrait" else (0.54 * W, 0.50 * H)
    r = np.sqrt(gold_field(cv, C, 0.80))
    cov, ring = mark_cov(cv, C[0], C[1], m, solid=False)
    # one lattice of dots; a dot is gold when its centre is inside the C
    pitch = max(4, int(round(24 * u)))
    ox, oy = math.floor(ring[0]) + 0.5, math.floor(ring[1]) + 0.5
    ix = np.floor((cv.x - ox + pitch / 2) / pitch)
    iy = np.floor((cv.y - oy + pitch / 2) / pitch)
    cxp, cyp = ox + ix * pitch, oy + iy * pitch
    inside = cov[np.clip(cyp.astype(np.int32), 0, H - 1), np.clip(cxp.astype(np.int32), 0, W - 1)] > 0.5
    d = np.sqrt((cv.x - cxp) ** 2 + (cv.y - cyp) ** 2)
    cv.over(cov * cv.calm, cv.mark, {"dark": css(MACRO_TONE, GOLD), "white": 0.12, "blue": 0.0, "pink": 0.12}[cv.pal])
    small = np.clip(0.5 + 1.25 * u - d, 0, 1) * cv.calm
    cv.over(small * ~inside * (1 - smoothstep(0.50 * cv.s, 1.60 * cv.s, r)), cv.P["dot"], cv.dot_gain)
    big = 2.5 * u if cv.pal == "dark" else 3.4 * u      # on paper the print is heavier, and solid
    cv.over(np.clip(0.5 + big - d, 0, 1) * cv.calm * inside, cv.mark, css(0.80, GOLD) if cv.pal == "dark" else 1.0)


BLUE, PURPLE, PINK = mix("#8ab4f8", "#1a73e8", 0.4), mix("#c58af9", "#8430ce", 0.4), mix("#ff8bcb", "#c2185b", 0.4)


def d_aurora(cv):
    W, H, s, F = cv.W, cv.H, cv.s, cv.F
    xs, ys = cv.x / s, cv.y / s
    across = cv.x / W
    zero = np.zeros((1, 1), np.float32)
    light = 0.0
    # two curtains: each has a firm lower edge that rises to the right, and a long tail upward
    for base, rise, wob, tail, gain, seed in ((0.80, 0.40, 0.085, 0.26, 1.00, 21), (0.52, 0.34, 0.060, 0.17, 0.38, 43)):
        edge = H * (base - rise * smoothstep(0.0, 1.0, across)) + s * wob * fbm(xs / 0.80 + seed, zero + 5.0, 2, seed=seed) / 0.5
        d = (edge - cv.y) / s
        body = np.where(d > 0, np.exp(-np.maximum(d, 0) / tail), np.exp(-(np.minimum(d, 0) / 0.040) ** 2))
        rays = 0.84 + 0.40 * fbm(xs / 0.17 + seed, ys / 1.60, 2, seed=seed + 7)
        light = light + gain * body * np.clip(rays, 0.25, 1.4)
    wb = np.exp(-((across - 0.05) / 0.30) ** 2 / 2)
    wp = np.exp(-((across - 0.50) / 0.24) ** 2 / 2)
    wk = np.exp(-((across - 0.95) / 0.30) ** 2 / 2)
    hue = (wb[..., None] * lin(BLUE) + wp[..., None] * lin(PURPLE) + wk[..., None] * lin(PINK)) / (wb + wp + wk)[..., None]
    light = light * (1 - 0.65 * np.exp(-(cv.dist(*F) / (0.30 * s)) ** 2 / 2)) * cv.calm
    cv.img += hue * (light * 0.20)[..., None]
    cov, _ = mark_cov(cv, F[0], F[1], 0.26 * s)
    cv.solid(cov, cv.mark)


def d_daylight(cv):
    F, s, m = cv.F, cv.s, 0.26 * cv.s
    r = cv.dist(*F)
    v = l2s(cv.img)                                  # blend the light field as the site's CSS does
    lift = np.exp(-(r / (0.50 * s)) ** 2 / 2)[..., None]
    v += (np.array(rgb8("#ffffff"), np.float32) / 255 - v) * lift
    hz = np.exp(-(((cv.x - 0.18 * cv.W) / (0.80 * s)) ** 2 + ((cv.y + 0.14 * cv.H) / (0.62 * s)) ** 2) / 2)
    v += (np.array((66, 133, 244), np.float32) / 255 - v) * (0.20 * hz)[..., None]
    cv.img[:] = s2l(v)
    strength = (1 - smoothstep(0.45 * s, 1.25 * s, r)) * smoothstep(0.62 * m, 0.90 * m, r) * cv.calm
    dot_grid(cv, F, 40 * cv.u, 1.25 * cv.u, "#d2dcec", strength)
    echo(cv, F, m, "#7b8aa3", strength=0.85, sheen=False, fade=cv.calm)
    cov, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(cov, cv.mark)


# ---- 7.8 the blueprint ------------------------------------------------------
PAPER, FIBRE, TUNNEL = "#1b4f8c", "#06b6d4", "#14b8a6"
ICONS = {   # Topo's own 24-grid device icons (Topo/js/ui.js), stroke 2, round
    "cloud": '<path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z"/>',
    "firewall": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "server": '<rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/><path d="M6 6h.01M6 18h.01"/>',
    "pc": '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
    "dicom": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "container": '<rect x="2" y="7" width="20" height="12" rx="1"/><path d="M6 7v12M10 7v12M14 7v12M18 7v12"/>',
    "l3switch": '<rect x="2" y="9" width="20" height="7" rx="2"/><path d="M6 12.5h12"/><path d="M8 6l3-3 3 3M8 19l3 3 3-3"/>',
    "vpn": '<rect x="4" y="10" width="16" height="10" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/><circle cx="12" cy="15" r="1"/><path d="M12 16v2"/>',
}
ZONES = [   # name, VLAN, ink, the two devices: the showcase network, as authored
    ("Medical imaging", 20, "#f9a8d4", (("dicom", "Carino DICOM gateway"), ("server", "PACS archive"))),
    ("Linux infrastructure", 10, "#6ee7b7", (("server", "Fedora appliance"), ("server", "RHEL virtualization"))),
    ("Telephony", 40, "#67e8f9", (("server", "Asterisk PBX"), ("server", "Cisco / Avaya"))),
    ("Self-hosted AI", 50, "#fca5a5", (("server", "Cerberus LLM runtime"), ("server", "GPU inference node"))),
    ("End-user support", 30, "#fcd34d", (("pc", "Linux desktop"), ("pc", "Windows / Mac"))),
    ("Containers and web", 80, "#fdba74", (("container", "OCI image"), ("container", "nginx 1.31.9"))),
    ("Security and monitoring", 60, "#bef264", (("server", "Topo (network docs)"), ("server", "CVE tracking"))),
    ("Business systems", 70, "#c4b5fd", (("server", "ERP / accounting"), ("server", "Databases and backup"))),
]


def _network(portrait):
    """The showcase network in map units: devices, zones and links."""
    if portrait:
        cols, rows = (0, 560), (520, 770, 1020, 1270)
        slots = [(cols[0], rows[0]), (cols[0], rows[1]), (cols[1], rows[0]), (cols[1], rows[1]),
                 (cols[0], rows[2]), (cols[0], rows[3]), (cols[1], rows[2]), (cols[1], rows[3])]
        core, fw, vpn, inet, branch = (365, 895), (365, 300), (545, 300), (365, 150), (545, 150)
    else:
        xs = (-10, 390, 1040, 1440)
        slots = [(x, 190) for x in xs] + [(x, 570) for x in xs]
        core, fw, vpn, inet, branch = (800, 380), (710, 190), (890, 190), (710, 40), (890, 40)
    nodes = {
        "inet": (inet, "cloud", "Internet", []),
        "branch": (branch, "cloud", "Remote clinic", []),
        "fw": (fw, "firewall", "Firewall", ["203.0.113.2/30", "10.94.0.1/30 (+1)"]),
        "vpn": (vpn, "vpn", "VPN gateway", ["10.94.1.2/30"]),
        "core": (core, "l3switch", "Core switch", ["10.94.0.2/30", "10.94.20.1/24 (+7)"]),
    }
    zones, hosts = [], []
    for (name, vlan, ink, devs), (x, y) in zip(ZONES, slots):
        for j, (kind, label) in enumerate(devs):
            key = f"z{vlan}_{j}"
            nodes[key] = ((x + 170 * j, y), kind, label, [f"10.94.{vlan}.{11 + j}/24"])
            hosts.append(key)
        zones.append((f"{name} · 10.94.{vlan}.0/24 · VLAN {vlan}", ink, x - 58, y - 48, x + 228, y + 86))
    return nodes, zones, hosts


def d_blueprint(cv):
    W, H, s = cv.W, cv.H, cv.s
    portrait = cv.shape == "portrait"
    nodes, zones, hosts = _network(portrait)
    xs0 = min(z[2] for z in zones) - 8
    xs1 = max(z[4] for z in zones) + 8
    ys0 = min(n[0][1] for n in nodes.values()) - 32
    ys1 = max(z[5] for z in zones) + 8
    # where the drawing goes, and how big (PROMPT 7.8); 20 map units land on whole pixels
    if cv.shape == "ultrawide":
        region = (0.375 * W, 0.10 * H, 0.975 * W, 0.94 * H)
    elif cv.shape == "wide":
        region = (0.06 * W, 0.30 * H, 0.94 * W, 0.95 * H)
    else:
        region = (0.05 * W, 0.235 * H, 0.95 * W, 0.955 * H)
    k = min((region[2] - region[0]) / (xs1 - xs0), (region[3] - region[1]) / (ys1 - ys0))
    k = math.floor(k * 20) / 20
    ox = round((region[0] + region[2]) / 2 - k * (xs0 + xs1) / 2)
    oy = round((region[1] + region[3]) / 2 - k * (ys0 + ys1) / 2)

    def P(p):
        return ox + p[0] * k, oy + p[1] * k

    def rrect(cr, x0, y0, x1, y1, rad):
        cr.new_sub_path()
        cr.arc(x1 - rad, y0 + rad, rad, -math.pi / 2, 0)
        cr.arc(x1 - rad, y1 - rad, rad, 0, math.pi / 2)
        cr.arc(x0 + rad, y1 - rad, rad, math.pi / 2, math.pi)
        cr.arc(x0 + rad, y0 + rad, rad, math.pi, 1.5 * math.pi)
        cr.close_path()

    # 1. the zones' washes, then the ruling over them
    A = cv.layer()
    for _, ink, x0, y0, x1, y1 in zones:
        A.source(mix(PAPER, ink, 0.09))
        rrect(A.cr, *P((x0, y0)), *P((x1, y1)), 14 * k)
        A.cr.fill()
    A.put()
    lw = max(1.0, round(cv.u))
    rule = 0.0
    for pitch, alpha in ((20 * k, 0.08), (100 * k, 0.20)):
        dxl = np.abs(np.mod(cv.x - ox - 0.5 + pitch / 2, pitch) - pitch / 2)
        dyl = np.abs(np.mod(cv.y - oy - 0.5 + pitch / 2, pitch) - pitch / 2)
        near = np.maximum(np.clip(0.5 + lw / 2 - dxl, 0, 1), np.clip(0.5 + lw / 2 - dyl, 0, 1))
        rule = np.maximum(rule, near * css(alpha))
    cv.over(rule * cv.calm, TEXT)

    # 2. the drawing
    B = cv.layer()
    cr = B.cr
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    for _, ink, x0, y0, x1, y1 in zones:
        B.source(ink, 0.85)
        cr.set_line_width(max(1.0, 1.5 * k))
        cr.set_dash([7 * k, 5 * k])
        rrect(cr, *P((x0, y0)), *P((x1, y1)), 14 * k)
        cr.stroke()
    cr.set_dash([])
    cx_, cy_ = nodes["core"][0]
    # every device to the core
    order = sorted(hosts, key=lambda h: (nodes[h][0][1], nodes[h][0][0]))
    for h in order:
        (x, y), *_ = nodes[h]
        B.source(TEXT, 0.85)
        cr.set_line_width(max(1.0, 2 * k))
        if portrait:      # leave flat toward the core's column, arrive upright
            rank = sorted(n for n in order if (nodes[n][0][1] < cy_) == (y < cy_)).index(h)
            ax = cx_ + (rank - 3.5) * 4.6
            ay = cy_ - 24 if y < cy_ else cy_ + 24
            ctrl = (ax, y)
        else:             # leave steeply, arrive flat (as Topo draws them)
            side = [n for n in order if (nodes[n][0][0] < cx_) == (x < cx_)]
            rank = sorted(side, key=lambda n: (nodes[n][0][1], abs(nodes[n][0][0] - cx_))).index(h)
            ay = cy_ + (rank - 3.5) * 4.6
            ax = cx_ - 24 if x < cx_ else cx_ + 24
            ctrl = ((x + ax) / 2, ay)
        p0, p1, p2 = P((x, y)), P(ctrl), P((ax, ay))
        cr.move_to(*p0)
        cr.curve_to(p0[0] + 2 / 3 * (p1[0] - p0[0]), p0[1] + 2 / 3 * (p1[1] - p0[1]),
                    p2[0] + 2 / 3 * (p1[0] - p2[0]), p2[1] + 2 / 3 * (p1[1] - p2[1]), *p2)
        cr.stroke()
    for a, b, colour, pattern, width in (("inet", "fw", FIBRE, [], 2), ("fw", "core", FIBRE, [], 2),
                                         ("fw", "vpn", TEXT, [], 2), ("vpn", "branch", TUNNEL, [10, 6], 2.5)):
        B.source(colour, 0.85 if colour == TEXT else 1.0)
        cr.set_line_width(max(1.0, width * k))
        cr.set_dash([v * k for v in pattern])
        cr.move_to(*P(nodes[a][0]))
        cr.line_to(*P(nodes[b][0]))
        cr.stroke()
    cr.set_dash([])
    # devices over the links, then their labels
    icons = SvgMask(cv)
    for key, ((x, y), kind, name, ips) in nodes.items():
        x0, y0 = P((x - 24, y - 24))
        x1, y1 = P((x + 24, y + 24))
        rrect(cr, x0, y0, x1, y1, 10 * k)
        B.source(PAPER)
        cr.fill_preserve()
        B.source(TEXT)
        cr.set_line_width(max(1.0, 2 * k))
        cr.set_dash([5 * k, 4 * k] if kind == "container" else [])
        cr.stroke()
        cr.set_dash([])
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#fff" '
               f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONS[kind]}</svg>')
        ix, iy = P((x - 12, y - 12))
        icons.draw(Rsvg.Handle.new_from_data(svg.encode()), ix, iy, 24 * k, 24 * k)
        lines = [(name, SANS, 12.5, 600, 1.0)] + [(ip, MONO, 9.8, 400, 0.70) for ip in ips]
        lx, anchor, yy = x, "c", y + 24 + 17
        if portrait and key == "core":       # the links run above and below it, so its label goes beside
            lx, anchor, yy = x - 34, "r", y - 13 * (len(lines) - 1) / 2 + 4
        for text, fam, size, weight, alpha in lines:
            if size * k >= 8.0:
                t = Text(text, fam, size * k, weight)
                tx, ty = P((lx, yy))
                t.path(cr, tx, ty, anchor)
                B.source(PAPER)
                cr.set_line_width(3.2 * k)
                cr.stroke_preserve()
                B.source(TEXT, alpha)
                cr.fill()
            yy += 13
    for title, ink, x0, y0, x1, y1 in zones:
        if 11.5 * k < 8.0:
            continue
        t = Text(title, MONO, 11.5 * k, 600)
        tx0, ty1 = P((x0, y0 - 6))
        if portrait and x0 > cx_:
            tx0 = P((x1, 0))[0] - (t.w + 16 * k)
        th = 21 * k
        rrect(cr, tx0, ty1 - th, tx0 + t.w + 16 * k, ty1, 4 * k)
        B.source(mix(PAPER, ink, 0.14))
        cr.fill_preserve()
        B.source(ink, 0.9)
        cr.set_line_width(max(1.0, 1.0 * k))
        cr.stroke()
        t.path(cr, tx0 + 8 * k, ty1 - th / 2 + 0.35 * 11.5 * k, "l")
        B.source(ink)
        cr.fill()
    B.put(fade=cv.calm)
    cv.over(icons.array() * cv.calm, TEXT)

    # 3. the paper darkens toward the corners, then the lockup goes on top, exact
    far = math.hypot(W / 2, H / 2)
    cv.img *= (1 - 0.20 * smoothstep(0.35, 1.0, cv.dist(W / 2, H / 2) / far))[..., None]
    kk = lockup_width(1.0)
    if cv.shape == "ultrawide":
        m = min(0.118 * s, 0.30 * W / kk)
        lockup(cv, 0.065 * W, 0.50 * H, m)
    else:
        m = min(0.105 * s, 0.74 * W / kk)
        lockup(cv, W / 2 - kk * m / 2, (0.12 if portrait else 0.17) * H, m)
    cv.meta["scale"] = k


# ---- the second set (PROMPT 7.11 to 7.16) -----------------------------------
def level_lines(cv, g, slope, width):
    """Coverage of the lines where g is a whole number; slope is |grad g| in
    levels per pixel, so the distance to the nearest line is in pixels."""
    d = np.abs(g - np.rint(g)) / np.maximum(slope, 1e-6)
    return np.clip(0.5 + cv.px(width) / 2 - d, 0, 1)


def d_flow(cv):
    F, s, m = cv.F, cv.s, 0.20 * cv.s
    r2 = gold_field(cv)
    r = np.sqrt(r2)
    cv.glow(np.exp(-r2 / (2 * (0.30 * s) ** 2)) * cv.calm, 0.0092)
    # streamlines of a uniform flow past a cylinder: psi = y (1 - a^2 / r^2)
    a = (RO / 100 + 0.16) * m
    dx, dy = cv.x - F[0], cv.y - F[1]
    rr = np.maximum(r2, 1.0)
    h = 22 * cv.u
    g = dy * (1 - a * a / rr) / h + 0.5
    gx = dy * (2 * a * a * dx / (rr * rr)) / h
    gy = ((1 - a * a / rr) + dy * (2 * a * a * dy / (rr * rr))) / h
    slope = np.sqrt(gx * gx + gy * gy)
    cov = level_lines(cv, g, slope, 1.2) * cv.a(0.34)
    cov *= smoothstep(0.0, 1.0 / (220 * cv.u), slope)          # nothing at the two still points
    cov *= smoothstep(a, a + 0.03 * m, r)
    cov *= 1 - 0.70 * smoothstep(0.35 * s, 1.30 * s, r)
    cv.over(cov * cv.calm, cv.ink)
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


def d_ridge(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    C = (0.5 * W, (0.22 if cv.shape == "portrait" else 0.25) * H)
    m = 0.15 * s
    gold_field(cv, C)
    xs = (cv.x - 0.5 * W) / s
    zero = np.zeros((1, 1), np.float32)
    env = np.exp(-(xs / 0.42) ** 2 / 2)
    top, bottom = 0.50 * H, 0.96 * H
    n = int(math.ceil((bottom - top) / (18 * u)))
    w = cv.px(1.3)
    cov = np.zeros((H, W), np.float32)
    for i in range(n + 1):                      # back to front: each ridge hides what is behind it
        t = i / n
        nz = fbm(xs / 0.30 + 3.7, zero + 6.0 * t, 3, seed=11)
        f = top + (bottom - top) * t - 0.16 * s * env * np.clip(0.5 + 1.1 * nz, 0.0, 1.0)
        df = np.gradient(f[0])[None, :]
        d = (cv.y - f) / np.sqrt(1 + df * df)   # pixels below the ridge line
        cov *= np.clip(0.5 - d, 0, 1)
        np.maximum(cov, np.clip(0.5 + w / 2 - np.abs(d), 0, 1) * cv.a(0.20 + 0.45 * t), out=cov)
    side = 1 - 0.65 * smoothstep(0.50, 1.40, np.abs(xs))
    cv.over(cov * side * cv.calm, cv.ink)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


def d_wake(cv):
    s = cv.s
    F = (0.36 * cv.W, cv.F[1]) if cv.shape != "wide" else (0.38 * cv.W, cv.F[1])
    m = 0.21 * s
    gold_field(cv, F)
    dx, dy = cv.x - F[0], cv.y - F[1]
    r = np.sqrt(dx * dx + dy * dy)
    phi = np.arctan2(dy, dx)
    lam, w = 20 * cv.u, cv.px(1.1)
    clear = F[0] + (RO / 100 * math.cos(THETA) + 0.10) * m
    shape = smoothstep(clear, clear + 0.45 * m, cv.x) * np.exp(-(phi / math.radians(27)) ** 2 / 2)
    shape = shape / (1 + (r / (0.95 * s)) ** 2) * cv.calm
    for sign in (-1, 1):                        # one family of circles from each end of the C
        q = cv.dist(F[0] + RC / 100 * m * math.cos(THETA), F[1] + sign * RC / 100 * m * math.sin(THETA))
        d = np.abs(q - lam * np.rint(q / lam))
        cv.over(np.clip(0.5 + w / 2 - d, 0, 1) * shape, cv.ink, cv.a(0.46))
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


def d_horizon(cv):
    s, F = cv.s, cv.F
    m = 0.20 * s
    yh = F[1] + 0.14 * s
    C = (F[0], yh - 0.60 * m)
    gold_field(cv, C)
    t = cv.y - yh                               # pixels below the horizon
    dx = cv.x - F[0]
    ts = np.maximum(t, 0.5)
    cv.glow(np.exp(-((dx / (0.50 * s)) ** 2 + (t / (0.09 * s)) ** 2) / 2) * cv.calm, 0.0110)

    def floor(g, slope):                        # lines too close together to draw are left out
        return level_lines(cv, g, slope, 1.2) * (1 - smoothstep(0.12, 0.30, slope))

    g1 = dx / (0.40 * ts)                       # lines running away from the eye
    s1 = np.sqrt(1 + (dx / ts) ** 2) / (0.40 * ts)
    g2 = 2.25 * s / ts                          # lines across, square cells on the floor
    s2 = 2.25 * s / (ts * ts)
    cov = np.maximum(floor(g1, s1), floor(g2, s2))
    cov = cov * smoothstep(0.0, 0.10 * s, t) * (1 - 0.75 * smoothstep(0.50 * s, 1.50 * s, np.abs(dx)))
    cv.over(cov * cv.calm, cv.ink, cv.a(0.36))
    line = np.clip(0.5 + cv.px(1.2) / 2 - np.abs(t), 0, 1) * np.exp(-(dx / (0.70 * s)) ** 2 / 2)
    cv.over(line * cv.calm, cv.ink, cv.a(0.55))
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


def d_prism(cv):
    s = cv.s
    F = (0.40 * cv.W, cv.F[1]) if cv.shape == "ultrawide" else ((0.36 * cv.W, cv.F[1]) if cv.shape == "portrait" else cv.F)
    m = 0.24 * s
    dx, dy = cv.x - F[0], cv.y - F[1]
    r = np.sqrt(dx * dx + dy * dy)
    phi = np.arctan2(dy, dx)
    fall = smoothstep(0.10 * m, 0.46 * m, r) / (1 + (r / (0.60 * s)) ** 2) * cv.calm
    for hue, angle in ((BLUE, -20), (PURPLE, 0), (PINK, 20)):
        beam = np.exp(-((phi - math.radians(angle)) / math.radians(8.5)) ** 2 / 2)
        cv.add(beam * fall, hue, 0.24)
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


def d_graph(cv):
    F, s, m = cv.F, cv.s, 0.26 * cv.s
    r = cv.dist(*F)
    v = l2s(cv.img)                                  # blend the light field as the site's CSS does
    v += (1.0 - v) * np.exp(-(r / (0.50 * s)) ** 2 / 2)[..., None]
    cv.img[:] = s2l(v)
    pitch = max(4, int(round(20 * cv.u)))            # whole pixels, so every line is the same line
    ox, oy = math.floor(F[0]) + 0.5, math.floor(F[1]) + 0.5
    w = cv.px(1.0)
    strength = (1 - 0.65 * smoothstep(0.55 * s, 1.30 * s, r)) * smoothstep(0.62 * m, 0.90 * m, r) * cv.calm
    for p, colour, alpha in ((pitch, "#d2dcec", 0.60), (5 * pitch, "#7b8aa3", 0.40)):
        gx = np.abs(np.mod(cv.x - ox + p / 2, p) - p / 2)
        gy = np.abs(np.mod(cv.y - oy + p / 2, p) - p / 2)
        cv.over(np.clip(0.5 + w / 2 - np.minimum(gx, gy), 0, 1) * strength, colour, alpha)
    cov, _ = mark_cov(cv, F[0], F[1], m)
    cv.solid(cov, cv.mark)


# ---- the third set (PROMPT 7.17 to 7.25) ------------------------------------
def mouth(r, phi):
    """Coverage of everything outside the mark's mouth wedge, cut on its two rays."""
    return np.clip(0.5 + r * np.sin(np.clip(np.abs(phi) - THETA, -math.pi / 2, math.pi / 2)), 0, 1)


def curve(cv, yv, width):
    """Coverage of the curve y = yv(x), yv one row (1, W), by its distance in pixels."""
    df = np.gradient(yv[0])[None, :]
    return np.clip(0.5 + cv.px(width) / 2 - np.abs(cv.y - yv) / np.sqrt(1 + df * df), 0, 1)


def d_dial(cv):
    F, s, m = cv.F, cv.s, 0.20 * cv.s
    r2 = gold_field(cv)
    cv.glow(np.exp(-r2 / (2 * (0.30 * s) ** 2)) * cv.calm, 0.0092)
    r = np.sqrt(r2)
    phi = np.arctan2(cv.y - F[1], cv.x - F[0])
    open_ = mouth(r, phi) * cv.calm
    w = cv.px(1.2)
    for R, gain in ((0.21 * s, 1.00), (0.31 * s, 0.70), (0.43 * s, 0.45)):
        cv.over(np.clip(0.5 + w / 2 - np.abs(r - R), 0, 1) * open_ * gain, cv.ink, cv.a(0.22))
        for step, length, alpha in ((2, 0.012 * s, 0.34), (10, 0.028 * s, 0.70)):
            st = math.radians(step)
            arc = r * np.abs(phi - st * np.rint(phi / st))
            tick = np.clip(0.5 + w / 2 - arc, 0, 1) * np.clip(0.5 + r - R, 0, 1) * np.clip(0.5 + R + length - r, 0, 1)
            cv.over(tick * open_ * gain, cv.ink, cv.a(alpha))
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


def d_lattice(cv):
    F, s, m = cv.F, cv.s, 0.26 * cv.s
    r = np.sqrt(gold_field(cv))
    pitch, w = 46 * cv.u, cv.px(1.1)
    strength = (1 - 0.80 * smoothstep(0.40 * s, 1.30 * s, r)) * smoothstep(0.62 * m, 0.90 * m, r) * cv.calm
    dx, dy = cv.x - F[0], cv.y - F[1]
    for deg in (0, 60, 120):                    # the three families of an isometric grid
        g = (dx * math.cos(math.radians(deg)) + dy * math.sin(math.radians(deg))) / pitch
        cv.over(np.clip(0.5 + w / 2 - np.abs(g - np.rint(g)) * pitch, 0, 1) * strength, cv.ink, cv.a(0.22))
    cov, _ = mark_cov(cv, F[0], F[1], m)
    cv.solid(cov, cv.mark)


def d_meridian(cv):
    W, H, s = cv.W, cv.H, cv.s
    top = (0.62 if cv.shape == "portrait" else 0.66) * H
    Rg, m = 1.10 * s, 0.17 * s
    gx0, gy0 = 0.5 * W, top + Rg
    C = (0.5 * W, top - 0.30 * s)
    gold_field(cv, C)
    cv.glow(np.exp(-(((cv.x - gx0) / (0.45 * s)) ** 2 + ((cv.y - top) / (0.07 * s)) ** 2) / 2) * cv.calm, 0.0090)
    X, Y = (cv.x - gx0) / Rg, -(cv.y - gy0) / Rg
    q2 = X * X + Y * Y
    Z = np.sqrt(np.maximum(1 - q2, 0))
    tau = math.radians(58)                      # the pole leans toward the eye, so it shows under the limb
    lat = np.arcsin(np.clip(Y * math.cos(tau) + Z * math.sin(tau), -1, 1))
    lon = np.arctan2(X, -Y * math.sin(tau) + Z * math.cos(tau))
    rp = np.sqrt(q2) * Rg
    disc = np.clip(0.5 + Rg - rp - 1.0, 0, 1)
    lines = 0.0
    for angle in (lat, lon):                    # a line every ten degrees: where sin(18 angle) is zero
        h = np.sin(18 * angle)
        gy, gx = np.gradient(h)
        slope = np.sqrt(gx * gx + gy * gy)
        d = np.abs(h) / np.maximum(slope, 1e-6)
        lines = np.maximum(lines, np.clip(0.5 + cv.px(1.2) / 2 - d, 0, 1) * (1 - smoothstep(0.10, 0.28, slope / math.pi)))
    side = (1 - 0.70 * smoothstep(0.50 * s, 1.50 * s, np.abs(cv.x - gx0))) * cv.calm
    cv.over(lines * disc * side, cv.ink, cv.a(0.30))
    cv.over(np.clip(0.5 + cv.px(1.4) / 2 - np.abs(rp - Rg), 0, 1) * side, cv.ink, cv.a(0.60))
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


def _bump(p, at, wide):
    return np.exp(-((p - at) / wide) ** 2 / 2)


def d_pulse(cv):
    F, s, m = cv.F, cv.s, 0.20 * cv.s
    r = np.sqrt(gold_field(cv))
    dx, dy = cv.x - F[0], cv.y - F[1]
    side = (1 - 0.60 * smoothstep(0.60 * s, 1.60 * s, np.abs(dx))) * cv.calm
    # the chart paper: small squares, and every fifth line heavier
    band = np.exp(-(dy / (0.17 * s)) ** 2 / 2) * smoothstep(0.62 * m, 0.90 * m, r) * side
    p = max(4, int(round(10 * cv.u)))
    ox, oy = math.floor(F[0]) + 0.5, math.floor(F[1]) + 0.5
    for pitch, gain in ((p, 0.5), (5 * p, 1.0)):
        gx = np.abs(np.mod(cv.x - ox + pitch / 2, pitch) - pitch / 2)
        gy = np.abs(np.mod(cv.y - oy + pitch / 2, pitch) - pitch / 2)
        cv.over(np.clip(0.5 + cv.px(1.0) / 2 - np.minimum(gx, gy), 0, 1) * band * gain, cv.P["dot"], cv.dot_gain)
    # one lead: P, QRS and T on every beat, the mark in the rest between two beats
    ph = np.mod(dx / (0.62 * s) + 0.90, 1.0)
    beat = (0.10 * _bump(ph, 0.20, 0.030) - 0.10 * _bump(ph, 0.335, 0.010) + _bump(ph, 0.36, 0.012)
            - 0.20 * _bump(ph, 0.385, 0.012) + 0.24 * _bump(ph, 0.56, 0.045))
    left = F[0] - (RO / 100 + 0.14) * m
    right = F[0] + (RO / 100 * math.cos(THETA) + 0.14) * m
    keep = np.clip(0.5 + left - cv.x, 0, 1) + np.clip(0.5 + cv.x - right, 0, 1)
    cv.over(curve(cv, F[1] - 0.16 * s * beat, 1.8) * keep * side, cv.ink, cv.a(0.85))
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


def d_helix(cv):
    W, H, s = cv.W, cv.H, cv.s
    portrait = cv.shape == "portrait"
    C, m = (0.5 * W, (0.30 if portrait else 0.33) * H), 0.17 * s
    gold_field(cv, C)
    y0 = (0.72 if portrait else 0.70) * H
    xp = cv.x - 0.5 * W
    A, L = 0.085 * s, 0.42 * s
    k = 2 * math.pi / L
    sn, cs = np.sin(k * xp), np.cos(k * xp)
    side = (1 - 0.65 * smoothstep(0.50 * s, 1.50 * s, np.abs(xp))) * cv.calm
    pr = L / 10                                  # ten base pairs to the turn
    rung = np.clip(0.5 + cv.px(1.1) / 2 - np.abs(xp - pr * np.rint(xp / pr)), 0, 1)
    rung = rung * np.clip(0.5 + A * np.abs(sn) - 3 * cv.u - np.abs(cv.y - y0), 0, 1)
    cv.over(rung * side, cv.ink, cv.a(0.26))
    lo, hi = cv.a(0.30), cv.a(0.85)
    for sign in (1, -1):                         # the strand toward the eye is the stronger one
        depth = (1 + sign * cs) / 2
        cv.over(curve(cv, y0 + sign * A * sn, 1.8) * (lo + (hi - lo) * depth) * side, cv.ink)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


def d_series(cv):
    s, F = cv.s, cv.F
    m, q, rad, n = 0.15 * s, 0.30 * s, 0.014 * s, 8
    front = (F[0] - 0.16 * s, F[1] + 0.11 * s)
    gold_field(cv, front)
    w = cv.px(1.3)
    cov = np.zeros((cv.H, cv.W), np.float32)
    for i in range(n, -1, -1):                   # back to front: each image hides the ones behind it
        ax = np.abs(cv.x - (front[0] + i * 0.040 * s)) - (q / 2 - rad)
        ay = np.abs(cv.y - (front[1] - i * 0.028 * s)) - (q / 2 - rad)
        d = np.sqrt(np.maximum(ax, 0) ** 2 + np.maximum(ay, 0) ** 2) + np.minimum(np.maximum(ax, ay), 0) - rad
        cov *= np.clip(0.5 + d, 0, 1)
        np.maximum(cov, np.clip(0.5 + w / 2 - np.abs(d), 0, 1) * cv.a(0.75 - 0.60 * i / n), out=cov)
    cv.over(cov * cv.calm, cv.ink)
    mc, _ = mark_cov(cv, front[0], front[1], m)
    cv.solid(mc, cv.mark)


def d_carrier(cv):
    W, H, s = cv.W, cv.H, cv.s
    portrait = cv.shape == "portrait"
    C, m = (0.5 * W, (0.24 if portrait else 0.27) * H), 0.15 * s
    gold_field(cv, C)
    xp = (cv.x - 0.5 * W) / s
    A, tau = 0.045 * s, 2 * math.pi
    side = (1 - 0.65 * smoothstep(0.50, 1.50, np.abs(xp))) * cv.calm
    am = np.sin(tau * xp / 0.045) * (0.55 + 0.45 * np.sin(tau * xp / 0.60))
    fm = np.sin(tau * xp / 0.045 + 5.0 * np.sin(tau * xp / 0.60))
    for base, signal in ((0.56, am), (0.70, fm)):
        cv.over(curve(cv, base * H - A * signal, 1.4) * side, cv.ink, cv.a(0.55))
    # the third is digital: one bit every 0.09 s, a step where two neighbours differ
    bw = 0.09
    ib = np.floor(xp / bw).astype(np.int32)
    zero = np.zeros_like(ib)

    def bit(i):
        return (_hash(i, zero, 5) & np.uint32(1)).astype(np.float32) * 2 - 1

    b, w = bit(ib), cv.px(1.4)
    yb = cv.y - 0.84 * H
    cov = np.clip(0.5 + w / 2 - np.abs(yb + A * b), 0, 1)
    tall = np.clip(0.5 + A + w / 2 - np.abs(yb), 0, 1)
    for other, edge in ((bit(ib - 1), ib * bw), (bit(ib + 1), (ib + 1) * bw)):
        step = np.clip(0.5 + w / 2 - np.abs(xp - edge) * s, 0, 1) * (other != b)
        cov = np.maximum(cov, step * tall)
    cv.over(cov * side, cv.ink, cv.a(0.55))
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


def d_cells(cv):
    F, s, m = cv.F, cv.s, 0.17 * cv.s
    gold_field(cv)
    R, q3 = 0.105 * s, math.sqrt(3)
    dx, dy = cv.x - F[0], cv.y - F[1]
    xf = (2 / 3 * dx) / R + 0 * dy               # cube coordinates of the hexagon each pixel is in
    zf = (-dx / 3 + q3 / 3 * dy) / R
    yf = -xf - zf
    rx, ry, rz = np.rint(xf), np.rint(yf), np.rint(zf)
    ex, ey, ez = np.abs(rx - xf), np.abs(ry - yf), np.abs(rz - zf)
    fx = (ex > ey) & (ex > ez)
    rz = np.where(~fx & ~(ey > ez), -rx - ry, rz)
    rx = np.where(fx, -ry - rz, rx)
    ccx, ccy = 1.5 * R * rx, q3 * R * (rz + rx / 2)
    lx, ly = np.abs(dx - ccx), np.abs(dy - ccy)
    edge = q3 / 2 * R - np.maximum(ly, q3 / 2 * lx + ly / 2)
    away = np.sqrt(ccx * ccx + ccy * ccy)        # how far this cell's tower is from the mark
    fade = (1 - 0.80 * smoothstep(0.30 * s, 1.30 * s, away)) * cv.calm
    w = cv.px(1.2)
    cv.over(np.clip(0.5 + w / 2 - edge, 0, 1) * fade, cv.ink, cv.a(0.30))
    tower = np.sqrt(lx * lx + ly * ly)
    others = away > 0.5 * R                      # every cell but the mark's own
    cv.over(np.clip(0.5 + w / 2 - np.abs(tower - 0.45 * R), 0, 1) * fade * others, cv.ink, cv.a(0.14))
    cv.over(np.clip(0.5 + 2.4 * cv.u - tower, 0, 1) * fade * others, cv.ink, cv.a(0.80))
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


def d_constellation(cv):
    F, s, m = cv.F, cv.s, 0.20 * cv.s
    r = np.sqrt(gold_field(cv))
    p = 0.050 * s
    dx, dy = cv.x - F[0], cv.y - F[1]
    ix, iy = np.floor(dx / p), np.floor(dy / p)
    px_, py_ = (ix + 0.5) * p, (iy + 0.5) * p    # the ideal point of the square each pixel is in
    on = (np.abs(ix + 0.5) < 8) & (np.abs(iy + 0.5) < 8) & (np.sqrt(px_ * px_ + py_ * py_) > 0.80 * m)
    ii, jj = ix.astype(np.int32), iy.astype(np.int32)
    cov = 0.0
    for k in range(6):                           # six received symbols round each, scattered by noise
        h = _hash(ii, jj, 31 + k)
        rho = 0.012 * s * np.sqrt((h & np.uint32(0xFFFF)).astype(np.float32) / 65535.0)
        ang = (h >> np.uint32(16)).astype(np.float32) * np.float32(2 * math.pi / 65535.0)
        d = np.sqrt((dx - px_ - rho * np.cos(ang)) ** 2 + (dy - py_ - rho * np.sin(ang)) ** 2)
        cov = np.maximum(cov, np.clip(0.5 + 1.5 * cv.u - d, 0, 1))
    cv.over(cov * on * cv.calm, cv.ink, cv.a(0.75))
    axes = np.clip(0.5 + cv.px(1.1) / 2 - np.minimum(np.abs(dx) + 0 * dy, np.abs(dy) + 0 * dx), 0, 1)
    axes = axes * (np.maximum(np.abs(dx), np.abs(dy)) < 8.6 * p) * smoothstep(0.62 * m, 0.90 * m, r)
    cv.over(axes * cv.calm, cv.ink, cv.a(0.22))
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- medical ----


# Medical, the second set: 26 sonogram, 27 tomograph, 28 neuron.
# Executed inside make_wallpapers' namespace: every helper is already here.


def _seg(cv, px_, py_, qx, qy, w):
    """Coverage of the segment p-q (scalars, px) of width w px, butt ends."""
    vx, vy = qx - px_, qy - py_
    L = math.hypot(vx, vy)
    ux, uy = vx / L, vy / L
    t = (cv.x - px_) * ux + (cv.y - py_) * uy
    n = np.abs(-(cv.x - px_) * uy + (cv.y - py_) * ux)
    return np.clip(0.5 + w / 2 - n, 0, 1) * np.clip(0.5 + t, 0, 1) * np.clip(0.5 + L - t, 0, 1)


class _Sub:
    """A window onto the canvas, x0..x1 by y0..y1 in px: the same x, y, calm, px(), a() and over()
    as the canvas, so per-pixel work is done only where a figure is."""

    def __init__(self, cv, x0, y0, x1, y1):
        xa, xb = int(max(0, math.floor(x0))), int(min(cv.W, math.ceil(x1)))
        ya, yb = int(max(0, math.floor(y0))), int(min(cv.H, math.ceil(y1)))
        self.cv, self.sl = cv, (slice(ya, yb), slice(xa, xb))
        self.x, self.y, self.calm = cv.x[:, xa:xb], cv.y[ya:yb], cv.calm[ya:yb]
        self.px, self.a, self.ink, self.u, self.s = cv.px, cv.a, cv.ink, cv.u, cv.s

    def over(self, cov, colour, alpha=1.0):
        a = np.asarray(cov, np.float32) * np.float32(alpha)
        im = self.cv.img[self.sl]
        im += (lin(colour) - im) * a[..., None]

    def dist(self, cx, cy):
        return np.sqrt((self.x - cx) ** 2 + (self.y - cy) ** 2)


def _ring(cv, r, R, w):
    return np.clip(0.5 + w / 2 - np.abs(r - R), 0, 1)


# ---- 26 sonogram ------------------------------------------------------------
def d_sonogram(cv):
    s, u = cv.s, cv.u
    portrait = cv.shape == "portrait"
    m = 0.15 * s
    a = math.radians(34)                         # half the sector
    r0 = (RO / 100 + 0.16) * m                   # the probe's face: the image starts here
    R1 = (0.72 if portrait else 0.66) * s        # the deepest echo
    top = RO / 100 * m
    C = (0.5 * cv.W, (0.45 * cv.H if portrait else cv.F[1]) - (R1 - top) / 2)   # the apex is the ring centre
    gold_field(cv, (C[0], C[1] + 0.45 * R1))
    full, e = cv, 0.02 * s
    cv = _Sub(full, C[0] - R1 * math.sin(a) - e, C[1] + r0 * math.cos(a) - e, C[0] + R1 * math.sin(a) + e, C[1] + R1 + e)
    dx, dy = cv.x - C[0], cv.y - C[1]
    r = np.sqrt(dx * dx + dy * dy)
    psi = np.arctan2(dx, dy)                     # angle from straight down, + toward the right
    depth = R1 - r0
    inside = (np.clip(0.5 + r * np.sin(np.clip(a - np.abs(psi), -1.5, 1.5)), 0, 1)
              * np.clip(0.5 + r - r0, 0, 1) * np.clip(0.5 + R1 - r, 0, 1) * (dy > 0))
    w = cv.px(1.0)
    dph = 2 * a / 128                            # the angle between two of the probe's 128 beams

    # the echoes, as B-mode shows them: speckle, short streaks across the beams, thick where the
    # tissue scatters; two layers of fascia; a cyst, black inside, bright behind, shadowed at its edges
    xs, ys = dx / s, dy / s
    zr = np.clip((r - r0) / depth, 0, 1)
    f1, d1 = r0 / s + 0.10 + 0.016 * np.sin(xs / 0.13 + 0.7), 0.016 / 0.13 * np.cos(xs / 0.13 + 0.7)
    f2, d2 = r0 / s + 0.40 - 0.035 * np.cos(xs / 0.20), 0.035 / 0.20 * np.sin(xs / 0.20)
    cx_, cy_, ax_, ay_ = 0.055, r0 / s + 0.255, 0.085, 0.058
    q = np.sqrt(((xs - cx_) / ax_) ** 2 + ((ys - cy_) / ay_) ** 2)
    pc, dc = math.atan2(cx_, cy_), math.hypot(cx_, cy_)
    half = ax_ / dc
    off_ = np.abs(psi - pc)
    behind = (r / s > dc) * smoothstep(half, 0.75 * half, off_) * np.exp(-(r / s - dc) / 0.25)
    shadow = smoothstep(0.18 * half, 0.0, np.abs(off_ - half)) * (r / s > dc)
    tissue = 0.22 + 0.42 * (fbm(xs / 0.09 + 5.3, ys / 0.09 - 2.1, 3, seed=26) + 0.25)
    tissue += 0.35 * smoothstep(0.03, 0.0, np.abs(ys - f1)) + 0.25 * smoothstep(0.03, 0.0, np.abs(ys - f2))
    tissue = tissue * (1 + 1.1 * behind) * (1 - 0.85 * shadow) * (q > 1)
    chance = np.clip(1.3 * tissue * (1 - 0.45 * zr), 0, 1)   # attenuated: the near field echoes most

    bin_, cw = 0.0075 * s, 0.010 * s             # speckle cells: rows across the beams, cut along each row
    j = np.floor((r - r0) / bin_)
    rrow = r0 + (j + 0.5) * bin_
    lc = rrow * psi / cw
    i = np.floor(lc)
    ii, jj = i.astype(np.int32), j.astype(np.int32)

    def rnd(seed):
        return (_hash(ii, jj, seed) & np.uint32(0xFFFF)).astype(np.float32) / 65535.0

    rc = rrow + 0.5 * (rnd(261) - 0.5) * bin_
    hl = 0.5 * cw * (0.35 + 0.55 * rnd(262)) * (1 - 0.15 * zr)     # streaks shorten a little with depth
    t = np.abs((lc - (i + 0.5 + 0.3 * (rnd(264) - 0.5))) * cw)
    dd = np.sqrt(np.maximum(t - hl, 0) ** 2 + (r - rc) ** 2)
    speck = np.clip(0.5 + cv.px(1.3) / 2 - dd, 0, 1) * (rnd(263) < chance)
    cv.over(speck * inside * cv.calm, cv.ink, cv.a(0.24))

    # the specular reflectors: broken bright lines where the beam meets a surface square on, each
    # broken along its own length into pieces of its own
    lw2 = cv.px(1.5)
    xg = np.linspace(-0.6, 0.6, 2401)
    run1 = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xg), np.diff(0.016 * np.sin(xg / 0.13 + 0.7))))]) - 0.6
    run2 = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xg), np.diff(-0.035 * np.cos(xg / 0.20))))]) - 0.6
    refl = (_pieces(np.interp(xs, xg, run1), 265, 0.2, 1.0)
            * np.clip(0.5 + lw2 / 2 - np.abs(ys - f1) * s / np.sqrt(1 + d1 * d1), 0, 1))
    refl = np.maximum(refl, 0.7 * _pieces(np.interp(xs, xg, run2), 266, 0.2, 1.0)
                      * np.clip(0.5 + lw2 / 2 - np.abs(ys - f2) * s / np.sqrt(1 + d2 * d2), 0, 1))
    refl = refl * (q > 1.15) * (1 - 0.85 * shadow)
    cv.over(refl * inside * cv.calm, cv.ink, cv.a(0.55))
    # the cyst's wall: the anterior near whole where it faces the probe, the posterior brighter
    # still; both gone at its sides, where the beam runs along it
    ang = np.arctan2((ys - cy_) / ay_, (xs - cx_) / ax_)
    gq = np.sqrt(((xs - cx_) / ax_ ** 2) ** 2 + ((ys - cy_) / ay_ ** 2) ** 2) / np.maximum(q, 1e-6)
    wall = np.clip(0.5 + lw2 / 2 - np.abs(q - 1) / np.maximum(gq, 1e-6) * s, 0, 1)
    run = ang * 0.5 * (ax_ + ay_)                # about the length along the wall, in s
    front = _pieces(run, 267, 0.75, 1.0) * 0.70
    back = _pieces(run, 268, 0.85, 1.0)
    wall *= smoothstep(0.35, 0.75, np.abs(np.sin(ang))) * np.where(ang < 0, front, back)
    cv.over(wall * inside * cv.calm, cv.ink, cv.a(0.70))

    # depth arcs: every centimetre of sixteen, dotted on every eighth beam; every fifth drawn through
    cm = depth / 16
    zc = (r - r0) / cm
    nz = np.rint(zc)
    dot = np.sqrt((r - r0 - nz * cm) ** 2 + (r * np.abs(psi - (np.rint(psi / (8 * dph)) * 8 * dph))) ** 2)
    on = (nz >= 1) & (nz <= 15) & (q > 1.05)        # none in the cyst: nothing echoes there
    cv.over(np.clip(0.5 + 1.6 * u - dot, 0, 1) * on * inside * cv.calm, cv.ink, cv.a(0.40))
    five = (np.mod(nz, 5) == 0) & on
    cv.over(_ring(cv, r - r0, nz * cm, w) * five * inside * cv.calm, cv.ink, cv.a(0.16))

    # the sector's frame: its two edges, the deepest arc, and the probe's face
    side = np.clip(0.5 + r - r0, 0, 1) * np.clip(0.5 + R1 - r, 0, 1) * (dy > 0)
    lw = cv.px(1.3)
    frame = np.clip(0.5 + lw / 2 - r * np.abs(np.sin(np.abs(psi) - a)), 0, 1) * side
    arcs = np.clip(0.5 + r * np.sin(np.clip(a - np.abs(psi), -1.5, 1.5)) + lw / 2, 0, 1) * (dy > 0)
    frame = np.maximum(frame, _ring(cv, r, R1, lw) * arcs)
    cv.over(frame * cv.calm, cv.ink, cv.a(0.55))
    cv.over(_ring(cv, r, r0, cv.px(2.4)) * arcs * cv.calm, cv.ink, cv.a(0.80))

    # the depth scale beside the right edge: a tick every centimetre, longer every fifth;
    # the focal zone a small triangle on it at 7 cm
    ux_, uy_ = math.sin(a), math.cos(a)          # along the right edge, outward
    nx_, ny_ = math.cos(a), -math.sin(a)         # its outward normal
    off = 0.016 * s
    cv = full
    L = cv.layer()
    L.cr.set_line_width(cv.px(1.2))
    L.source(cv.ink, cv.a(0.55))
    for i in range(1, 17):
        rr = r0 + i * cm
        bx, by = C[0] + rr * ux_ + off * nx_, C[1] + rr * uy_ + off * ny_
        ln = (0.020 if i % 5 == 0 else 0.010) * s
        L.cr.move_to(bx, by)
        L.cr.line_to(bx + ln * nx_, by + ln * ny_)
    L.cr.move_to(C[0] + (r0 + cm) * ux_ + off * nx_, C[1] + (r0 + cm) * uy_ + off * ny_)
    L.cr.line_to(C[0] + R1 * ux_ + off * nx_, C[1] + R1 * uy_ + off * ny_)
    L.cr.stroke()
    rf = r0 + 7 * cm
    tq = 0.010 * s
    tx, ty = C[0] + rf * ux_ + 0.003 * s * nx_, C[1] + rf * uy_ + 0.003 * s * ny_
    L.cr.move_to(tx, ty)
    L.cr.line_to(tx + tq * nx_ + 0.55 * tq * ux_, ty + tq * ny_ + 0.55 * tq * uy_)
    L.cr.line_to(tx + tq * nx_ - 0.55 * tq * ux_, ty + tq * ny_ - 0.55 * tq * uy_)
    L.cr.close_path()
    L.source(cv.ink, cv.a(0.70))
    L.cr.fill()
    L.put(fade=cv.calm)

    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


def _pieces(t, seed, lo, hi):
    """A line broken along its length t (in s): pieces 0.006 s to 0.022 s long, each drawn over
    a share lo to hi of it from its start, at a strength of 0.6 to 1.0. Seeded, the same on every canvas."""
    rng = np.random.default_rng(seed)
    ln = rng.uniform(0.006, 0.022, 400)
    b = np.concatenate([[-1.5], -1.5 + np.cumsum(ln)])
    share, gain = rng.uniform(lo, hi, 400), rng.uniform(0.6, 1.0, 400)
    i = np.clip(np.searchsorted(b, t) - 1, 0, 399)
    return ((t - b[i]) < share[i] * ln[i]) * gain[i]


# ---- 27 tomograph -----------------------------------------------------------
def _radon_c(th, sv):
    """The parallel-beam Radon transform of the mark's ink, exactly: the length of the line at
    angle th and offset sv (in box sides, ring centre at the origin) inside the annulus between
    the bowl and the outer radius, less what of it lies in the mouth's wedge."""
    ro, ri, T = RO / 100, RI / 100, THETA
    c, sn = np.cos(th), np.sin(th)
    aO = np.sqrt(np.maximum(ro * ro - sv * sv, 0))
    aI = np.sqrt(np.maximum(ri * ri - sv * sv, 0))
    lo, hi = np.full_like(sv * c, -9.0), np.full_like(sv * c, 9.0)
    for A, B in ((sv * (c * math.sin(T) - sn * math.cos(T)), -sn * math.sin(T) - c * math.cos(T)),
                 (sv * (c * math.sin(T) + sn * math.cos(T)), -sn * math.sin(T) + c * math.cos(T))):
        Bs = np.where(np.abs(B) < 1e-9, 1e-9, B)  # the half-plane A + B t >= 0 along the line
        cut = -A / Bs
        lo = np.maximum(lo, np.where(Bs > 0, cut, -9.0))
        hi = np.minimum(hi, np.where(Bs < 0, cut, 9.0))
    lost = (np.maximum(0, np.minimum(-aI, hi) - np.maximum(-aO, lo))
            + np.maximum(0, np.minimum(aO, hi) - np.maximum(aI, lo)))
    return 2 * (aO - aI) - lost


def d_tomograph(cv):
    s, u, W, H = cv.s, cv.u, cv.W, cv.H
    portrait = cv.shape == "portrait"
    m = 0.16 * s
    Rh, Rb, Rs, D, Rf = 0.36 * s, 0.24 * s, 0.32 * s, 0.58 * s, 0.15 * s
    Ra = 0.05 * s                                 # the turning arrow's room, left of the housing
    g = 0.16 * s
    if portrait:
        G = (0.5 * W, 0.35 * H)
        Pw, Ph = 0.80 * s, 0.44 * s
        P0 = (0.5 * W - Pw / 2, G[1] + Rh + 0.15 * s)
    else:
        Pw = min(1.10 * s, max(0.40 * s, W - 0.20 * s - Ra - 2 * Rh - g))
        Ph = 0.44 * s
        x0 = 0.5 * W - (Ra + 2 * Rh + g + Pw) / 2 + Ra
        G = (x0 + Rh, cv.F[1])
        P0 = (x0 + 2 * Rh + g, G[1] - Ph / 2)
    gold_field(cv, G)
    e = Rh + 0.06 * s
    gb = _Sub(cv, G[0] - e, G[1] - e, G[0] + e, G[1] + Rh + 0.05 * s)   # the gantry's box
    r = gb.dist(*G)
    phi = np.arctan2(gb.y - G[1], gb.x - G[0])
    clear = (RO / 100 + 0.14) * m

    # the gantry: housing, bore, and the scan field dashed inside it
    gb.over(_ring(gb, r, Rh, cv.px(1.4)) * gb.calm, cv.ink, cv.a(0.50))
    gb.over(_ring(gb, r, Rb, cv.px(1.2)) * gb.calm, cv.ink, cv.a(0.34))
    dash = (np.mod(phi * Rf / (0.012 * s), 1.0) < 0.5)
    gb.over(_ring(gb, r, Rf, cv.px(1.0)) * dash * gb.calm, cv.ink, cv.a(0.22))
    # what it stands on: two legs down from the housing to a floor line; the patient table in the bore
    stand = cv.mask(lambda cr: _stand(cr, G, Rh, Rb, s, cv.px(1.2)))
    gb.over(stand[gb.sl] * gb.calm, cv.ink, cv.a(0.30))

    # the source at 195 degrees (left, a little up), its fan through the scan field onto the
    # detector arc opposite, which is centred on the source
    al = math.radians(195)
    S = (G[0] + Rs * math.cos(al), G[1] + Rs * math.sin(al))
    gam = math.asin(Rf / Rs) * 1.04
    cen = al + math.pi                            # the central ray's direction
    keep = np.clip(0.5 + r - clear, 0, 1) * gb.calm
    fade = smoothstep(0.02 * s, 0.12 * s, gb.dist(*S))   # the inner rays come in from nothing near the spot
    gb.over(cv.mask(lambda cr: _fan(cr, S, cen, gam, D, 33, cv.px(1.0), 0.02 * s, True))[gb.sl] * keep * fade,
            cv.ink, cv.a(0.16))
    gb.over(cv.mask(lambda cr: _fan(cr, S, cen, gam, D, 2, cv.px(1.2)))[gb.sl] * keep, cv.ink, cv.a(0.40))
    det = cv.mask(lambda cr: _detector(cr, S, cen, gam * 1.06, D, 0.018 * s, 48, cv.px(1.1)))
    gb.over(det[gb.sl] * gb.calm, cv.ink, cv.a(0.55))
    tube = cv.mask(lambda cr: _tube(cr, S, al, 0.056 * s, 0.026 * s, cv.px(1.3)))
    gb.over(tube[gb.sl] * gb.calm, cv.ink, cv.a(0.65))
    gb.over(np.clip(0.5 + 3.0 * u - gb.dist(*S), 0, 1) * gb.calm, cv.ink, cv.a(0.90))
    # the way it turns: an arrow outside the housing, behind the source
    arrow = cv.mask(lambda cr: _turn(cr, G, Rh + 0.035 * s, al - math.radians(28), al - math.radians(4),
                                     0.012 * s, cv.px(1.2)))
    gb.over(arrow[gb.sl] * gb.calm, cv.ink, cv.a(0.50))

    # four pins of a test phantom in the scan field
    pins = [(0.112, 40), (0.128, 150), (0.106, 245), (0.138, 305)]
    for rad, deg in pins:
        px_, py_ = G[0] + rad * s * math.cos(math.radians(deg)), G[1] + rad * s * math.sin(math.radians(deg))
        gb.over(np.clip(0.5 + 3.2 * u - gb.dist(px_, py_), 0, 1) * gb.calm, cv.ink, cv.a(0.80))

    # the sinogram: one column per view, theta 0 to 360 across, s down the side
    pb = _Sub(cv, P0[0] - 0.04 * s, P0[1] - 0.04 * s, P0[0] + Pw + 0.04 * s, P0[1] + Ph + 0.04 * s)
    X, Y = pb.x, pb.y
    th = (X - P0[0]) / Pw * 2 * math.pi
    ky = 0.92 * (Ph / 2) / Rf                    # px per unit of s
    sv = -(Y - (P0[1] + Ph / 2)) / ky            # s in px of the gantry's scale
    inpanel = (np.clip(0.5 + X - P0[0], 0, 1) * np.clip(0.5 + P0[0] + Pw - X, 0, 1)
               * np.clip(0.5 + Y - P0[1], 0, 1) * np.clip(0.5 + P0[1] + Ph - Y, 0, 1)) * pb.calm
    w = cv.px(1.2)
    # the mark's own sinogram, as a sinogram is shown: a tone, brighter as the line through the
    # mark there is longer (its square, so the tangents to the bowl stand out and the mouth shows)
    top = 2 * math.sqrt((RO / 100) ** 2 - (RI / 100) ** 2)    # the longest chord, tangent to the bowl
    pt = np.clip(_radon_c(th, sv / m) / top, 0, 1)
    pb.over(pt * pt * inpanel, cv.ink, cv.a(0.20))
    # the pins' traces: s = x cos(theta) + y sin(theta), a sinusoid each
    traces = 0.0
    for rad, deg in pins:
        yv = P0[1] + Ph / 2 - rad * s * np.cos(th - math.radians(deg)) * ky
        df = np.gradient(yv[0])[None, :]
        traces = np.maximum(traces, np.clip(0.5 + w / 2 - np.abs(Y - yv) / np.sqrt(1 + df * df), 0, 1))
    pb.over(traces * inpanel, cv.ink, cv.a(0.45))
    # the view the gantry is taking now: the column at theta = alpha + 90 degrees
    thc = math.degrees(al) + 90 - 360 * math.floor((math.degrees(al) + 90) / 360)
    xc = P0[0] + Pw * thc / 360
    frame = cv.mask(lambda cr: _panel(cr, P0, Pw, Ph, xc, 0.010 * s, 0.020 * s, cv.px(1.1)))
    pb.over(frame[pb.sl] * pb.calm, cv.ink, cv.a(0.30))
    pb.over(_seg(pb, xc, P0[1], xc, P0[1] + Ph, cv.px(1.0)) * pb.calm, cv.ink, cv.a(0.30))
    tri = cv.mask(lambda cr: (cr.move_to(xc, P0[1] - 0.004 * s), cr.line_to(xc - 0.007 * s, P0[1] - 0.016 * s),
                              cr.line_to(xc + 0.007 * s, P0[1] - 0.016 * s), cr.close_path(), cr.fill()))
    pb.over(tri[pb.sl] * pb.calm, cv.ink, cv.a(0.70))

    mc, _ = mark_cov(cv, G[0], G[1], m, "ring")
    cv.solid(mc, cv.mark)


def _fan(cr, S, cen, gam, D, n, lw, r0=0.0, inner=False):
    """n rays from the spot S over cen +- gam, to D; from r0 out (inner: the edge rays left out)."""
    cr.set_line_width(lw)
    for i in range(1 if inner else 0, n - 1 if inner else n):
        b = cen - gam + 2 * gam * i / (n - 1)
        cr.move_to(S[0] + r0 * math.cos(b), S[1] + r0 * math.sin(b))
        cr.line_to(S[0] + D * math.cos(b), S[1] + D * math.sin(b))
    cr.stroke()


def _stand(cr, G, Rh, Rb, s, lw):
    """The gantry's legs, from the housing 32 degrees either side of straight down to a floor line
    0.03 s below it; and the patient table end on, a slab 0.30 s wide and 0.014 s deep under the scan field."""
    cr.set_line_width(lw)
    fy = G[1] + Rh + 0.03 * s
    for side in (-1, 1):
        a = math.radians(90 + side * 32)
        cr.move_to(G[0] + Rh * math.cos(a), G[1] + Rh * math.sin(a))
        cr.line_to(G[0] + Rh * math.cos(a), fy)
    cr.move_to(G[0] - 0.30 * s, fy)
    cr.line_to(G[0] + 0.30 * s, fy)
    cr.rectangle(G[0] - 0.15 * s, G[1] + 0.165 * s, 0.30 * s, 0.014 * s)
    cr.stroke()


def _detector(cr, S, cen, gam, D, depth, cells, lw):
    cr.set_line_width(lw)
    for R in (D, D + depth):
        cr.new_sub_path()
        cr.arc(S[0], S[1], R, cen - gam, cen + gam)
    for i in range(cells + 1):
        b = cen - gam + 2 * gam * i / cells
        cr.move_to(S[0] + D * math.cos(b), S[1] + D * math.sin(b))
        cr.line_to(S[0] + (D + depth) * math.cos(b), S[1] + (D + depth) * math.sin(b))
    cr.stroke()


def _tube(cr, S, al, L, T, lw):
    """The X-ray tube: a housing along the gantry's tangent, its window toward the centre."""
    cr.save()
    cr.translate(*S)
    cr.rotate(al + math.pi / 2)
    cr.set_line_width(lw)
    cr.rectangle(-L / 2, -0.85 * T, L, T)       # mostly outward of the focal spot
    cr.stroke()
    cr.restore()


def _turn(cr, G, R, a0, a1, head, lw):
    cr.set_line_width(lw)
    cr.arc(G[0], G[1], R, a0, a1)
    cr.stroke()
    tx, ty = G[0] + R * math.cos(a1), G[1] + R * math.sin(a1)
    dx, dy = -math.sin(a1), math.cos(a1)        # the direction of travel
    nx, ny = math.cos(a1), math.sin(a1)
    cr.move_to(tx + head * dx * 0.2, ty + head * dy * 0.2)
    cr.line_to(tx - head * dx + 0.5 * head * nx, ty - head * dy + 0.5 * head * ny)
    cr.line_to(tx - head * dx - 0.5 * head * nx, ty - head * dy - 0.5 * head * ny)
    cr.close_path()
    cr.fill()


def _panel(cr, P0, Pw, Ph, xc, short, long_, lw):
    cr.set_line_width(lw)
    cr.rectangle(P0[0], P0[1], Pw, Ph)
    for k in range(13):                          # theta: a tick every 30 degrees, longer every 90
        x = P0[0] + Pw * k / 12
        cr.move_to(x, P0[1] + Ph)
        cr.line_to(x, P0[1] + Ph + (long_ if k % 3 == 0 else short))
    for k in range(9):                           # s: a tick every quarter of the scan field's radius
        y = P0[1] + Ph / 2 + (k - 4) / 4 * 0.92 * Ph / 2
        cr.move_to(P0[0], y)
        cr.line_to(P0[0] - (long_ if k % 4 == 0 else short), y)
    cr.stroke()


# ---- 28 neuron --------------------------------------------------------------
_TREE = {}


def _dendrites(seed=28):
    """A multipolar neuron's dendritic tree, in units of s about the soma's centre (y down):
    a list of (order, [(x, y), ...]) polylines, each first point the fork it leaves from.
    Grown breadth first, so the orders share the room; a step that would cross another branch,
    or come within 0.012 s of one, is tried again at a wider turn, and after five tries the
    branch ends there. Seeded, so every canvas grows the same tree."""
    if seed in _TREE:
        return _TREE[seed]
    rng = np.random.default_rng(seed)
    R0 = 0.55 * 0.17 + 0.004                     # roots just outside the clear space round the mark
    sep = 0.012
    S = np.zeros((4096, 4))                      # the segments so far, and whose they are
    own = np.zeros(4096, np.int64)
    n = 0
    out = []

    def clear(x, y, nx, ny, b, par, sib, i):
        if n == 0:
            return True
        P, O = S[:n], own[:n]
        skip = (O == b) | (O == par) | ((O == sib) & (i == 0))
        ax, ay, bx, by = P[:, 0], P[:, 1], P[:, 2], P[:, 3]
        ex, ey = bx - ax, by - ay
        t = np.clip(((nx - ax) * ex + (ny - ay) * ey) / np.maximum(ex * ex + ey * ey, 1e-12), 0, 1)
        near = np.hypot(ax + t * ex - nx, ay + t * ey - ny) < sep
        near &= O != sib                         # siblings part slowly from their fork: crossing only

        def cr(ox, oy, px_, py_, qx, qy):
            return (px_ - ox) * (qy - oy) - (py_ - oy) * (qx - ox)
        d1, d2 = cr(ax, ay, bx, by, x, y), cr(ax, ay, bx, by, nx, ny)
        d3, d4 = cr(x, y, nx, ny, ax, ay), cr(x, y, nx, ny, bx, by)
        hit = (d1 * d2 < 0) & (d3 * d4 < 0)
        return not np.any((near | hit) & ~skip)

    queue, nid = [], 0
    for deg in (68, 112, 150, 186, 222, 258, 296):
        a = math.radians(deg + rng.uniform(-7, 7))
        queue.append((R0 * math.cos(a), R0 * math.sin(a), a, 0, rng.uniform(0.070, 0.088), nid, -1, -1))
        nid += 1
    while queue:
        x, y, ang, order, length, b, par, sib = queue.pop(0)
        pts, whole = [(x, y)], True
        for i in range(6):                       # wander a little, but always away from the soma
            out_ang = math.atan2(y, x)
            pull = 0.10 * math.atan2(math.sin(out_ang - ang), math.cos(out_ang - ang))
            for tryk in range(5):
                na = ang + rng.normal(0, 0.10 if tryk == 0 else 0.30) + pull
                nx, ny = x + length / 6 * math.cos(na), y + length / 6 * math.sin(na)
                if clear(x, y, nx, ny, b, par, sib, i):
                    break
            else:
                whole = False
                break
            S[n], own[n] = (x, y, nx, ny), b
            n += 1
            ang, x, y = na, nx, ny
            pts.append((x, y))
        if len(pts) > 1:
            out.append((order, pts))
        if not whole or order >= 4 or (order >= 2 and rng.random() < 0.18):
            continue
        spread = rng.uniform(0.40, 0.62)
        tilt = rng.normal(0, 0.10)
        for side in (-1, 1):
            queue.append((x, y, ang + tilt + side * spread * rng.uniform(0.7, 1.0), order + 1,
                          length * rng.uniform(0.80, 0.92), nid + (side > 0), b, nid + (side < 0)))
        nid += 2
    _TREE[seed] = out
    return out


def _bezier(p0, p1, p2, p3, n=400):
    t = np.linspace(0, 1, n)[:, None]
    P = [np.array(p, float) for p in (p0, p1, p2, p3)]
    return ((1 - t) ** 3 * P[0] + 3 * (1 - t) ** 2 * t * P[1] + 3 * (1 - t) * t * t * P[2] + t ** 3 * P[3])


def _poly_medical(cr, pts):
    cr.move_to(*pts[0])
    for q in pts[1:]:
        cr.line_to(*q)


def _terminal(E, base, s):
    """The axon's end: five branches, each forking outward, each tip a bouton (seed 282)."""
    tr = np.random.default_rng(282)
    twigs, ends = [], []
    for deg in (-60, -30, 0, 30, 60):
        ang = base + math.radians(deg + tr.uniform(-6, 6))
        ln = tr.uniform(0.100, 0.130) * s
        mid = (E[0] + ln * math.cos(ang), E[1] + ln * math.sin(ang))
        bend = (E[0] + 0.5 * ln * math.cos(ang - 0.15), E[1] + 0.5 * ln * math.sin(ang - 0.15))
        twigs.append([tuple(E), bend, mid])
        for side in ((-1, 1) if deg == 0 else (-1 if deg < 0 else 1,)):
            b = ang + side * math.radians(tr.uniform(16, 24))
            l2 = tr.uniform(0.050, 0.080) * s
            tip = (mid[0] + l2 * math.cos(b), mid[1] + l2 * math.sin(b))
            twigs.append([mid, tip])
            ends.append((tip, b))
    return twigs, ends


def d_neuron(cv):
    s, u, W, H = cv.s, cv.u, cv.W, cv.H
    portrait = cv.shape == "portrait"
    m = 0.17 * s
    tree = _dendrites()
    R0 = 0.55 * 0.17 + 0.004
    P = np.vstack([pts for _, pts in tree])
    left, up, down = -P[:, 0].min(), -P[:, 1].min(), P[:, 1].max()   # the tree's reach, in s
    if portrait:
        Cy = 0.33 * H
        k = min(1.0, (0.5 * W - 0.07 * s - R0 * s) / ((left - R0) * s), (Cy - 0.13 * H - R0 * s) / ((up - R0) * s))
        C = (0.5 * W, Cy)
        a0 = (C[0] + 0.32 * m, C[1])
        T = (0.62 * W, 0.80 * H)
        k1 = (C[0] + 0.36 * s, C[1] + 0.55 * s)
        axon = np.vstack([_bezier(a0, (C[0] + 0.30 * s, C[1]), (C[0] + 0.36 * s, C[1] + 0.22 * s), k1),
                          _bezier(k1, (k1[0], k1[1] + 0.14 * s), (T[0], T[1] - 0.14 * s), T)[1:]])
    else:
        L = min(1.15 * s, W - 0.85 * s)
        k = min(1.0, (cv.F[1] - 0.13 * H - R0 * s) / ((up - R0) * s), (H - cv.F[1] - 0.07 * s - R0 * s) / ((down - R0) * s))
        reach = 0.21 * s                         # the terminal's, past the axon's end
        C = (0.5 * W - (L + reach - (R0 + k * (left - R0)) * s) / 2, cv.F[1])
        a0 = (C[0] + 0.32 * m, C[1])
        axon = _bezier(a0, (C[0] + 0.36 * L, C[1] - 0.10 * s), (C[0] + 0.64 * L, C[1] + 0.10 * s),
                       (C[0] + L, C[1] + 0.02 * s))
    gold_field(cv, C)
    calm = cv.calm
    Ly = cv.layer()                              # all the line work but the myelin, in one layer

    def ink(draw, alpha):                        # drawn whole, then laid on: overlaps don't double
        Ly.cr.push_group()
        Ly.source(cv.ink, 1.0)
        draw(Ly.cr)
        Ly.cr.pop_group_to_source()
        Ly.cr.paint_with_alpha(cv.a(alpha))

    def place(pts):                              # a tree point on the canvas: scaled by k about its root's radius
        p = np.array(pts)
        r = np.hypot(p[:, 0], p[:, 1])[:, None]
        rad = p / np.maximum(r, 1e-9)
        q = rad * R0 + k * (p - rad * R0) if k < 1 else p
        return q * s + np.array(C)

    # the dendrites, thinning and fading with each branching; each trunk tapers off the soma
    widths = (2.0, 2.0, 1.6, 1.3, 1.1)
    alphas = (0.70, 0.60, 0.50, 0.42, 0.36)
    placed = [(o, place(pts)) for o, pts in tree]
    for kk in range(5):
        lines = [pts for o, pts in placed if o == kk]

        def draw(cr, lines=lines, kk=kk):
            cr.set_line_width(cv.px(widths[kk]))
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            for pts in lines:
                _poly_medical(cr, pts)
            cr.stroke()
            if kk == 0:                          # 3.2 u at the root to 2.0 u over the first step
                for pts in lines:
                    (x0, y0), (x1, y1) = pts[0], pts[1]
                    d = math.hypot(x1 - x0, y1 - y0)
                    nx, ny = -(y1 - y0) / d, (x1 - x0) / d
                    h0, h1 = cv.px(3.2) / 2, cv.px(2.0) / 2
                    cr.move_to(x0 + h0 * nx, y0 + h0 * ny)
                    cr.line_to(x1 + h1 * nx, y1 + h1 * ny)
                    cr.line_to(x1 - h1 * nx, y1 - h1 * ny)
                    cr.line_to(x0 - h0 * nx, y0 - h0 * ny)
                    cr.close_path()
                    cr.fill()
                    cr.arc(x0, y0, h0, 0, 2 * math.pi)
                    cr.fill()
        ink(draw, alphas[kk])
    # spines on the two outermost orders: short stubs, a place in three, at a slant; none where too small to see
    if 5.5 * u >= 4.0:
        rng = np.random.default_rng(281)

        def spines(cr):
            cr.set_line_width(cv.px(1.0))
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            for o, Pp in placed:
                if o < 3:
                    continue
                for j in range(len(Pp) - 1):
                    d = Pp[j + 1] - Pp[j]
                    ln = math.hypot(*d)
                    tx, ty = d / ln
                    for f in (0.3, 0.8):
                        if rng.random() < 0.825:
                            continue
                        side = 1 if rng.random() < 0.5 else -1
                        tw = math.radians(rng.uniform(-35, 35))
                        nx, ny = side * -ty, side * tx
                        sx, sy = nx * math.cos(tw) - ny * math.sin(tw), nx * math.sin(tw) + ny * math.cos(tw)
                        x, y = Pp[j] + f * d
                        ls = rng.uniform(3.0, 6.0) * u
                        cr.move_to(x + sx * cv.px(1.2), y + sy * cv.px(1.2))
                        cr.line_to(x + sx * ls, y + sy * ls)
            cr.stroke()
        ink(spines, 0.30)

    # the axon, from the soma's mouth; myelin in sheaths with bare nodes between them
    seglen = np.hypot(*np.diff(axon, axis=0).T)
    arc = np.concatenate([[0], np.cumsum(seglen)])
    total = arc[-1]

    def axline(cr):
        cr.set_line_width(cv.px(1.6))
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        _poly_medical(cr, axon)
        cr.stroke()
    ink(axline, 0.62)
    internode, node, sheath = 0.068 * s, 0.016 * s, 0.024 * s
    lw = cv.px(1.2)
    cap = (sheath + lw) / 2                      # the round end's reach past the piece's end
    pieces, a = [], 0.075 * s
    while a + internode < total - 0.06 * s:
        sel = (arc >= a + cap) & (arc <= a + internode - cap)
        pieces.append(axon[sel])
        a += internode + node

    def sheaths(width):
        def draw(cr):
            cr.set_line_width(width)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            for pc in pieces:
                _poly_medical(cr, pc)
            cr.stroke()
        return cv.mask(draw)
    outline = np.clip(sheaths(sheath + lw) - sheaths(sheath - lw), 0, 1)

    # the terminal: the axon divides, and each branch ends in a bouton on a postsynaptic membrane
    E = axon[-1]
    dv = axon[-1] - axon[-12]
    twigs, ends = _terminal(E, math.atan2(dv[1], dv[0]), s)

    def tdraw(cr):
        cr.set_line_width(cv.px(1.3))
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        for tw in twigs:
            _poly_medical(cr, tw)
        cr.stroke()
    ink(tdraw, 0.50)
    rb = 9.5 * u

    def knobs(cr):
        for (x, y), b in ends:
            cr.new_sub_path()
            cr.arc(x + rb * math.cos(b), y + rb * math.sin(b), rb, 0, 2 * math.pi)
        cr.fill()

    def clefts(cr):
        cr.set_line_width(cv.px(1.8))
        for (x, y), b in ends:
            cx_, cy_ = x + rb * math.cos(b), y + rb * math.sin(b)
            cr.new_sub_path()
            cr.arc(cx_, cy_, rb + 7.0 * u, b - 1.0, b + 1.0)
        cr.stroke()
    ink(knobs, 0.70)
    ink(clefts, 0.45)

    Ly.put(fade=calm)
    cv.over(outline * calm, cv.ink, cv.a(0.50))
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- security ----


# Cybersecurity: 29-cipher, 30-avalanche, 31-perimeter.
# Executed inside make_wallpapers' namespace (numpy as np, math, cairo, hashlib and every helper).


# ---- AES-128, as FIPS-197 states it: enough for one round of Appendix B ------
def _xtime(b):
    b <<= 1
    return (b ^ 0x11B) if b & 0x100 else b


def _gmul(a, b):
    p = 0
    while b:
        if b & 1:
            p ^= a
        a, b = _xtime(a), b >> 1
    return p


def _sbox():
    inv = [0] * 256
    for x in range(1, 256):
        inv[x] = next(y for y in range(1, 256) if _gmul(x, y) == 1)
    out = []
    for x in range(256):
        b, s = inv[x], inv[x]
        for _ in range(4):
            b = ((b << 1) | (b >> 7)) & 0xFF
            s ^= b
        out.append(s ^ 0x63)
    return out


def _aes_round1():
    """FIPS-197 Appendix B, round 1: the states at its start, after SubBytes,
    ShiftRows and MixColumns, the round key, and the round's output. Each is
    16 bytes in the standard's order (column by column)."""
    sb = _sbox()
    pt = bytes.fromhex("3243f6a8885a308d313198a2e0370734")
    key = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
    w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    t = [sb[b] for b in w[3][1:] + w[3][:1]]
    t[0] ^= 0x01                                  # Rcon[1]
    k1 = []
    for i in range(4):
        prev = t if i == 0 else k1[-1]
        k1.append([w[i][j] ^ prev[j] for j in range(4)])
    k1 = [b for word in k1 for b in word]
    s0 = [a ^ b for a, b in zip(pt, key)]
    s1 = [sb[b] for b in s0]
    s2 = [s1[4 * ((c + r) % 4) + r] for c in range(4) for r in range(4)]
    s3 = []
    for c in range(4):
        a = s2[4 * c:4 * c + 4]
        for r in range(4):
            s3.append(_gmul(2, a[r]) ^ _gmul(3, a[(r + 1) % 4]) ^ a[(r + 2) % 4] ^ a[(r + 3) % 4])
    s4 = [a ^ b for a, b in zip(s3, k1)]
    assert bytes(s0).hex() == "193de3bea0f4e22b9ac68d2ae9f84808"
    assert bytes(s4).hex() == "a49c7ff2689f352b6b5bea43026a5049"
    return s0, s1, s2, s3, k1, s4


def d_cipher(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    s0, s1, s2, s3, k1, s4 = _aes_round1()
    c = min(0.030 * s, (W - 0.16 * s) / 36.6)         # the side of one byte's cell
    g = 3.4 * c                                       # the gap between two states
    y0 = (0.56 if portrait else 0.67) * H             # the state's centre line
    x0 = 0.5 * W - 36.6 * c / 2
    xs = [x0]
    for extra in (0, 3 * c, 0, 0):                    # room for the shifted rows before the third
        xs.append(xs[-1] + 4 * c + g + extra)
    xk = xs[3] + 4 * c + g / 2                        # the round key's column
    # the mark half way from the centre to the key's column, so the two share a band
    # (centred in portrait, where the canvas is too narrow for it to read as meant)
    C, m = (0.5 * W + (0 if portrait else 0.5 * (xk - 0.5 * W)), (0.34 if portrait else 0.29) * H), 0.15 * s
    gold_field(cv, C)
    top = y0 - 2 * c
    lane = [top + (r + 0.5) * c for r in range(4)]

    L = cv.layer()
    cr = L.cr
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    lw = cv.px(1.1)

    def seg(p, q, alpha, width=lw, dash=None):
        cr.set_line_width(width)
        cr.set_dash(dash or [])
        L.source(cv.ink, cv.a(alpha))
        cr.move_to(*p)
        cr.line_to(*q)
        cr.stroke()

    zero = 0.18 if c < 30 else 0.13                   # a 0 bit, stronger where the cells are small

    def cell(x, y, byte, frame, ghost=False):
        """One byte: its square, and its eight bits as dots, most significant first."""
        cr.set_line_width(lw)
        cr.set_dash([3 * u, 3 * u] if ghost else [])
        L.source(cv.ink, cv.a(frame))
        cr.rectangle(x, y, c, c)
        cr.stroke()
        q, rd = 0.19 * c, max(0.75, 0.072 * c)
        for i in range(8):
            on = (byte >> (7 - i)) & 1
            cx, cy = x + c / 2 + (i % 4 - 1.5) * q, y + c / 2 + (i // 4 - 0.5) * 0.25 * c
            L.source(cv.ink, cv.a((0.80 if on else zero) * (0.45 if ghost else 1.0)))
            cr.arc(cx, cy, rd if on else 0.6 * rd, 0, 2 * math.pi)
            cr.fill()

    def state(x, y, data):
        for col in range(4):
            for r in range(4):
                cell(x + col * c, y + r * c, data[4 * col + r], 0.42)

    # the lanes: the four rows coming in from the round before and going on to the next
    for r in range(4):
        seg((-10, lane[r]), (xs[0], lane[r]), 0.24)
        seg((xs[4] + 4 * c, lane[r]), (W + 10, lane[r]), 0.24)
    # SubBytes: every byte through the S-box
    bx = xs[0] + 4 * c + g / 2
    for r in range(4):
        h = 0.32 * c
        seg((xs[0] + 4 * c, lane[r]), (bx - h, lane[r]), 0.30)
        seg((bx + h, lane[r]), (xs[1], lane[r]), 0.30)
        cr.set_line_width(lw)
        cr.set_dash([])
        L.source(cv.ink, cv.a(0.55))
        cr.rectangle(bx - h, lane[r] - h, 2 * h, 2 * h)
        cr.stroke()
        cr.set_line_width(cv.px(1.0))                 # a lookup table: a 4 x 4 lattice inside
        L.source(cv.ink, cv.a(0.30))
        for i in (1, 2, 3):
            v = -h + i * h / 2
            cr.move_to(bx + v, lane[r] - h)
            cr.line_to(bx + v, lane[r] + h)
            cr.move_to(bx - h, lane[r] + v)
            cr.line_to(bx + h, lane[r] + v)
        cr.stroke()
    # ShiftRows: row r moves r places to the left; the bytes that leave the front are
    # drawn dashed where they would be, and are the ones at the end of the row
    for r in range(4):
        seg((xs[1] + 4 * c, lane[r]), (xs[2] - r * c, lane[r]), 0.30)
        for j in range(r):
            cell(xs[2] - (r - j) * c, top + r * c, s1[4 * j + r], 0.30, ghost=True)
    # MixColumns: every row of a column feeds every row of it
    for r in range(4):
        for q in range(4):
            seg((xs[2] + 4 * c, lane[r]), (xs[3], lane[q]), 0.22 if r != q else 0.30)
    # AddRoundKey: the round key comes down into one XOR per row
    kt = top - (5.6 if portrait else 6.2) * c
    state(xk - 2 * c, kt, k1)
    ro = 0.26 * c
    seg((xk, kt + 4 * c), (xk, lane[3] + ro), 0.40)
    for r in range(4):
        seg((xs[3] + 4 * c, lane[r]), (xs[4], lane[r]), 0.30)
        cr.set_line_width(lw)
        cr.set_dash([])
        L.source(cv.ink, cv.a(0.60))
        cr.new_sub_path()
        cr.arc(xk, lane[r], ro, 0, 2 * math.pi)
        cr.stroke()
    for x, data in zip(xs, (s0, s1, s2, s3, s4)):
        state(x, top, data)
    side = (1 - 0.70 * smoothstep(0.50 * s, 1.50 * s, np.abs(cv.x - 0.5 * W))) * cv.calm
    L.put(fade=side)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 30: one bit in, half the bits out --------------------------------------
AVALANCHE_IN = b"carino.systems"


def _avalanche():
    """The domain name and the same with its last bit flipped ('s' to 'r'), and
    the SHA-256 digest of each: four lists of bits, most significant first."""
    flipped = AVALANCHE_IN[:-1] + bytes([AVALANCHE_IN[-1] ^ 1])

    def bits(bs):
        return [(x >> (7 - i)) & 1 for x in bs for i in range(8)]
    return (bits(AVALANCHE_IN), bits(flipped),
            bits(hashlib.sha256(AVALANCHE_IN).digest()), bits(hashlib.sha256(flipped).digest()))


def d_avalanche(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    C, m = (0.5 * W, (0.30 if portrait else 0.29) * H), 0.15 * s
    gold_field(cv, C)
    ia, ib, da, db = _avalanche()
    word, wgap = 34.4, 3.0                            # a word of 32 bits (0.8 between bytes), in pitches

    ncol = 2 if portrait else 4                       # words to a line
    p = min(0.010 * s, 0.84 * W / (ncol * word + (ncol - 1) * wgap))   # the bit pitch
    pair, lp, gap = 3.0 * p, 6.5 * p, 10.0 * p        # a pair's rows apart, line to line, input to digest

    def place(nbits, y0):
        """Each bit's x and its line's top row, ncol words to a line, every line centred."""
        out = []
        for j in range(nbits):
            w, k = divmod(j, 32)
            line, wl = divmod(w, ncol)
            out.append([(wl * (word + wgap) + k + 0.8 * (k // 8) + 0.5) * p, y0 + line * lp, line])
        for line in set(o[2] for o in out):
            row = [o for o in out if o[2] == line]
            off = 0.5 * W - 0.5 * (row[0][0] + row[-1][0])
            for o in row:
                o[0] += off
        return out
    ni, nd = -(-4 // ncol), 8 // ncol                 # lines of input (3.5 words) and of digest
    height = (ni - 1) * lp + pair + gap + (nd - 1) * lp + pair
    ytop = (0.62 if portrait else 0.66) * H - height / 2
    pin = place(len(ia), ytop)
    yd = ytop + (ni - 1) * lp + pair + gap
    pdg = place(len(da), yd)

    L = cv.layer()
    cr = L.cr
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    lw = cv.px(1.0)
    rd = max(0.75, 0.26 * p)

    def seg(p0, p1, alpha):
        cr.set_line_width(lw)
        L.source(cv.ink, cv.a(alpha))
        cr.move_to(*p0)
        cr.line_to(*p1)
        cr.stroke()

    def pairs(pts, A, B):
        for (x, y, _), a, b in zip(pts, A, B):
            if a != b:                                # the two differ here: join them
                seg((x, y + 0.45 * p), (x, y + pair - 0.45 * p), 0.60)
            for yy, bit in ((y, a), (y + pair, b)):
                L.source(cv.ink, cv.a(0.75 if bit else 0.20))
                cr.arc(x, yy, rd if bit else 0.6 * rd, 0, 2 * math.pi)
                cr.fill()
    # the flipped bit feeds the whole digest: a stem from it down to a bracket over the digest
    fx, fy = pin[-1][0], pin[-1][1] + pair
    ybus = yd - 0.5 * gap
    x0, x1 = min(o[0] for o in pdg), max(o[0] for o in pdg)
    seg((fx, fy + 0.95 * p), (fx, ybus), 0.30)
    cr.set_line_width(lw)                             # and a capsule round the flipped pair
    L.source(cv.ink, cv.a(0.45))
    rc = 0.95 * p
    cr.new_sub_path()
    cr.arc(fx, fy - pair, rc, math.pi, 2 * math.pi)
    cr.arc(fx, fy, rc, 0, math.pi)
    cr.close_path()
    cr.stroke()
    seg((x0, ybus), (x1, ybus), 0.22)
    for x in (x0, x1):
        seg((x, ybus), (x, yd - 0.9 * p), 0.22)
    pairs(pin, ia, ib)
    pairs(pdg, da, db)
    L.put(fade=cv.calm)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)
    cv.meta["changed"] = int(sum(a != b for a, b in zip(da, db)))


# ---- 31: defence in depth ---------------------------------------------------
def _rrect_sdf(px, py, bx, by, rad):
    qx, qy = np.abs(px) - (bx - rad), np.abs(py) - (by - rad)
    return np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - rad


def d_perimeter(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    F, m = cv.F, 0.15 * s
    gold_field(cv)
    portrait = cv.shape == "portrait"
    bx = 0.12 * s + (0 if portrait else 0.07 * (W - H))
    by = 0.11 * s + (0.07 * (H - W) if portrait else 0)
    rad, D = 0.030 * s, 0.065 * s
    walls = [0, D, 2 * D, 3 * D]                      # host, segment, internal, perimeter

    def sdf(x, y):
        return float(_rrect_sdf(np.float32(x - F[0]), np.float32(y - F[1]), bx, by, rad))

    def wall_point(level, ang):
        """Where the ray from F at angle ang meets the wall at level (bisection)."""
        lo, hi = 0.0, 3.0 * s
        for _ in range(40):
            mid = (lo + hi) / 2
            if sdf(F[0] + mid * math.cos(ang), F[1] + mid * math.sin(ang)) < level:
                lo = mid
            else:
                hi = mid
        return lo

    # gates: openings in each wall, fewer and narrower going in, never in line, none in the host's
    gates = {3: [(-150, 0.024), (-35, 0.024), (35, 0.024), (150, 0.024)],
             2: [(-105, 0.019), (95, 0.019)],
             1: [(-165, 0.014)]}
    gate_xy = {}
    for k, v in gates.items():
        gate_xy[k] = []
        for a, hw in v:
            a = math.radians(a)
            r_ = wall_point(walls[k], a)
            gx, gy = F[0] + r_ * math.cos(a), F[1] + r_ * math.sin(a)
            e = 1e-3 * s                              # the wall's normal there, from the field
            nx = sdf(gx + e, gy) - sdf(gx - e, gy)
            ny = sdf(gx, gy + e) - sdf(gx, gy - e)
            nn = math.hypot(nx, ny)
            gate_xy[k].append((gx, gy, hw * s, nx / nn, ny / nn))

    dx, dy = cv.x - F[0], cv.y - F[1]
    f = _rrect_sdf(dx, dy, bx, by, rad)
    w = cv.px(1.2)
    strength = [0.55, 0.44, 0.36, 0.30]
    for k, lev in enumerate(walls):
        cov = np.clip(0.5 + w / 2 - np.abs(f - lev), 0, 1)
        for gx, gy, hw, _, _ in gate_xy.get(k, []):
            cov = cov * np.clip(0.5 + np.sqrt((cv.x - gx) ** 2 + (cv.y - gy) ** 2) - hw, 0, 1)
        cv.over(cov * cv.calm, cv.ink, cv.a(strength[k]))

    def blocked(level_k, x, y):
        for gx, gy, hw, _, _ in gate_xy.get(level_k, []):
            if math.hypot(x - gx, y - gy) < hw - 3 * u:
                return False
        return True

    def fly(sx, sy, ang):
        """From (sx, sy) along ang: the point where the first closed wall stops it."""
        step = 2 * u
        x, y = sx, sy
        prev = sdf(x, y)
        for _ in range(int(3 * s / step)):
            x, y = x + step * math.cos(ang), y + step * math.sin(ang)
            cur = sdf(x, y)
            for k, lev in enumerate(walls):
                if prev > lev >= cur and blocked(k, x, y):
                    t = (prev - lev) / max(prev - cur, 1e-6)
                    return x - step * (1 - t) * math.cos(ang), y - step * (1 - t) * math.sin(ang), k
            prev = cur
        return None

    def rnd(i, seed, n):
        return [int(_hash(np.array([i], np.int32), np.zeros(1, np.int32), seed + j)[0]) / 4294967296.0 for j in range(n)]

    # packets: each heads for the centre, the last stretch of its path drawn, until a wall stops it
    packets = []
    face = F[0] - (bx + 3 * D)                        # the outer wall's left face
    for i in range(18):                               # an attack front, from the untrusted side, the left
        h = rnd(i, 71, 3)
        sx = 0.06 * s + (face - 0.10 * s) * h[0]
        sy = F[1] + (2 * h[1] - 1) * 0.85 * (by + 3 * D)
        packets.append((sx, sy, math.radians(20 * h[2] - 10), 4.5 * 11 * u))
    for k in (3, 2, 1):                               # and through each gate, from the zone outside it
        for n, (gx, gy, hw, nx, ny) in enumerate(gate_xy[k]):
            for j in range(3 if k == 3 else 2):
                h = rnd(100 * k + 10 * n + j, 91, 3)
                off = (h[0] - 0.5) * 1.3 * (hw - 3 * u)
                ox, oy = gx - ny * off, gy + nx * off  # across the opening
                aim = math.atan2(-ny, -nx) + math.radians(14) * (h[1] - 0.5)
                back = (0.09 + 0.04 * h[2]) * s if k == 3 else (0.55 + 0.25 * h[2]) * D
                packets.append((ox - back * math.cos(aim), oy - back * math.sin(aim), aim, back + 0.5 * D))

    L = cv.layer()
    cr = L.cr
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    # the jambs of every gate: a short post across the wall at each side of the opening
    for k, gl in gate_xy.items():
        for gx, gy, hw, nx, ny in gl:
            for sg in (-1, 1):
                px_, py_ = gx - ny * hw * sg, gy + nx * hw * sg
                cr.set_line_width(cv.px(1.6))
                L.source(cv.ink, cv.a(strength[k] + 0.20))
                cr.move_to(px_ - nx * 9 * u, py_ - ny * 9 * u)
                cr.line_to(px_ + nx * 9 * u, py_ + ny * 9 * u)
                cr.stroke()
    pitch, hs = 11 * u, max(2.6 * u, 1.6)             # never under 1.6 px across half
    head = 0.95 if cv.light else 0.85
    for sx, sy, aim, most in packets:
        hit = fly(sx, sy, aim)
        if hit is None:
            continue
        ex, ey, k = hit
        gap = 6 * u
        hx, hy = ex - gap * math.cos(aim), ey - gap * math.sin(aim)
        length = min(math.hypot(hx - sx, hy - sy), most)
        n = int(length / pitch)
        cr.save()
        cr.translate(hx, hy)
        cr.rotate(aim)
        for i in range(n + 1):                        # the packet, and the ones before it fading behind
            a = cv.a(head) if i == 0 else cv.a(0.40 * (1 - i / (n + 1)))
            size = hs if i == 0 else 0.55 * hs
            L.source(cv.ink, a)
            cr.rectangle(-i * pitch - size, -size, 2 * size, 2 * size)
            cr.fill()
        cr.restore()
    L.put(fade=cv.calm)
    mc, _ = mark_cov(cv, F[0], F[1], m)
    cv.solid(mc, cv.mark)


# ---- geography ----


# Geography: three maps, drawn in the collection's ink round the one solid mark.
# Executed inside make_wallpapers' namespace (np, math, cairo, every helper).

SQ2 = math.sqrt(2.0)


def _coarse(cv, fn, step=4):
    """fn(x, y) of pixel coordinates, evaluated every step px and bilinearly
    filled in: for smooth fields whose noise is too slow to evaluate per pixel."""
    xs = np.arange(-step, cv.W + 2 * step, step, dtype=np.float32) + 0.5
    ys = np.arange(-step, cv.H + 2 * step, step, dtype=np.float32) + 0.5
    g = fn(xs[None, :], ys[:, None]).astype(np.float32)
    fx = (cv.x[0] - xs[0]) / step
    fy = (cv.y[:, 0] - ys[0]) / step
    ix, iy = np.floor(fx).astype(np.int32), np.floor(fy).astype(np.int32)
    tx, ty = (fx - ix)[None, :], (fy - iy)[:, None]
    a = g[iy][:, ix]
    b = g[iy][:, ix + 1]
    c = g[iy + 1][:, ix]
    d = g[iy + 1][:, ix + 1]
    return (a + (b - a) * tx) + ((c + (d - c) * tx) - (a + (b - a) * tx)) * ty


def _iso(cv, g, level, width, gy=None, gx=None):
    """Coverage of the line g = level, its distance in px from the slope of g."""
    if gy is None:
        gy, gx = np.gradient(g)
    slope = np.sqrt(gx * gx + gy * gy)
    return np.clip(0.5 + cv.px(width) / 2 - np.abs(g - level) / np.maximum(slope, 1e-6), 0, 1)


# ---- 7.32 graticule: the Mollweide projection ------------------------------
TISSOT_RHO = 4.5           # the indicatrices' angular radius on the sphere, degrees


def _moll(phi, lam):
    """Mollweide forward, in R: theta from 2 theta + sin 2 theta = pi sin phi (Newton)."""
    phi, lam = np.asarray(phi, np.float64), np.asarray(lam, np.float64)
    th = phi.copy()
    for _ in range(30):
        f = 2 * th + np.sin(2 * th) - math.pi * np.sin(phi)
        th = th - f / np.maximum(2 + 2 * np.cos(2 * th), 1e-9)
    return 2 * SQ2 / math.pi * lam * np.cos(th), SQ2 * np.sin(th)


def d_graticule(cv):
    W, H, s = cv.W, cv.H, cv.s
    if cv.shape == "portrait":
        R = 0.88 * W / (4 * SQ2)
    else:
        R = min(0.70 * H / (2 * SQ2), 0.80 * W / (4 * SQ2))
    O = C = cv.F
    m = 0.72 * R
    r = np.sqrt(gold_field(cv, C))
    X, Y = (cv.x - O[0]) / R, -(cv.y - O[1]) / R
    q = np.sqrt((X / (2 * SQ2)) ** 2 + (Y / SQ2) ** 2)        # 1 on the outline
    inside = q < 1
    th = np.arcsin(np.clip(Y / SQ2, -1, 1))
    phi = np.arcsin(np.clip((2 * th + np.sin(2 * th)) / math.pi, -1, 1))
    lam = math.pi * X / (2 * SQ2 * np.maximum(np.cos(th), 1e-4))
    lam = np.where(inside, lam, 0)
    phi = np.where(inside, phi, 0)
    fade = (1 - 0.6 * smoothstep(0.35 * s, 1.2 * s, r)) * cv.calm
    clear = smoothstep(0.56 * m, 0.62 * m, r)
    qy, qx = np.gradient(q)
    edge_px = (1 - q) / np.maximum(np.sqrt(qx * qx + qy * qy), 1e-6)   # px inside the outline
    within = np.clip(edge_px - cv.px(1.4), 0, 1)

    # meridians and parallels every 30 degrees, left out where they crowd
    lines = 0.0
    for ang, top in ((lam, 5), (phi, 2)):
        g = ang / math.radians(30)
        gy, gx = np.gradient(g)
        slope = np.sqrt(gx * gx + gy * gy)
        n = np.rint(g)
        d = np.abs(g - n) / np.maximum(slope, 1e-6)
        c = np.clip(0.5 + cv.px(1.1) / 2 - d, 0, 1) * (np.abs(n) <= top) * (1 - smoothstep(0.08, 0.14, slope))
        lines = np.maximum(lines, c)
    cv.over(lines * within * clear * fade, cv.ink, cv.a(0.18))

    # the tropics and the polar circles, dashed
    dash = (np.mod((cv.x - O[0]) / (9 * cv.u), 1.0) < 0.55)
    gy, gx = np.gradient(phi)
    circ = 0.0
    for deg in (23.4367, 66.5633):
        for sg in (-1, 1):
            circ = np.maximum(circ, _iso(cv, phi, sg * math.radians(deg), 1.1, gy, gx))
    cv.over(circ * dash * within * clear * fade, cv.ink, cv.a(0.26))

    # Tissot's indicatrices: a circle of 4.5 degrees on the sphere every 30
    # degrees; one is drawn whole or not at all, kept only where all of it is
    # at least 0.54 m from the mark's ring centre
    rho = math.radians(TISSOT_RHO)
    beta = np.linspace(0, 2 * math.pi, 181)[:-1]
    keep = np.zeros((5, 11), np.float32)
    for a_ in range(5):
        for b_ in range(11):
            p0, l0 = math.radians(30 * (a_ - 2)), math.radians(30 * (b_ - 5))
            pp = np.arcsin(math.sin(p0) * math.cos(rho) + math.cos(p0) * math.sin(rho) * np.cos(beta))
            ll = l0 + np.arctan2(np.sin(beta) * math.sin(rho) * math.cos(p0), math.cos(rho) - math.sin(p0) * np.sin(pp))
            mx, my = _moll(pp, ll)
            keep[a_, b_] = float(np.min(np.hypot(mx, my)) * R - cv.px(1.2) / 2 > 0.54 * m)
    st = math.radians(30)
    ip = np.clip(np.rint(phi / st), -2, 2)
    il = np.clip(np.rint(lam / st), -5, 5)
    p0, l0 = ip * st, il * st
    hv = np.sin((phi - p0) / 2) ** 2 + np.cos(phi) * np.cos(p0) * np.sin((lam - l0) / 2) ** 2
    dd = 2 * np.arcsin(np.sqrt(np.clip(hv, 0, 1)))
    near = (dd < 2 * rho) & inside
    gy, gx = np.gradient(dd)
    slope = np.maximum(np.sqrt(gx * gx + gy * gy), 1e-6)
    ring = np.clip(0.5 + cv.px(1.2) / 2 - np.abs(dd - rho) / slope, 0, 1) * near
    ring = ring * keep[(ip + 2).astype(np.int32), (il + 5).astype(np.int32)]
    cv.over(ring * fade, cv.ink, cv.a(0.55))

    # the outline of the world
    cv.over(np.clip(0.5 + cv.px(1.4) / 2 - np.abs(edge_px), 0, 1) * fade, cv.ink, cv.a(0.60))
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 7.33 watershed: two river basins and the divide between them ------------
_SHED = {}
SHED_CELL = 0.012      # the terrain's grid, in s
SHED_A0 = 110          # a channel drains at least this many cells


def _terrain(X, Y, portrait):
    """Elevation: falling away from the summit (F) along the valley, rising across
    it, with noise at every scale. The valley runs out to both sides below the
    mark, or straight down in portrait. The white noise, one value per cell, is
    Scheidegger's: it lets each cell pick its own way down, so the streams join
    up into trees instead of running in parallel."""
    zero = np.zeros_like(X)
    if portrait:
        along = np.maximum(Y, -0.3 * Y)
        across = X - 0.10 * fbm(Y / 0.7 + 5.1, zero + 1.0, 2, seed=32) / 0.5
    else:
        along = np.abs(X)
        across = Y - 0.12 - 0.10 * fbm(X / 0.7 + 5.1, zero + 1.0, 2, seed=32) / 0.5
    c = SHED_CELL
    ix = np.rint(X / c).astype(np.int64) & 0xFFFFFFFF
    iy = np.rint(Y / c).astype(np.int64) & 0xFFFFFFFF
    white = _hash(ix, iy, 36).astype(np.float64) / 4294967296.0
    return (-0.45 * along + 0.60 * np.abs(across)
            + 0.12 * fbm(X / 0.50 + 2.3, Y / 0.50 + 1.9, 4, seed=31, gain=0.5) + 3.0 * c * white)


def _drainage(portrait):
    """Rivers on a terrain in design space (units of s, origin at F): every
    cell drains to one of its eight neighbours (pits over their lowest rims),
    flow accumulation, Strahler order.
    The same for every canvas of one orientation."""
    if portrait in _SHED:
        return _SHED[portrait]
    c = SHED_CELL
    xs = np.arange(-0.72 if portrait else -1.90, (0.72 if portrait else 1.90) + 1e-9, c, dtype=np.float32)
    ys = np.arange(-0.82, 1.12 + 1e-9, c, dtype=np.float32)
    X, Y = np.meshgrid(xs, ys)
    ny, nx = X.shape
    z = _terrain(X, Y, portrait).astype(np.float64)
    # priority flood from the border: each cell drains to the neighbour it was
    # reached from, so a pit drains out over its lowest rim, as a lake does
    N = nx * ny
    zr = z.ravel()
    done = np.zeros(N, bool)
    rcv = np.full(N, -1, np.int64)
    heap = []
    border = np.zeros((ny, nx), bool)
    border[0, :] = border[-1, :] = border[:, 0] = border[:, -1] = True
    c_ = SHED_CELL
    wr = (_hash((np.rint(X / c_).astype(np.int64) & 0xFFFFFFFF), (np.rint(Y / c_).astype(np.int64) & 0xFFFFFFFF), 37)
          .astype(np.float64) / 4294967296.0).ravel()
    for i in np.flatnonzero(border.ravel()):
        heap.append((zr[i], wr[i], int(i)))
        done[i] = True
    heapq.heapify(heap)
    offs = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    popped = []
    while heap:
        h, _, i = heapq.heappop(heap)
        popped.append(i)
        iy, ix = divmod(i, nx)
        for dy, dx in offs:
            jy, jx = iy + dy, ix + dx
            if 0 <= jy < ny and 0 <= jx < nx:
                j = jy * nx + jx
                if not done[j]:
                    done[j] = True
                    rcv[j] = i
                    heapq.heappush(heap, (max(zr[j], h), wr[j], j))
    # then each cell drains to the neighbour reached before it down which the
    # land falls most steeply (or rises least, across a filled pit): the
    # neighbour the flood came from is always one, so no water runs in a loop,
    # and across a lake the stream follows the drowned valley floor
    rank = np.empty(N, np.int64)
    rank[np.array(popped)] = np.arange(N)
    rk, zz = rank.reshape(ny, nx), z
    best = np.full((ny, nx), -np.inf)
    to = rcv.reshape(ny, nx).copy()
    idx = np.arange(N).reshape(ny, nx)
    for dy, dx in offs:
        sl_y = slice(max(0, -dy), ny - max(0, dy))
        sl_x = slice(max(0, -dx), nx - max(0, dx))
        tl_y = slice(max(0, dy), ny - max(0, -dy))
        tl_x = slice(max(0, dx), nx - max(0, -dx))
        slope = (zz[sl_y, sl_x] - zz[tl_y, tl_x]) / math.hypot(dy, dx)
        ok_ = (rk[tl_y, tl_x] < rk[sl_y, sl_x]) & (slope > best[sl_y, sl_x])
        best[sl_y, sl_x] = np.where(ok_, slope, best[sl_y, sl_x])
        to[sl_y, sl_x] = np.where(ok_, idx[tl_y, tl_x], to[sl_y, sl_x])
    rcv = np.where(border.ravel(), -1, to.ravel())
    order_h = np.array(popped[::-1])
    acc = np.ones(N)
    for i in order_h:
        j = rcv[i]
        if j >= 0:
            acc[j] += acc[i]
    A0 = SHED_A0
    chan = acc >= A0
    strahler = np.zeros(N, np.int32)
    inmax = np.zeros(N, np.int32)
    incnt = np.zeros(N, np.int32)
    upmain = np.full(N, -1, np.int64)
    for i in order_h:
        if not chan[i]:
            continue
        o = 1 if inmax[i] == 0 else (inmax[i] + 1 if incnt[i] >= 2 else inmax[i])
        strahler[i] = o
        j = rcv[i]
        if j >= 0:
            if o > inmax[j]:
                inmax[j], incnt[j] = o, 1
            elif o == inmax[j]:
                incnt[j] += 1
            if upmain[j] < 0 or acc[i] > acc[upmain[j]]:
                upmain[j] = i
    # positions: the cell centre, jittered within the cell, then eased along the stream
    ii = np.arange(N)
    hx = _hash(ii % nx, ii // nx, 23)
    jx = ((hx & np.uint32(0xFFFF)).astype(np.float64) / 65535 - 0.5) * 0.6 * c
    jy = ((hx >> np.uint32(16)).astype(np.float64) / 65535 - 0.5) * 0.6 * c
    P = np.stack([X.ravel() + jx, Y.ravel() + jy], 1)
    ch = np.flatnonzero(chan)
    up, dn = upmain[ch], rcv[ch]
    ok = (up >= 0) & (dn >= 0)
    for _ in range(10):
        Q = P.copy()
        Q[ch[ok]] = 0.25 * P[up[ok]] + 0.5 * P[ch[ok]] + 0.25 * P[dn[ok]]
        P = Q
    _SHED[portrait] = dict(streams=_streams(P, rcv, chan, strahler), order=strahler, acc=acc, c=c,
                           divide=_divide(rcv, X, Y, c))
    return _SHED[portrait]


def _chaikin(pl, passes=3):
    """Corner cutting, the ends kept: a polyline rounded into a smooth curve."""
    for _ in range(passes):
        q_ = 0.75 * pl[:-1] + 0.25 * pl[1:]
        r_ = 0.25 * pl[:-1] + 0.75 * pl[1:]
        pl = np.concatenate([pl[:1], np.stack([q_, r_], 1).reshape(-1, 2), pl[-1:]])
    return pl


def _streams(P, rcv, chan, order):
    """Each stream as one curve: a run of cells of one Strahler order, from its
    head (or the confluence that made it) down to the cell where it ends,
    rounded by Chaikin's corner cutting. A stream that ends in a larger one
    ends on that one's curve. Returns [(order, points)]."""
    ch = np.flatnonzero(chan)
    dn = rcv[ch]
    same = (dn >= 0) & (order[np.maximum(dn, 0)] == order[ch])
    fed = np.zeros(len(order), bool)
    fed[dn[same]] = True
    out, curve_of = [], {}
    for k in range(int(order.max()), 0, -1):
        for i in ch[(order[ch] == k) & ~fed[ch]]:
            cells = [int(i)]
            while rcv[cells[-1]] >= 0:
                cells.append(int(rcv[cells[-1]]))
                if order[cells[-1]] != k:
                    break
            pl = _chaikin(P[cells])
            last = cells[-1]
            if order[last] != k and last in curve_of:   # end on the curve of the stream it joins
                tgt = curve_of[last]
                pl[-1] = tgt[np.argmin(np.sum((tgt - pl[-1]) ** 2, 1))]
            for c_ in (cells if order[cells[-1]] == k else cells[:-1]):
                curve_of[c_] = pl
            out.append((k, pl))
    return out


def _blur(a, k=2):
    """A small separable Gaussian (sigma k/2 cells) on a grid."""
    w = np.exp(-0.5 * (np.arange(-2 * k, 2 * k + 1) / (k / 2.0)) ** 2)
    w /= w.sum()
    for ax in (0, 1):
        p = np.pad(a, [(2 * k, 2 * k) if i == ax else (0, 0) for i in (0, 1)], mode="edge")
        a = sum(wi * np.take(p, np.arange(i, i + a.shape[ax]), axis=ax) for i, wi in enumerate(w))
    return a


def _divide(rcv, X, Y, c):
    """The divide between the two largest basins, as polylines in design space:
    each cell is labelled with the outlet it drains to, and the line is where
    the smoothed labels of the two basins cross."""
    ny, nx = X.shape
    N = nx * ny
    nxt = np.where(rcv >= 0, rcv, np.arange(N))
    for _ in range(40):
        nn = nxt[nxt]
        if np.array_equal(nn, nxt):
            break
        nxt = nn
    area = np.bincount(nxt, minlength=N)
    a, b = np.argsort(area)[-2:]
    ia = (nxt == a).reshape(ny, nx).astype(np.float64)
    ib = (nxt == b).reshape(ny, nx).astype(np.float64)
    ba, bb = _blur(ia), _blur(ib)
    S = ba - bb
    ok = (ba + bb) > 0.95
    pts = {}
    segs = []

    def cross(p, q):          # where S changes sign on the grid edge from corner p to corner q
        (y0, x0), (y1, x1) = p, q
        s0, s1 = S[y0, x0], S[y1, x1]
        t_ = s0 / (s0 - s1)
        return (X[y0, x0] + t_ * (X[y1, x1] - X[y0, x0]), Y[y0, x0] + t_ * (Y[y1, x1] - Y[y0, x0]))
    sg = S > 0
    cand = np.argwhere((sg[:-1, :-1] != sg[1:, :-1]) | (sg[:-1, :-1] != sg[:-1, 1:]) | (sg[1:, 1:] != sg[1:, :-1]))
    for y, x in cand:
        if not (ok[y, x] and ok[y + 1, x] and ok[y, x + 1] and ok[y + 1, x + 1]):
            continue
        edges = [((y, x), (y, x + 1)), ((y, x + 1), (y + 1, x + 1)), ((y + 1, x), (y + 1, x + 1)), ((y, x), (y + 1, x))]
        hit = [e for e in edges if sg[e[0]] != sg[e[1]]]
        for k in range(0, len(hit) - 1, 2):
            ends = []
            for e in hit[k:k + 2]:
                key = (min(e), max(e))
                if key not in pts:
                    pts[key] = cross(*e)
                ends.append(key)
            segs.append(tuple(ends))
    # chain the segments into lines
    by = {}
    for i, (p, q) in enumerate(segs):
        by.setdefault(p, []).append(i)
        by.setdefault(q, []).append(i)
    used = [False] * len(segs)
    lines = []
    starts = [k for k, v in by.items() if len(v) == 1] + list(by)
    for st in starts:
        for i in by[st]:
            if used[i]:
                continue
            line, cur = [st], st
            while True:
                nxt_i = [j for j in by[cur] if not used[j]]
                if not nxt_i:
                    break
                j = nxt_i[0]
                used[j] = True
                p, q = segs[j]
                cur = q if p == cur else p
                line.append(cur)
            if len(line) > 8:
                lines.append(_chaikin(np.array([pts[k] for k in line])))   # round the corners off the grid
    return lines


STYLE = {1: (0.8, 0.22), 2: (1.1, 0.34), 3: (1.7, 0.52), 4: (2.6, 0.70), 5: (3.4, 0.82), 6: (4.0, 0.88)}


def d_watershed(cv):
    W, H, s = cv.W, cv.H, cv.s
    F, m = cv.F, 0.17 * s
    r = np.sqrt(gold_field(cv))
    net = _drainage(cv.shape == "portrait")
    top = int(net["order"].max())
    cov = np.zeros((H, W), np.float32)
    for k in range(1, top + 1):
        width, alpha = STYLE[min(k, 6)]
        curves = [pl for o, pl in net["streams"] if o == k]

        def draw(cr, curves=curves, width=width):
            cr.set_line_width(cv.px(width))
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            for pl in curves:
                cr.move_to(F[0] + pl[0, 0] * s, F[1] + pl[0, 1] * s)
                for x, y in pl[1:]:
                    cr.line_to(F[0] + x * s, F[1] + y * s)
                cr.stroke()
        np.maximum(cov, cv.mask(draw) * cv.a(alpha), out=cov)
    fade = (1 - 0.55 * smoothstep(0.45 * s, 1.60 * s, r)) * smoothstep(0.60 * m, 0.95 * m, r) * cv.calm
    cv.over(cov * fade, cv.ink)
    u = cv.u

    def divide(cr):
        cr.set_line_width(cv.px(1.1))
        cr.set_dash([14 * u, 6 * u, 2.5 * u, 6 * u])
        for pl in net["divide"]:
            cr.move_to(F[0] + pl[0, 0] * s, F[1] + pl[0, 1] * s)
            for x, y in pl[1:]:
                cr.line_to(F[0] + x * s, F[1] + y * s)
            cr.stroke()
    cv.over(cv.mask(divide) * fade, cv.ink, cv.a(0.50))
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 7.34 soundings: a hydrographic survey sheet ----------------------------
ISOBATHS = (5, 10, 20, 30, 50, 100)
SURVEY_LINE, SURVEY_STEP, SURVEY_TO = 0.040, 0.010, 40.0   # s, s, metres


def _chart(portrait):
    """Where things are, in s from F: the coast's mean line below F, and the
    features (x, y, height, sigma): a cape, an island of two lobes and a bank."""
    if portrait:
        return 0.74, [(-0.30, 0.70, 0.16, 0.16), (0.22, -0.42, 1.07, 0.100)]
    return 0.33, [(-0.62, 0.30, 0.16, 0.16), (-0.52, -0.10, 0.22, 0.130), (-0.57, -0.12, 0.40, 0.040),
                  (-0.465, -0.075, 0.30, 0.030), (0.56, -0.22, 0.42, 0.090)]


def _seabed(X, Y, portrait):
    """Elevation in s (positive is land): a coast below F, wandering with noise,
    the features of _chart, each roughened by noise, and a finer noise in the
    shallows only, so the deep lines stay calm."""
    yc, feats = _chart(portrait)
    e = (Y - yc) + 0.085 * fbm(X / 0.42 + 4.1, Y / 0.42 + 9.7, 4, seed=41, gain=0.56) / 0.5
    rough = 1 + 0.5 * fbm(X / 0.12 + 7.7, Y / 0.12 + 3.3, 3, seed=43)
    for fx, fy, hgt, sig in feats:
        e = e + hgt * rough * np.exp(-((X - fx) ** 2 + (Y - fy) ** 2) / (2 * sig * sig))
    fine = 0.018 * fbm(X / 0.06 + 1.3, Y / 0.06 + 2.9, 2, seed=44) / 0.5
    return e + fine * smoothstep(-0.30, -0.08, e)


def _depth(e, portrait):
    """Metres below chart datum: 70 m at the coast's own distance below F."""
    yc, _ = _chart(portrait)
    t = np.maximum(-e, 0) / yc
    return 70.0 * (np.power(t + 0.08, 0.70) - 0.08 ** 0.70) / (1.08 ** 0.70 - 0.08 ** 0.70)


_SURVEY = {}


def _survey(portrait):
    """The soundings, in s from F: [(x, y, fix)]. Lines of soundings run
    straight up from the coast, as a survey runs them, across the contours,
    one every SURVEY_LINE, a sounding every SURVEY_STEP, out to SURVEY_TO
    metres; every eighth is a fix. Over each bank too deep to be reached from
    the shore, a star of three lines through its least depth. Worked out
    once over the widest view, so every canvas shows the same survey."""
    if portrait in _SURVEY:
        return _SURVEY[portrait]
    x0, x1, y0, y1 = -1.90, 1.90, -0.80, 1.10
    dep = lambda x, y: _depth(_seabed(x, y, portrait), portrait)
    st, sp = SURVEY_STEP, SURVEY_LINE
    I = np.arange(math.floor(x0 / sp), math.ceil(x1 / sp) + 1)
    J = np.arange(math.floor(y0 / st), math.ceil(y1 / st) + 1)
    XX, YY = np.meshgrid(I * sp, J * st)
    e = _seabed(XX, YY, portrait)
    D = _depth(e, portrait)
    land = e >= 0
    shoal = (D <= SURVEY_TO) & ~land
    # the survey: shoal water joined to the land along the lines, or across them
    reach = land.copy()
    for _ in range(400):
        grow = reach.copy()
        grow[:-1] |= reach[1:]
        grow[1:] |= reach[:-1]
        grow[:, :-1] |= reach[:, 1:]
        grow[:, 1:] |= reach[:, :-1]
        grow &= shoal | land
        if np.array_equal(grow, reach):
            break
        reach = grow
    pts = []
    sv = reach & ~land & (D >= 1.0)
    off = (_hash(I.astype(np.int64) & 0xFFFFFFFF, np.zeros_like(I) + 7, 81) % np.uint32(8)).astype(np.int64)
    fix = np.mod(J[:, None] + off[None, :], 8) == 0
    for x, y, f in zip(XX[sv], YY[sv], fix[sv]):
        pts.append((x, y, bool(f)))
    # the banks: a star over the least depth
    _, feats = _chart(portrait)
    for fx, fy, hgt, sig in feats[-1:]:
        g = np.linspace(-0.10, 0.10, 101)
        gx, gy = np.meshgrid(fx + g, fy + g)
        dd = dep(gx, gy)
        k = np.argmin(dd)
        cx, cy = gx.ravel()[k], gy.ravel()[k]
        if dd.ravel()[k] > SURVEY_TO or np.hypot(cx - XX, cy - YY)[sv].min(initial=9) < 0.10:
            continue
        pts.append((cx, cy, True))
        for n in range(3):
            a = math.radians(60 * n + 15)
            for k_ in range(2, 12):
                for sg in (-1, 1):
                    pts.append((cx + sg * k_ * 0.008 * math.cos(a), cy + sg * k_ * 0.008 * math.sin(a), False))
    _SURVEY[portrait] = pts
    return pts


def d_soundings(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    F, m = cv.F, 0.17 * s
    pt = cv.shape == "portrait"
    r = np.sqrt(gold_field(cv))
    e = _coarse(cv, lambda x, y: _seabed((x - F[0]) / s, (y - F[1]) / s, pt))
    D = _depth(e, pt)
    ey, ex = np.gradient(e)
    coast_d = e / np.maximum(np.sqrt(ex * ex + ey * ey), 1e-9)      # px, positive on land
    land = np.clip(0.5 + coast_d, 0, 1)
    sea = 1 - land
    clear = smoothstep(0.60 * m, 0.95 * m, r) * cv.calm
    side = 1 - 0.55 * smoothstep(0.50 * s, 1.60 * s, np.abs(cv.x - F[0]))
    # tints: the land along the shore, and the shallow water inside 5 m and 20 m
    gy, gx = np.gradient(D)
    sl = np.maximum(np.sqrt(gx * gx + gy * gy), 1e-6)
    in5 = np.clip(0.5 + (5 - D) / sl, 0, 1) * sea
    in20 = np.clip(0.5 + (20 - D) / sl, 0, 1) * sea
    shore = land * (1 - smoothstep(0.05, 0.25, e))            # e is about the distance inland, in s
    paper = {"dark": 1.0, "white": 0.6, "blue": 0.2, "pink": 0.6}[cv.pal]     # a tone shows more on paper than on black
    tint = (shore * cv.a(0.04) + in5 * cv.a(0.05) + (in20 - in5) * cv.a(0.022)) * paper
    cv.over(tint * side * clear, cv.ink)
    # the isobaths, each left out where it comes within 4 px of the next
    # shallower line (the coast for 5 m), full again 6 px away
    iso = 0.0
    prev = 0
    for L in ISOBATHS:
        room = smoothstep(4.0, 6.0, (L - prev) / sl)
        iso = np.maximum(iso, np.clip(0.5 + cv.px(1.0) / 2 - np.abs(D - L) / sl, 0, 1) * sea * room)
        prev = L
    cv.over(iso * side * clear, cv.ink, cv.a(0.30))
    # the coast
    cv.over(np.clip(0.5 + cv.px(1.6) / 2 - np.abs(coast_d), 0, 1) * side * clear, cv.ink, cv.a(0.75))
    # the soundings: a dot each; a fix is a small circle round its dot
    pts = _survey(pt)
    rd, rf = max(0.75, 1.5 * u), 3.6 * u
    mg = 0.06 * s

    def draw(cr, fixes):
        cr.set_line_width(cv.px(1.0))
        for x, y, f in pts:
            sx, sy = F[0] + x * s, F[1] + y * s
            if not (mg < sx < W - mg and 0.13 * H < sy < H - mg) or math.hypot(sx - F[0], sy - F[1]) < 0.70 * m:
                continue
            if fixes and f:
                cr.new_sub_path()
                cr.arc(sx, sy, rf, 0, 2 * math.pi)
            elif not fixes:
                cr.new_sub_path()
                cr.arc(sx, sy, rd, 0, 2 * math.pi)
        if fixes:
            cr.stroke()
        else:
            cr.fill()
    fadeS = side * cv.calm
    cv.over(cv.mask(lambda cr: draw(cr, False)) * fadeS, cv.ink, cv.a(0.55))
    cv.over(cv.mask(lambda cr: draw(cr, True)) * fadeS, cv.ink, cv.a(0.45))
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- space ----


# Space: 35-orbit, 36-transit, 37-spiral. Executed inside make_wallpapers' namespace.


def _poly_space(L, pts, width, colour, alpha, dash=None, close=False):
    """Stroke a polyline (list of (x, y) px) on layer L."""
    cr = L.cr
    cr.set_line_width(width)
    cr.set_dash(dash or [])
    L.source(colour, alpha)
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)
    if close:
        cr.close_path()
    cr.stroke()


def _ring_line(cv, rr, R, width):
    """Coverage of the circle r = R, from a distance array rr."""
    return np.clip(0.5 + cv.px(width) / 2 - np.abs(rr - R), 0, 1)


def _disc(rr, R):
    return np.clip(0.5 + R - rr, 0, 1)


def _kepler(M, e):
    """Eccentric anomaly E from mean anomaly M: E - e sin E = M (Newton)."""
    E = M if e < 0.8 else math.pi
    for _ in range(40):
        E -= (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
    return E


# ---- 35 orbit ---------------------------------------------------------------
def d_orbit(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    m = 0.16 * s
    a, e = 0.48 * s, 0.60
    b, c = a * math.sqrt(1 - e * e), a * e
    ax = (0.0, 1.0) if portrait else (1.0, 0.0)          # from the Sun toward the empty focus
    nx = (-ax[1], ax[0])
    centre = (0.5 * W, 0.5 * H)
    S = (centre[0] - c * ax[0], centre[1] - c * ax[1])    # the Sun, at the near focus: the mark
    F2 = (centre[0] + c * ax[0], centre[1] + c * ax[1])

    def P(along, across, o=S):
        return (o[0] + along * ax[0] + across * nx[0], o[1] + along * ax[1] + across * nx[1])

    def at_E(E, aa=a, ee=e):
        # position from the Sun, perihelion toward -ax
        bb = aa * math.sqrt(1 - ee * ee)
        return P(-aa * (math.cos(E) - ee), bb * math.sin(E))

    gold_field(cv, (0.5 * (S[0] + centre[0]), 0.5 * (S[1] + centre[1])))
    rS = cv.dist(*S)
    keep = np.clip(0.5 + rS - 0.62 * m, 0, 1)             # a clean disc, 0.19 m clear of the mark's ink

    # the inner planet's orbit: Mercury's eccentricity, its perihelion turned 140 degrees
    a2, e2, w2 = 0.155 * s, 0.206, math.radians(140)
    pts2 = []
    for j in range(361):
        nu = 2 * math.pi * j / 360
        r2 = a2 * (1 - e2 * e2) / (1 + e2 * math.cos(nu))
        pts2.append(P(-r2 * math.cos(nu + w2), r2 * math.sin(nu + w2)))

    L = cv.layer()
    cr = L.cr
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    n = 24                                                # equal steps of time
    # equal areas in equal times: two sectors of three steps each, one just past perihelion
    # (steps 1 to 4), one on the far side (steps 15 to 18), hatched between the inner
    # planet's orbit and the ellipse; their radii run from the Sun
    hstep = 10 * u * math.sqrt(2)                         # 45-degree hatching every 10 u
    for j0 in (1, 15):
        Es = [_kepler(2 * math.pi * (j0 + 3 * j / 60) / n, e) for j in range(61)]
        pts = [at_E(E) for E in Es]
        cr.save()
        cr.move_to(*S)
        for q in pts:
            cr.line_to(*q)
        cr.close_path()
        cr.clip()
        cr.rectangle(0, 0, W, H)
        cr.move_to(*pts2[0])
        for q in pts2[1:]:
            cr.line_to(*q)
        cr.close_path()
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        cr.clip()
        cr.set_fill_rule(cairo.FILL_RULE_WINDING)
        xs_ = [q[0] for q in pts] + [S[0]]
        ys_ = [q[1] for q in pts] + [S[1]]
        x0, x1 = min(xs_) - 2, max(xs_) + 2
        c0 = S[1] - S[0]                                  # lines y = x + c, falling to the right
        k0 = math.floor((min(ys_) - x1 - c0) / hstep)
        k1 = math.ceil((max(ys_) - x0 - c0) / hstep)
        for kh in range(k0, k1 + 1):
            ch = c0 + kh * hstep
            cr.move_to(x0, x0 + ch)
            cr.line_to(x1, x1 + ch)
        cr.set_line_width(cv.px(1.0))
        L.source(cv.ink, cv.a(0.22))
        cr.stroke()
        cr.restore()
        for q in (pts[0], pts[-1]):
            _poly_space(L, [S, q], cv.px(1.0), cv.ink, cv.a(0.40))
    # the axes of the ellipse, dash-dot
    dd = [16 * u, 5 * u, 2.5 * u, 5 * u]
    _poly_space(L, [P(-(a - c) - 0.05 * s, 0), P(a + c + 0.05 * s, 0)], cv.px(1.0), cv.ink, cv.a(0.24), dd)
    _poly_space(L, [P(0, -b - 0.05 * s, centre), P(0, b + 0.05 * s, centre)], cv.px(1.0), cv.ink, cv.a(0.24), dd)
    _poly_space(L, pts2, cv.px(1.1), cv.ink, cv.a(0.34), close=True)
    # the orbit itself
    _poly_space(L, [at_E(2 * math.pi * j / 720) for j in range(721)], cv.px(1.4), cv.ink, cv.a(0.66), close=True)
    # the empty focus: a cross; the centre: a point
    k = 0.016 * s
    _poly_space(L, [P(-k, 0, F2), P(k, 0, F2)], cv.px(1.1), cv.ink, cv.a(0.55))
    _poly_space(L, [P(0, -k, F2), P(0, k, F2)], cv.px(1.1), cv.ink, cv.a(0.55))
    L.source(cv.ink, cv.a(0.55))
    cr.arc(centre[0], centre[1], 2.2 * u, 0, 2 * math.pi)
    cr.fill()
    # where the planet is at each of 24 equal times: they crowd toward aphelion
    for j in range(n):
        p = at_E(_kepler(2 * math.pi * j / n, e))
        L.source(cv.ink, cv.a(0.80))
        cr.arc(p[0], p[1], 2.6 * u, 0, 2 * math.pi)
        cr.fill()
    # the planets themselves; the inner one 35 degrees round from the main perihelion's direction
    phi2 = math.radians(35)
    r2 = a2 * (1 - e2 * e2) / (1 + e2 * math.cos(phi2 - w2))
    for p, rad in ((at_E(_kepler(2 * math.pi * 5.5 / n, e)), 6.5 * u),
                   (P(-r2 * math.cos(phi2), r2 * math.sin(phi2)), 4.5 * u)):
        L.source(cv.ink, cv.a(0.90))
        cr.arc(p[0], p[1], rad, 0, 2 * math.pi)
        cr.fill()
    L.put(fade=keep * cv.calm)
    mc, _ = mark_cov(cv, S[0], S[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 36 transit -------------------------------------------------------------
def _transit_flux(d, rs, rp, u1, u2, rings=500):
    """Flux of a quadratically limb-darkened star of radius rs, a dark disc of
    radius rp at centre distances d in front of it. 1 out of transit."""
    r = (np.arange(rings, dtype=np.float64) + 0.5) / rings * rs
    dr = rs / rings
    mu = np.sqrt(np.maximum(1 - (r / rs) ** 2, 0))
    I = 1 - u1 * (1 - mu) - u2 * (1 - mu) ** 2
    total = np.sum(I * 2 * math.pi * r * dr)
    d = np.asarray(d, np.float64)[:, None]
    cosang = (r * r + d * d - rp * rp) / np.maximum(2 * r * d, 1e-9)
    ang = np.where(cosang <= -1, math.pi, np.arccos(np.clip(cosang, -1, 1)))   # half the arc hidden
    ang = np.where((d < 1e-9) & (r < rp), math.pi, ang)
    blocked = np.sum(I * 2 * ang * r * dr, axis=1)
    return 1 - blocked / total


def d_transit(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    m = 0.14 * s
    Rs = (0.27 if portrait else 0.21) * s
    S = (0.5 * W, (0.30 if portrait else 0.40) * H)
    k, bimp, u1, u2 = 0.15, 0.70, 0.40, 0.26               # Rp / R*, impact parameter, limb darkening
    Rp = k * Rs
    yp = S[1] + bimp * Rs                                 # the planet's path, across the lower disc
    ylc = (0.68 if portrait else 0.81) * H                # the light curve's out-of-transit level
    scale = 3.0 * s                                       # px per unit of flux
    gold_field(cv, S)
    rr = cv.dist(*S)
    dx = cv.x - S[0]
    side = (1 - 0.65 * smoothstep(0.50 * s, 1.50 * s, np.abs(dx))) * cv.calm

    # the star: limb-darkened light, the planet's shadow taken out of it
    mu = np.sqrt(np.clip(1 - (rr / Rs) ** 2, 0, 1))
    I = (1 - u1 * (1 - mu) - u2 * (1 - mu) ** 2) * _disc(rr, Rs)
    shadow = _disc(cv.dist(S[0], yp), Rp)
    cv.glow(I * (1 - shadow) * cv.calm, 0.0115 if cv.pal != "blue" else 0.0045)
    cv.over(_ring_line(cv, rr, Rs, 1.4) * cv.calm, cv.ink, cv.a(0.36))
    if cv.light:                                          # paper cannot be lit: the planet's body in ink
        cv.over(shadow * cv.calm, cv.ink, cv.a(0.18))

    # the planet at the four contacts and at mid-transit
    c14 = math.sqrt((Rs + Rp) ** 2 - (bimp * Rs) ** 2)
    c23 = math.sqrt((Rs - Rp) ** 2 - (bimp * Rs) ** 2)
    xs = (-c14, -c23, c23, c14)
    rings = 0.0
    hole = 0.0
    for x in xs + (0.0,):
        q = cv.dist(S[0] + x, yp)
        hole = np.maximum(hole, _disc(q, Rp + 2.5 * u))
        rings = np.maximum(rings, _ring_line(cv, q, Rp, 1.1 if x else 1.3) * (cv.a(0.36) if x else cv.a(0.75)))
    # the path: a hairline through the planets, an arrow at its far end
    span = min(Rs + 0.30 * s, 0.5 * W - 0.07 * s)
    path = np.clip(0.5 + cv.px(1.0) / 2 - np.abs(cv.y - yp), 0, 1) * (np.abs(dx) < span) * (1 - hole)
    cv.over(path * side, cv.ink, cv.a(0.30))
    cv.over(rings * cv.calm, cv.ink)

    L = cv.layer()
    cr = L.cr
    ah, aw = 11 * u, 3.4 * u
    tip = (S[0] + span, yp)
    L.source(cv.ink, cv.a(0.45))
    cr.move_to(*tip)
    cr.line_to(tip[0] - ah, yp - aw)
    cr.line_to(tip[0] - ah, yp + aw)
    cr.close_path()
    cr.fill()
    # the contacts dropped to the light curve, dashed
    for x in xs:
        _poly_space(L, [(S[0] + x, yp + Rp + 0.03 * s), (S[0] + x, ylc + 0.10 * s)],
              cv.px(1.0), cv.ink, cv.a(0.22), [5 * u, 5 * u])
    # the depth: the out-of-transit level carried across, dotted, and the floor
    fmin = float(_transit_flux([bimp * Rs], Rs, Rp, u1, u2)[0])
    ybot = ylc + scale * (1 - fmin)
    _poly_space(L, [(S[0] - c14, ybot), (S[0] + c14, ybot)], cv.px(1.0), cv.ink, cv.a(0.22), [2 * u, 4 * u])
    _poly_space(L, [(S[0] - c14, ylc), (S[0] + c14, ylc)], cv.px(1.0), cv.ink, cv.a(0.22), [2 * u, 4 * u])
    # depth dimension at the right, with heads
    xd = S[0] + c14 + 0.05 * s
    _poly_space(L, [(xd, ylc), (xd, ybot)], cv.px(1.0), cv.ink, cv.a(0.45))
    for y0, sg in ((ylc, 1), (ybot, -1)):
        cr.move_to(xd, y0)
        cr.line_to(xd - 2.7 * u, y0 + sg * 9 * u)
        cr.line_to(xd + 2.7 * u, y0 + sg * 9 * u)
        cr.close_path()
        L.source(cv.ink, cv.a(0.45))
        cr.fill()
    L.put(fade=side)

    # the light curve: the model, and the measurements scattered about it
    xcol = np.arange(W, dtype=np.float64) + 0.5 - S[0]
    flux = _transit_flux(np.sqrt(xcol ** 2 + (bimp * Rs) ** 2), Rs, Rp, u1, u2)
    yv = (ylc + scale * (1 - flux)).astype(np.float32)[None, :]
    Lc = min(0.90 * s, 0.5 * W - 0.07 * s)               # the observation: 0.9 s either side
    inside = np.clip(0.5 + Lc - np.abs(dx), 0, 1)
    cv.over(curve(cv, yv, 1.5) * inside * side, cv.ink, cv.a(0.80))
    wt = cv.px(1.0)                                       # a short tick closes each end
    tick = (np.clip(0.5 + wt / 2 - np.abs(np.abs(dx) - (Lc - wt / 2)), 0, 1)
            * np.clip(0.5 + 6 * u - np.abs(cv.y - ylc), 0, 1))
    cv.over(tick * side, cv.ink, cv.a(0.45))
    pitch = 9 * u
    ix = np.floor(dx / pitch)
    xc = (ix + 0.5) * pitch
    fl = np.interp(xc[0], xcol, flux)[None, :]
    h = _hash(ix.astype(np.int32), np.zeros_like(ix, np.int32), 51)
    h2 = _hash(ix.astype(np.int32), np.ones_like(ix, np.int32), 51)
    g = ((h & np.uint32(0xFFFF)).astype(np.float32) + 0.5) / 65536.0
    g2 = ((h2 & np.uint32(0xFFFF)).astype(np.float32) + 0.5) / 65536.0
    noise = np.sqrt(-2 * np.log(g)) * np.cos(2 * math.pi * g2)            # Box-Muller: Gaussian
    yd = ylc + scale * (1 - fl + 0.0022 * noise)
    dots = np.clip(0.5 + max(1.6 * u, 1.0) - np.sqrt((dx - xc) ** 2 + (cv.y - yd) ** 2), 0, 1)
    cv.over(dots * (np.abs(xc) < Lc - 4 * u) * side, cv.ink, cv.a(0.42))

    mc, _ = mark_cov(cv, S[0], S[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 37 spiral --------------------------------------------------------------
def d_spiral(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    F, m = cv.F, 0.15 * s
    gold_field(cv)
    inc = math.radians(52)                                 # tilt of the disc from face-on
    pa = math.radians(-72 if portrait else -16)            # its major axis, from the horizontal
    pitch = math.radians(20)                               # of the arms, as M51's
    kk = math.tan(pitch)
    r0, Rd, Rmax = 0.16 * s, 0.26 * s, 0.78 * s            # the arms start at r0
    ci, cp, sp = math.cos(inc), math.cos(pa), math.sin(pa)
    ph0 = 0.0 if portrait else math.pi / 2                # where the arms start, round the disc

    def plane(x, y):
        """Screen offset from the centre to (R, theta) in the galaxy's plane."""
        xr = x * cp + y * sp
        yr = (-x * sp + y * cp) / ci
        return np.sqrt(xr * xr + yr * yr), np.arctan2(yr, xr)

    def screen(R, th):
        xr, yr = R * math.cos(th), R * math.sin(th) * ci
        return F[0] + xr * cp - yr * sp, F[1] + xr * sp + yr * cp

    def arms(R, th):
        """0..1: how close (R, theta) lies to one of the two arms, thinning outward."""
        psi = th - ph0 - np.log(np.maximum(R, 1e-3) / r0) / kk
        dpsi = np.mod(psi + math.pi / 2, math.pi) - math.pi / 2   # two arms, pi apart
        dperp = R * math.sin(pitch) * np.abs(dpsi)
        w = 0.014 * s + 0.042 * R
        taper = np.sqrt(1 - smoothstep(0.35 * Rmax, 0.75 * Rmax, R))
        return np.exp(-(dperp / w) ** 2 / 2) * taper

    # all of the galaxy lies in the box round its outer ellipse: work there only
    hx = math.hypot(Rmax * cp, Rmax * ci * sp) + 8 * u
    hy = math.hypot(Rmax * sp, Rmax * ci * cp) + 8 * u
    x0, x1 = max(0, int(F[0] - hx)), min(W, int(F[0] + hx) + 1)
    y0, y1 = max(0, int(F[1] - hy)), min(H, int(F[1] + hy) + 1)

    def full(sub):
        out = np.zeros((H, W), np.float32)
        out[y0:y1, x0:x1] = sub
        return out

    dx, dy = cv.x[:, x0:x1] - F[0], cv.y[y0:y1] - F[1]
    calm = cv.calm[y0:y1]
    rS = np.sqrt(dx * dx + dy * dy)
    keep = smoothstep(0.80 * m, 1.20 * m, rS) * calm
    R, th = plane(dx, dy)
    outer = 1 - smoothstep(0.55 * Rmax, Rmax, R)
    inner = smoothstep(0.12 * s, 0.24 * s, R)
    # light: the bulge, and the arms faintly lit
    cv.glow(full(np.exp(-(R / (0.075 * s)) ** 2 / 2) * calm), 0.0140 if cv.pal != "blue" else 0.0035)
    cv.glow(full(arms(R, th) * outer * inner * np.exp(-R / (0.55 * s)) * calm), 0.0032)

    # the stars: one candidate per cell of a lattice on F, kept with the density at its place
    p = 6.0 * u
    jx = np.arange(math.floor((x0 - F[0]) / p), math.ceil((x1 - F[0]) / p), dtype=np.int32)
    jy = np.arange(math.floor((y0 - F[1]) / p), math.ceil((y1 - F[1]) / p), dtype=np.int32)
    ix, iy = np.meshgrid(jx, jy)
    f = [((_hash(ix, iy, 71 + j) & np.uint32(0xFFFF)).astype(np.float64) + 0.5) / 65536.0 for j in range(4)]
    sx = (ix + 0.5 + (f[0] - 0.5) * 0.6) * p
    sy = (iy + 0.5 + (f[1] - 0.5) * 0.6) * p
    Rs_, ths = plane(sx, sy)
    dens = (1.0 * arms(Rs_, ths) + 0.035) * np.exp(-Rs_ / Rd)
    dens *= (1 - smoothstep(0.55 * Rmax, Rmax, Rs_)) * smoothstep(0.12 * s, 0.24 * s, Rs_) * 1.6
    on = f[2] < dens
    L = cv.layer()
    cr = L.cr
    for lo, hi, size, alpha in ((0.0, 0.70, 1.0, 0.45), (0.70, 0.93, 1.45, 0.62), (0.93, 1.01, 2.1, 0.85)):
        sel = on & (f[3] >= lo) & (f[3] < hi)
        rad = max(size * u, 0.8)                           # never under 0.8 px
        for x, y in zip(F[0] + sx[sel], F[1] + sy[sel]):
            cr.move_to(x + rad, y)
            cr.arc(x, y, rad, 0, 2 * math.pi)
        L.source(cv.ink, cv.a(alpha))
        cr.fill()

    L.put(fade=full(keep))

    # the two log spirals the arms follow, as hairlines, fading out with the disc
    L = cv.layer()
    for arm0 in (0.0, math.pi):
        pts = []
        for j in range(2000):
            Rj = r0 * math.exp(j * 0.004)
            if Rj > 0.80 * Rmax:
                break
            pts.append(screen(Rj, ph0 + arm0 + math.log(Rj / r0) / kk))
        _poly_space(L, pts, cv.px(1.0), cv.ink, cv.a(0.22))
    L.put(fade=full(keep * (1 - smoothstep(0.45 * Rmax, 0.80 * Rmax, R))))
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- geology ----


# Geology: 38-strata, 39-seismogram, 40-crystal (PROMPT 7.38 to 7.40).
# Executed inside make_wallpapers' namespace: every helper and constant is here.


# ---- 7.38 strata: an eroded anticline, cut by a normal fault ----------------
# The beds from the top down: thickness in u and what they are. Shale is drawn
# as short dashes along the bedding, sandstone as stipple, limestone as brick.
_BEDS = [(64, "plain"), (36, "sand"), (72, "plain"), (48, "lime"), (58, "plain"), (30, "shale"),
         (84, "plain"), (40, "sand"), (66, "plain"), (54, "lime"), (46, "plain"), (32, "shale")]


def _fold(xn):
    """How far the beds are lifted at xn (in s from the centre), in s: one
    anticline under the mark, with a shallow syncline either side of it."""
    return 0.22 * np.exp(-(xn / 0.28) ** 2 / 2) - 0.05 * np.exp(-(xn / 0.80) ** 2 / 2)


def _section(cv, xr, D, slope):
    """Bedding lines and lithology patterns for the depth D (px below the
    folded datum) at horizontal positions xr (px, one row)."""
    u = cv.u
    beds = _BEDS * 4
    th = np.array([t for t, _ in beds], np.float32) * u
    d = (np.concatenate([[0.0], np.cumsum(th)]) - 0.12 * cv.s).astype(np.float32)   # the pile starts above the datum
    idx = np.clip(np.searchsorted(d, D), 1, len(d) - 1)
    lo, hi = d[idx - 1], d[idx]
    away = np.minimum(np.abs(D - lo), np.abs(hi - D))           # to the nearer bed boundary, along the vertical
    norm = np.sqrt(1 + slope * slope)
    lines = np.clip(0.5 + cv.px(1.1) / 2 - away / norm, 0, 1)
    bed = idx - 1
    kinds = np.array([{"plain": 0, "shale": 1, "sand": 2, "lime": 3}[k] for _, k in beds], np.int32)
    kind = kinds[np.clip(bed, 0, len(kinds) - 1)]
    inner = smoothstep(2.5 * u, 4.5 * u, away / norm)             # patterns keep off the boundaries
    w = cv.px(1.0)
    # shale: short dashes along the bedding, rows 8 u apart, every other row offset
    row = np.floor((D - lo) / (8 * u))
    rv = (D - lo) - (row + 0.5) * 8 * u
    run = np.mod(xr + row * 9 * u, 18 * u)
    shale = np.clip(0.5 + w / 2 - np.abs(rv) / norm, 0, 1) * (run < 10 * u)
    # sandstone: one dot in each 11 u cell, placed by the noise, about half of them drawn
    c = 11 * u
    ci, cj = np.floor(xr / c).astype(np.int32), np.floor(D / c).astype(np.int32)
    h = _hash(ci, cj, 38)
    ox = (h & np.uint32(0xFF)).astype(np.float32) / 255.0
    oy = ((h >> np.uint32(8)) & np.uint32(0xFF)).astype(np.float32) / 255.0
    keep = ((h >> np.uint32(16)) & np.uint32(0xFF)) < 140
    dd = np.sqrt((xr - (ci + 0.15 + 0.7 * ox) * c) ** 2 + ((D - (cj + 0.15 + 0.7 * oy) * c) / norm) ** 2)
    sand = np.clip(0.5 + max(0.75, 1.0 * u) - dd, 0, 1) * keep
    # limestone: courses about 22 u high, joints every 0.028 s along the bed and square
    # to it, staggered course to course. a is the distance along the bed's middle,
    # from the centre, of the foot of the normal through the pixel.
    t_b = hi - lo
    n_c = np.maximum(1, np.rint(t_b / (22 * u)))
    v = (D - lo) / np.maximum(t_b, 1e-3) * n_c
    course = np.floor(v)
    cline = np.abs(v - np.rint(v)) * t_b / n_c
    jp = 0.028 * cv.s
    arc = np.cumsum(norm, axis=1)
    arc = arc - arc[0, int(np.argmin(np.abs(xr[0])))]
    a = arc - slope * (D - 0.5 * (lo + hi)) / norm
    jx = np.abs(np.mod(a + course * jp / 2, jp) - jp / 2)
    lime = np.maximum(np.clip(0.5 + w / 2 - cline / norm, 0, 1) * (np.rint(v) > 0) * (np.rint(v) < n_c),
                      np.clip(0.5 + w / 2 - jx, 0, 1))
    pat = np.where(kind == 1, shale, np.where(kind == 2, sand, np.where(kind == 3, lime, 0.0))) * inner
    within = (D > d[0]) & (D < d[-1])
    return lines * within, pat * within


def d_strata(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    C, m = (0.5 * W, (0.24 if portrait else 0.28) * H), 0.15 * s
    gold_field(cv, C)
    ys = (0.52 if portrait else 0.58) * H                         # the ground
    xr = cv.x - 0.5 * W
    xn = xr / s
    zero = np.zeros((1, 1), np.float32)
    ground = ys + 0.010 * s * fbm(xn / 0.45 + 2.3, zero + 1.7, 3, seed=17) / 0.5
    datum = ys - 0.020 * s       # the pile's depth origin before folding: its top was 0.12 s above this, since worn away
    # the fault: normal, dipping 60 degrees to the right; the hanging wall has dropped by a throw of 0.07 s
    dip, throw = math.radians(60), 0.07 * s
    xf0 = (0.18 if portrait else 0.42) * s
    deep = (0.10 * s, 0.40 * s, 0.75) if portrait else (0.10 * s, 0.60 * s, 0.70)   # the fade with depth
    shift = throw / math.tan(dip)
    r0 = int(max(0, math.floor(float(ground.min())) - 2))           # the section only lies below the ground
    y = cv.y[r0:]
    xfault = 0.5 * W + xf0 + (y - ys) / math.tan(dip)              # (rows,1)
    hang = np.clip(0.5 + (cv.x - xfault) * math.sin(dip), 0, 1)   # right of the fault
    foot_f, hang_f = s * _fold(xn), s * _fold((xr - shift) / s)
    foot_s = np.gradient(foot_f[0])[None, :]
    hang_s = np.gradient(hang_f[0])[None, :]
    l1, p1 = _section(cv, xr, y - datum + foot_f, foot_s)
    l2, p2 = _section(cv, xr - shift, y - throw - datum + hang_f, hang_s)
    lines = l1 * (1 - hang) + l2 * hang
    pats = p1 * (1 - hang) + p2 * hang
    below = np.clip(0.5 + y - ground, 0, 1)
    side = (1 - 0.65 * smoothstep(0.50 * s, 1.50 * s, np.abs(xr))) * cv.calm[r0:]
    side = side * (1 - deep[2] * smoothstep(deep[0], deep[1], y - ys))          # and with depth
    gap = np.clip(np.abs(cv.x - xfault) * math.sin(dip) - 0.5 * cv.px(1.6) - 1.0, 0, 1)   # beds stop at the fault
    fault = np.clip(0.5 + cv.px(1.6) / 2 - np.abs(cv.x - xfault) * math.sin(dip), 0, 1)
    full = np.zeros((H, W), np.float32)
    full[r0:] = pats * below * gap * side
    cv.over(full, cv.ink, cv.a(0.20))
    full[r0:] = lines * below * gap * side
    cv.over(full, cv.ink, cv.a(0.36))
    full[r0:] = fault * below * side
    cv.over(full, cv.ink, cv.a(0.62))
    side_all = (1 - 0.65 * smoothstep(0.50 * s, 1.50 * s, np.abs(xr))) * cv.calm
    side_all = side_all * (1 - deep[2] * smoothstep(deep[0], deep[1], cv.y - ys))
    # the ground, the fault and the anticline's axial trace
    cv.over(curve(cv, ground, 1.4) * side_all, cv.ink, cv.a(0.62))
    L = cv.layer()
    cr = L.cr
    cr.set_line_width(cv.px(1.0))
    cr.set_dash([16 * u, 5 * u, 2.5 * u, 5 * u])
    L.source(cv.ink, cv.a(0.24))
    cr.move_to(0.5 * W, ys + 0.03 * s)
    cr.line_to(0.5 * W, H + 10)
    cr.stroke()
    # the sense of slip: a half-arrow either side of the fault, footwall up, hanging wall down
    cr.set_dash([])
    cr.set_line_width(cv.px(1.4))
    L.source(cv.ink, cv.a(0.62))
    ya = ys + (0.16 if portrait else 0.24) * s
    ax, ay = 0.5 * W + xf0 + (ya - ys) / math.tan(dip), ya
    tx, ty = math.cos(dip), math.sin(dip)                        # down the dip
    nx, ny = ty, -tx                                             # toward the hanging wall
    ln, off, hl, hw = 0.060 * s, 17 * u, 12 * u, 4.5 * u
    for sgn in (1, -1):                                          # +1: the hanging wall, moving down
        cx, cy = ax + sgn * off * nx, ay + sgn * off * ny
        dx_, dy_ = sgn * tx, sgn * ty                            # the way this side moved
        head = (cx + dx_ * ln / 2, cy + dy_ * ln / 2)
        base = (head[0] - dx_ * hl, head[1] - dy_ * hl)
        cr.move_to(cx - dx_ * ln / 2, cy - dy_ * ln / 2)
        cr.line_to(*base)
        cr.stroke()
        # a filled half head, on the side away from the fault
        cr.move_to(*head)
        cr.line_to(base[0] - nx * cv.px(1.4) / 2 * sgn, base[1] - ny * cv.px(1.4) / 2 * sgn)
        cr.line_to(base[0] + sgn * nx * hw, base[1] + sgn * ny * hw)
        cr.close_path()
        cr.fill()
    L.put(fade=side_all)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 7.39 seismogram: a drum record, and the earthquake on it ---------------
def _quake(t):
    """Ground motion, in s, t (in s of record) after the P arrival."""
    tau = 2 * math.pi
    tp = np.maximum(t, 0)
    p = 0.010 * smoothstep(0.0, 0.006, t) * np.exp(-tp / 0.10) * (np.sin(tau * tp / 0.016) + 0.6 * np.sin(tau * tp / 0.011 + 1.3)) / 1.6
    ts = np.maximum(t - 0.26, 0)
    sw = 0.024 * smoothstep(0.26, 0.268, t) * np.exp(-ts / 0.16) * (np.sin(tau * ts / 0.026 + 0.4) + 0.5 * np.sin(tau * ts / 0.017 + 2.1)) / 1.5
    # surface waves: the long periods arrive first (dispersion), 0.080 falling to 0.030
    tl = np.maximum(t - 0.50, 0)
    T, f0, f1 = 0.90, 1 / 0.080, 1 / 0.030
    kf = (f1 - f0) / T
    ph = np.where(tl < T, f0 * tl + 0.5 * kf * tl * tl, f0 * T + 0.5 * kf * T * T + f1 * (tl - T))
    lw = 0.042 * smoothstep(0.50, 0.62, t) * np.exp(-tl / 0.42) * np.sin(tau * ph)
    zero = np.zeros_like(t)
    coda = 0.010 * smoothstep(0.26, 0.30, t) * np.exp(-ts / 0.85) * fbm(t / 0.012 + 3.1, zero + 0.3, 2, seed=23) / 0.5
    return p + sw + lw + coda


def d_seismogram(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    F, m = cv.F, 0.15 * s
    gold_field(cv, F)
    gap = 0.034 * s
    y0, y1 = 0.18 * H, 0.92 * H
    n = int((y1 - y0) / gap) + 1
    hole = (RO / 100 + 0.14) * m                     # the record breaks off 0.14 m short of the mark's ink
    # one line of the drum is a whole number of minutes (0.125 s of record each), as wide as the canvas
    span = max(1, round(W / s / 0.125)) * 0.125
    X = np.arange(0.0, W + 1.0, 0.5, dtype=np.float32)
    ts = W / span                                    # px per unit of record
    zero = np.zeros_like(X)
    # the P wave arrives on the first line that passes 0.05 s clear below the break round the mark
    k0 = int(math.ceil((F[1] + hole + 0.05 * s - y0) / gap))
    tP = k0 * span + (0.5 * W - min(0.40 * s, 0.5 * W - 0.22 * s)) / ts
    L = cv.layer()
    cr = L.cr
    cr.set_line_width(cv.px(1.1))
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    for i in range(n):
        t = i * span + X / ts
        sig = 0.0026 * fbm(t / 0.022 + 0.7, zero + 4.2, 3, seed=9) / 0.5          # microseisms
        mm = np.mod(t, 0.125)                                                      # a minute mark every 0.125 s
        sig = sig + 0.006 * smoothstep(0.0, 0.0006, mm) * (1 - smoothstep(0.0040, 0.0046, mm))
        q = _quake(t - tP)
        sig = sig + q
        yv = y0 + i * gap - sig * s
        # a line that carries the earthquake is drawn darker than the quiet ones, and
        # the quiet ones grow fainter away from it
        quiet = 0.09 + 0.13 * math.exp(-((i - k0) * gap / (0.25 * s)) ** 2 / 2)
        L.source(cv.ink, cv.a(quiet + (0.55 - quiet) * float(smoothstep(0.002, 0.015, np.abs(q).max()))))
        keep = np.hypot(X - F[0], yv - F[1]) > hole
        edges = np.flatnonzero(np.diff(np.concatenate([[0], keep.astype(np.int8), [0]])))
        for a0, a1 in zip(edges[::2].tolist(), edges[1::2].tolist()):
            if a1 - a0 < 2 or (0 < a0 and a1 < len(X) and X[a1 - 1] - X[a0] < 0.03 * s):
                continue                             # no scraps where a line only grazes the break
            cr.move_to(float(X[a0]), float(yv[a0]))
            for x, y in zip(X[a0 + 1:a1].tolist(), yv[a0 + 1:a1].tolist()):
                cr.line_to(x, y)
            cr.stroke()
    side = (1 - 0.65 * smoothstep(0.50 * s, 1.50 * s, np.abs(cv.x - 0.5 * W))) * cv.calm
    L.put(fade=side)
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 7.40 crystal: quartz, as a crystallographer draws it -------------------
_QUARTZ = None


def _quartz():
    """A doubly terminated quartz crystal: m{10-10}, r{10-11}, z{01-11},
    s{11-21}, x{51-61}, class 32, c/a 1.1001. Returns vertices (N,3), and
    edges as (i, j, face a, face b), and the face normals."""
    global _QUARTZ
    if _QUARTZ is not None:
        return _QUARTZ
    ca, r3 = 1.1001, math.sqrt(3)
    b1, b2, b3 = np.array([1, 1 / r3, 0.0]), np.array([0, 2 / r3, 0.0]), np.array([0, 0, 1 / ca])
    c, sn = math.cos(2 * math.pi / 3), math.sin(2 * math.pi / 3)
    R3 = np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1]])
    R2 = np.diag([1.0, -1.0, -1.0])                  # the two-fold axis along a1
    group = [np.eye(3), R3, R3 @ R3, R2, R2 @ R3, R2 @ R3 @ R3]
    half = 1.30                                      # the prism's half length, in apothems
    forms = [((1, 0, 0), 1.00), ((1, 0, 1), 1.00), ((0, 1, 1), 1.10), ((1, 1, 1), 1.12), ((5, 1, 1), 1.07)]
    planes = []
    for (h, k, l), dist in forms:
        n0 = h * b1 + k * b2 + l * b3
        n0 = n0 / np.linalg.norm(n0)
        for g in group:
            nv = g @ n0
            if any(np.allclose(nv, q[0]) for q in planes):
                continue
            planes.append((nv, dist + abs(nv[2]) * half))
    N = np.array([p[0] for p in planes])
    D = np.array([p[1] for p in planes])
    verts = []
    for i in range(len(N)):
        for j in range(i + 1, len(N)):
            for k in range(j + 1, len(N)):
                A = N[[i, j, k]]
                if abs(np.linalg.det(A)) < 1e-9:
                    continue
                v = np.linalg.solve(A, D[[i, j, k]])
                if np.all(N @ v <= D + 1e-7) and not any(np.allclose(v, w, atol=1e-6) for w in verts):
                    verts.append(v)
    V = np.array(verts)
    on = np.abs(V @ N.T - D[None, :]) < 1e-6         # which planes each vertex lies on
    edges = []
    for i in range(len(V)):
        for j in range(i + 1, len(V)):
            both = np.where(on[i] & on[j])[0]
            if len(both) >= 2:
                edges.append((i, j, int(both[0]), int(both[1])))
    _QUARTZ = (V, edges, N, on)
    return _QUARTZ


def d_crystal(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    if portrait:
        C, Q = (0.5 * W, 0.22 * H), (0.5 * W, 0.62 * H)
    else:                                        # side by side, 0.50 s apart, about the centre
        C, Q = (0.5 * W - 0.25 * s, 0.50 * H), (0.5 * W + 0.25 * s, 0.50 * H)
    m = 0.17 * s
    gold_field(cv, ((C[0] + Q[0]) / 2, (C[1] + Q[1]) / 2))
    V, edges, N, _ = _quartz()
    # the clinographic angles, tan^-1 1/3 about c and tan^-1 1/6 from above, but the turn
    # counted from a1 on the screen's right plus 30 degrees (48.43 in all), so that no face
    # is seen edge on (the plain 18.43 leaves an r face and an x face nearly so)
    psi, e = math.radians(30) + math.atan(1 / 3), math.atan(1 / 6)
    Rz = np.array([[math.cos(psi), -math.sin(psi), 0], [math.sin(psi), math.cos(psi), 0], [0, 0, 1]])
    V1, N1 = V @ Rz.T, N @ Rz.T
    right, up, eye = np.array([1, 0, 0]), np.array([0, math.sin(e), math.cos(e)]), np.array([0, -math.cos(e), math.sin(e)])
    sx, sy = V1 @ right, V1 @ up
    front = N1 @ eye > 0
    k = 0.60 * s / (sy.max() - sy.min())
    mx, my = (sx.max() + sx.min()) / 2, (sy.max() + sy.min()) / 2

    def P(i):
        return Q[0] + k * (sx[i] - mx), Q[1] - k * (sy[i] - my)

    L = cv.layer()
    cr = L.cr
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    # the c axis, dash-dot, through both apexes and a little beyond
    top, bot = int(np.argmax(sy)), int(np.argmin(sy))
    (xt, yt), (xb, yb) = P(top), P(bot)
    ext = 0.04 * s / math.hypot(xt - xb, yt - yb)
    cr.set_line_width(cv.px(1.0))
    cr.set_dash([16 * u, 5 * u, 2.5 * u, 5 * u])
    L.source(cv.ink, cv.a(0.22))
    cr.move_to(xt + (xt - xb) * ext, yt + (yt - yb) * ext)
    cr.line_to(xb - (xt - xb) * ext, yb - (yt - yb) * ext)
    cr.stroke()
    # hidden edges dashed, then the visible ones over them
    cr.set_dash([7 * u, 5 * u])
    cr.set_line_width(cv.px(1.0))
    L.source(cv.ink, cv.a(0.30))
    for i, j, fa, fb in edges:
        if not (front[fa] or front[fb]):
            cr.move_to(*P(i))
            cr.line_to(*P(j))
            cr.stroke()
    cr.set_dash([])
    cr.set_line_width(cv.px(1.4))
    L.source(cv.ink, cv.a(0.65))
    for i, j, fa, fb in edges:
        if front[fa] or front[fb]:
            cr.move_to(*P(i))
            cr.line_to(*P(j))
            cr.stroke()
    L.put(fade=cv.calm)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- chemistry ----


# Chemistry: 41-ring (kekulene), 42-orbital (hydrogen orbitals), 43-spectrum (Balmer series).
# Executed inside make_wallpapers' namespace.


# ---- 41: kekulene, C48H24, in skeletal formula, the mark in its cavity -------------
def _kekulene(b):
    """Kekulene's skeleton round the origin, bond length b, pointy-top rings: the
    twelve rings at hex distance 2 from the centre. Returns (edges, circles,
    doubles): unique bonds, the six Clar sextets' centres and the six double bonds."""
    q3 = math.sqrt(3)
    e1, e2 = (q3 * b, 0.0), (q3 / 2 * b, -1.5 * b)          # neighbouring rings, 0 and 60 degrees
    cells = []
    for q in range(-2, 3):
        for r in range(-2, 3):
            if max(abs(q), abs(r), abs(q + r)) == 2:
                cells.append((q * e1[0] + r * e2[0], q * e1[1] + r * e2[1]))
    edges, circles, doubles = {}, [], []
    for cx, cy in cells:
        vs = [(cx + b * math.cos(math.radians(90 + 60 * k)), cy - b * math.sin(math.radians(90 + 60 * k)))
              for k in range(6)]
        ring = []
        for k in range(6):
            p, q_ = vs[k], vs[(k + 1) % 6]
            key = tuple(sorted(((round(p[0], 3), round(p[1], 3)), (round(q_[0], 3), round(q_[1], 3)))))
            edges[key] = (p, q_)
            ring.append((p, q_))
        if math.hypot(cx, cy) > 3.2 * b:                      # a corner (kinked) ring: one double bond,
            p, q_ = max(ring, key=lambda e: math.hypot((e[0][0] + e[1][0]) / 2, (e[0][1] + e[1][1]) / 2))
            f = 0.18 / (q3 / 2)                               # on its outermost edge, inner line 0.18 b in
            doubles.append(((p[0] + (cx - p[0]) * f, p[1] + (cy - p[1]) * f),
                            (q_[0] + (cx - q_[0]) * f, q_[1] + (cy - q_[1]) * f)))
        else:                                                 # a linear ring: a Clar sextet
            circles.append((cx, cy))
    return list(edges.values()), circles, doubles


def d_ring(cv):
    F, s, m = cv.F, cv.s, 0.18 * cv.s
    b = 0.068 * s
    r2 = gold_field(cv)
    cv.glow(np.exp(-r2 / (2 * (0.30 * s) ** 2)) * cv.calm, 0.0080)
    edges, circles, doubles = _kekulene(b)
    X, Y = F

    def bonds(cr):
        cr.set_line_width(cv.px(1.6))
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for (x0, y0), (x1, y1) in edges:
            cr.move_to(X + x0, Y + y0)
            cr.line_to(X + x1, Y + y1)
        for (x0, y0), (x1, y1) in doubles:
            cr.move_to(X + x0, Y + y0)
            cr.line_to(X + x1, Y + y1)
        cr.stroke()

    def rings(cr):
        cr.set_line_width(cv.px(1.3))
        for cx, cy in circles:
            cr.new_sub_path()
            cr.arc(X + cx, Y + cy, 0.56 * b, 0, 2 * math.pi)
        cr.stroke()

    cv.over(cv.mask(rings) * cv.calm, cv.ink, cv.a(0.38))
    cv.over(cv.mask(bonds) * cv.calm, cv.ink, cv.a(0.58))
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 42: the hydrogen orbitals, s, p and d, as isosurfaces ------------------------
_ORBS = [   # name, psi(x, y, z, r) unnormalised, box half-size in Bohr radii for the extent search,
            # drawn size (of the farthest point), and the lobes: (phase, the side of a plane it lies on)
    ("1s", lambda x, y, z, r: np.exp(-r), 6.0, 0.78, [(1, None)]),
    ("2px", lambda x, y, z, r: x * np.exp(-r / 2), 16.0, 1.0, [(1, None), (-1, None)]),
    ("2py", lambda x, y, z, r: y * np.exp(-r / 2), 16.0, 1.0, [(1, None), (-1, None)]),
    ("2pz", lambda x, y, z, r: z * np.exp(-r / 2), 16.0, 1.0, [(1, None), (-1, None)]),
    ("3dxy", lambda x, y, z, r: x * y * np.exp(-r / 3), 30.0, 1.0,
     [(1, (1, 1, 0)), (1, (-1, -1, 0)), (-1, (1, -1, 0)), (-1, (-1, 1, 0))]),
    ("3dxz", lambda x, y, z, r: x * z * np.exp(-r / 3), 30.0, 1.0,
     [(1, (1, 0, 1)), (1, (-1, 0, -1)), (-1, (1, 0, -1)), (-1, (-1, 0, 1))]),
    ("3dyz", lambda x, y, z, r: y * z * np.exp(-r / 3), 30.0, 1.0,
     [(1, (0, 1, 1)), (1, (0, -1, -1)), (-1, (0, 1, -1)), (-1, (0, -1, 1))]),
    ("3dx2y2", lambda x, y, z, r: (x * x - y * y) * np.exp(-r / 3), 30.0, 1.0,
     [(1, (1, 0, 0)), (1, (-1, 0, 0)), (-1, (0, 1, 0)), (-1, (0, -1, 0))]),
    ("3dz2", lambda x, y, z, r: (3 * z * z - r * r) * np.exp(-r / 3) / math.sqrt(3), 30.0, 1.0,
     [(1, (0, 0, 1)), (1, (0, 0, -1)), (-1, None)]),
]
ISO = 0.30          # the isosurface, as a fraction of the orbital's largest |psi|
_ORB_EXT = {}


def _orb_extent(name, fn, box):
    """(c, Rmax): the isovalue and the farthest point of the surface, in Bohr radii."""
    if name not in _ORB_EXT:
        g = np.linspace(-box, box, 121, dtype=np.float32)
        x, y, z = g[:, None, None], g[None, :, None], g[None, None, :]
        r = np.sqrt(x * x + y * y + z * z)
        v = np.abs(fn(x, y, z, r))
        c = ISO * float(v.max())
        _ORB_EXT[name] = (c, float(r[v >= c].max()))
    return _ORB_EXT[name]


# the view: azimuth 30 degrees, elevation 20, orthographic; x comes toward the eye at the lower left
_AZ, _EL = math.radians(30), math.radians(20)
_RIGHT = np.array([-math.sin(_AZ), math.cos(_AZ), 0.0], np.float32)
_UP = np.array([-math.sin(_EL) * math.cos(_AZ), -math.sin(_EL) * math.sin(_AZ), math.cos(_EL)], np.float32)
_EYE = np.array([math.cos(_EL) * math.cos(_AZ), math.cos(_EL) * math.sin(_AZ), math.sin(_EL)], np.float32)


def _orbital(cv, orb, cx, cy, R, out, hatch_out, solid_out, depth_out):
    """One orbital, nucleus at (cx, cy), the surface's farthest point R px out,
    seen as an opaque surface. Each lobe is traced on its own: its outline is
    drawn where no other lobe lies in front of it. Writes the outlines into out,
    the visible faces of the negative phase into hatch_out and the coverage of
    the whole silhouette into solid_out and the depth of the nearest surface,
    in px toward the eye from the nucleus, into depth_out."""
    name, fn, box, size, lobes = orb
    c, rmax = _orb_extent(name, fn, box)
    R = R * size
    k = rmax / R                                     # Bohr radii per px
    h = int(math.ceil(1.08 * R + 4))
    x0, x1 = max(0, int(cx) - h), min(cv.W, int(cx) + h + 1)
    y0, y1 = max(0, int(cy) - h), min(cv.H, int(cy) + h + 1)
    if x1 <= x0 or y1 <= y0:
        return
    a = ((np.arange(x0, x1, dtype=np.float32) + 0.5 - cx) * k)[None, :, None]
    bb = (-(np.arange(y0, y1, dtype=np.float32) + 0.5 - cy) * k)[:, None, None]
    t = np.linspace(1.04 * rmax, -1.04 * rmax, 128, dtype=np.float32)[None, None, :]   # front first, along the last axis
    X = a * _RIGHT[0] + bb * _UP[0] + t * _EYE[0]
    Y = a * _RIGHT[1] + bb * _UP[1] + t * _EYE[1]
    Z = a * _RIGHT[2] + bb * _UP[2] + t * _EYE[2]
    psi = fn(X, Y, Z, np.sqrt(X * X + Y * Y + Z * Z)) / c
    tv = t[0, 0, :]
    planes = {}
    res = []
    for sign, side in lobes:
        v = np.maximum(sign * psi, 0)
        if side is not None:                         # the two lobes either side of one plane share its test
            pos = next(q for q in side if q) > 0
            key = tuple(side) if pos else tuple(-q for q in side)
            if key not in planes:
                planes[key] = (X * key[0] + Y * key[1] + Z * key[2]) > 0
            v *= planes[key] if pos else ~planes[key]
        im = v.argmax(axis=-1)
        M = np.take_along_axis(v, im[..., None], -1)[..., 0]
        at = tv[im]                                  # depth where the ray grazes it
        hit = v >= 1
        first = np.where(M >= 1, tv[hit.argmax(axis=-1)], -np.inf)
        gy, gx = np.gradient(M)
        sl = np.maximum(np.sqrt(gx * gx + gy * gy), 1e-6)
        res.append((sign, M, at, first, sl, np.clip(0.5 + (M - 1) / sl, 0, 1)))
    w = cv.px(1.5)
    front = np.max(np.stack([r_[3] for r_ in res]), axis=0)
    body = np.max(np.stack([r_[5] for r_ in res]), axis=0)
    for i, (sign, M, at, first, sl, inside) in enumerate(res):
        others = [r_[3] for j, r_ in enumerate(res) if j != i]
        seen = (np.max(np.stack(others), axis=0) < at) if others else 1.0
        line = np.clip(0.5 + w / 2 - np.abs(M - 1) / sl, 0, 1) * seen
        np.maximum(out[y0:y1, x0:x1], line, out=out[y0:y1, x0:x1])
        if sign < 0:                                 # the negative phase, where it is the face seen
            face = inside * (first >= front)
            np.maximum(hatch_out[y0:y1, x0:x1], face, out=hatch_out[y0:y1, x0:x1])
    np.maximum(solid_out[y0:y1, x0:x1], body, out=solid_out[y0:y1, x0:x1])
    np.maximum(depth_out[y0:y1, x0:x1], front / k, out=depth_out[y0:y1, x0:x1])


def _orbital_places(cv):
    """Nucleus of each orbital and the surface radius R, in px: s | p p p | d d d d d."""
    W, H, s = cv.W, cv.H, cv.s
    if cv.shape == "portrait":                       # two rows: s | p p p, then the five d
        P = min(0.180 * s, 0.86 * W / 5)
        y1, y2 = 0.56 * H, 0.56 * H + 1.25 * P
        top = [(i, 0.5 * W + (x - 1.75) * P, y1) for i, x in zip(range(4), (0, 1.5, 2.5, 3.5))]
        return top + [(4 + j, 0.5 * W + (j - 2) * P, y2) for j in range(5)], 0.40 * P
    P = min(0.190 * s, (W - 0.20 * s) / 10)
    slots = [0, 1.5, 2.5, 3.5, 5, 6, 7, 8, 9]            # half a slot more between the shells
    return [(i, 0.5 * W + (slots[i] - 4.5) * P, 0.68 * H) for i in range(9)], 0.40 * P


def d_orbital(cv):
    W, H, s = cv.W, cv.H, cv.s
    portrait = cv.shape == "portrait"
    C, m = (0.5 * W, (0.30 if portrait else 0.31) * H), 0.17 * s
    gold_field(cv, C)
    places, R = _orbital_places(cv)
    line = np.zeros((H, W), np.float32)
    hatch = np.zeros((H, W), np.float32)
    body = np.zeros((H, W), np.float32)
    depth = np.full((H, W), -np.inf, np.float32)
    for i, x, y in places:
        _orbital(cv, _ORBS[i], x, y, R, line, hatch, body, depth)
    # the three axes through each nucleus, depth-tested against the surfaces:
    # a point of an axis is hidden where the nearest surface lies in front of it
    L = 1.30 * R
    wa = cv.px(1.0)
    axes = np.zeros((H, W), np.float32)
    for _, x, y in places:
        h = int(math.ceil(L + 4))
        x0, x1 = max(0, int(x) - h), min(W, int(x) + h + 1)
        y0, y1 = max(0, int(y) - h), min(H, int(y) + h + 1)
        dx = cv.x[:, x0:x1] - x
        dy = cv.y[y0:y1, :] - y
        dz = depth[y0:y1, x0:x1]
        bo = body[y0:y1, x0:x1]
        for ax in range(3):
            ex, ey = float(_RIGHT[ax]), -float(_UP[ax])          # the axis on screen, y down
            n = math.hypot(ex, ey)
            lam = (dx * ex + dy * ey) / (n * n)                  # px along the axis, in 3-D
            perp = np.abs(dx * ey - dy * ex) / n
            cov = np.clip(0.5 + wa / 2 - perp, 0, 1) * np.clip(0.5 + (L - np.abs(lam)) * n, 0, 1)
            pd = lam * float(_EYE[ax])                           # its depth toward the eye
            hid = np.where(np.isfinite(dz), (dz >= pd).astype(np.float32), bo)
            np.maximum(axes[y0:y1, x0:x1], cov * (1 - hid), out=axes[y0:y1, x0:x1])
    cv.over(axes * cv.calm, cv.ink, cv.a(0.22))
    # the negative phase hatched at 45 degrees, every 6 u, never closer than 5 px
    p = max(6 * cv.u, 5.0) * math.sqrt(2)
    g = (cv.x + cv.y) / p
    hl = np.clip(0.5 + cv.px(1.0) / 2 - np.abs(g - np.rint(g)) * p / math.sqrt(2), 0, 1)
    cv.over(hl * hatch * cv.calm, cv.ink, cv.a(0.30))
    cv.over(line * cv.calm, cv.ink, cv.a(0.74))
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 43: hydrogen's Balmer series at its true wavelengths -------------------------
BALMER_LIMIT = 364.60       # nm, in air: lambda_n = limit * n^2 / (n^2 - 4)
BALMER_B = {3: 2.86, 4: 1.00, 5: 0.468, 6: 0.259, 7: 0.159, 8: 0.105, 9: 0.0731, 10: 0.0530}   # case B, Hbeta = 1


def _balmer(n):
    return BALMER_LIMIT * n * n / (n * n - 4)


def d_spectrum(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    m = 0.20 * s
    Len = H if portrait else W
    lo, hi = (0.12 * Len, 0.80 * Len) if portrait else (0.10 * Len, 0.84 * Len)   # the limit and H-alpha
    k = (hi - lo) / (_balmer(3) - BALMER_LIMIT)     # px per nm

    def pos(lam):
        return lo + (lam - BALMER_LIMIT) * k

    mid = (_balmer(3) + _balmer(4)) / 2            # the mark in the gap between H-beta and H-alpha
    if portrait:
        C = (0.5 * W, H - pos(mid))
        along, across = (H - cv.y), (cv.x - C[0])  # (H,1) and (1,W)
    else:
        C = (pos(mid), 0.5 * H)
        along, across = cv.x, (cv.y - C[1])
    gold_field(cv, C)
    n_along = along.size
    au = along.reshape(-1).astype(np.float32)
    # the lines, as one profile along the axis
    w = cv.px(1.4)
    prof = np.zeros(n_along, np.float32)
    light = np.zeros(n_along, np.float32)
    n = 3
    while True:
        p0, p1 = pos(_balmer(n)), pos(_balmer(n + 1))
        if p0 - p1 < 4.0:                           # a line is left out once its neighbour is closer than 4 px
            break
        inten = BALMER_B.get(n, BALMER_B[10] * (10.0 / n) ** 3)
        a = 0.16 + 0.70 * (inten / BALMER_B[3]) ** 0.4
        wl = cv.px(1.2 + 1.6 * math.sqrt(inten / BALMER_B[3]))      # a bright line prints wider
        np.maximum(prof, np.clip(0.5 + wl / 2 - np.abs(au - p0), 0, 1) * cv.a(a), out=prof)
        light += np.exp(-((au - p0) / (0.006 * s)) ** 2 / 2) * (inten / BALMER_B[3]) ** 0.6
        n += 1
    last = n
    lim = pos(BALMER_LIMIT)
    cont = np.where(au < lim, np.exp(-(lim - au) / (18 * k)), 0) * smoothstep(lim, lim - 2 * w, au)
    hb = 0.20 * s
    band = np.clip(0.5 + hb - np.abs(across), 0, 1)
    # the light stays on the plate: full to 0.08 s, then a Gaussian fall, gone at its edge
    soft = (np.exp(-(np.maximum(np.abs(across) - 0.08 * s, 0) / (0.06 * s)) ** 2)
            * smoothstep(hb, hb - 0.02 * s, np.abs(across)))
    if portrait:
        prof, light, cont = prof[:, None], light[:, None], cont[:, None]
    else:
        prof, light, cont = prof[None, :], light[None, :], cont[None, :]
    # the plate, 350 to 680 nm
    span = np.clip(0.5 + along - pos(350), 0, 1) * np.clip(0.5 + pos(680) - along, 0, 1)
    cv.glow(light * soft * span * cv.calm, 0.0110)
    cv.glow(cont * soft * span * cv.calm, 0.0022)
    cv.over(prof * band * cv.calm, cv.ink)
    # the plate's two edges
    edges = np.clip(0.5 + cv.px(1.0) / 2 - np.abs(np.abs(across) - hb - 0.5 * cv.px(1.0)), 0, 1) * span
    cv.over(edges * cv.calm, cv.ink, cv.a(0.18))
    # the wavelength scale beside the plate, 350 to 680 nm: a tick every 10 nm, a long one every 50
    base = 0.26 * s
    wr = cv.px(1.1)
    rule = np.clip(0.5 + wr / 2 - np.abs(across - base), 0, 1) * span
    cv.over(rule * cv.calm, cv.ink, cv.a(0.30))
    lam = BALMER_LIMIT + (along - lo) / k           # the wavelength at each point of the axis
    for step, length, alpha in ((10, 0.012 * s, 0.30), (50, 0.026 * s, 0.55)):
        d = np.abs(lam - step * np.rint(lam / step)) * k
        on = np.clip(0.5 + along - pos(350) + 0.5, 0, 1) * np.clip(0.5 + pos(680) - along + 0.5, 0, 1)
        tick = np.clip(0.5 + wr / 2 - d, 0, 1) * np.clip(0.5 + across - base, 0, 1) * np.clip(0.5 + base + length - across, 0, 1)
        cv.over(tick * on * cv.calm, cv.ink, cv.a(alpha))
    cv.meta["balmer_lines"] = last - 3
    mc, _ = mark_cov(cv, C[0], C[1], m)
    cv.solid(mc, cv.mark)


# ---- maths ----


# Mathematics: 44-epicycles, 45-escape, 46-voronoi (PROMPT 7.44 to 7.46).
# Executed inside make_wallpapers' namespace.


def _stroke_mask(cv, paths, width, dash=None, cap=cairo.LINE_CAP_BUTT):
    """Coverage of polylines (lists of (x, y) in px), stroked with cairo."""
    def draw(cr):
        cr.set_line_width(width)
        cr.set_line_cap(cap)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        if dash:
            cr.set_dash(dash)
        for pts in paths:
            cr.move_to(*pts[0])
            for p in pts[1:]:
                cr.line_to(*p)
            cr.stroke()
    return cv.mask(draw)


def _circle_mask(cv, circles, width=None, dash=None):
    """Coverage of circles (x, y, r): stroked when width is given, else filled."""
    def draw(cr):
        if dash:
            cr.set_dash(dash)
        for x, y, r in circles:
            cr.new_sub_path()
            cr.arc(x, y, r, 0, 2 * math.pi)
            if width:
                cr.set_line_width(width)
                cr.stroke()
            else:
                cr.fill()
    return cv.mask(draw)


# ---- 7.44 epicycles: a square wave's Fourier series, drawn by its circles ----
def d_epicycles(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    k = 1.0 if portrait else min(1.0, W / (2.0 * s))   # narrower than 2:1, the figure shrinks
    m = 0.19 * s * k
    D = 0.42 * s * k                             # ring centre of the mark to the chain's origin
    if portrait:
        M = (0.5 * W, 0.22 * H)
        O = (M[0], M[1] + D)
    else:
        M = (max(0.5 * W - 0.58 * s * k, 0.20 * W), cv.F[1])
        O = (M[0] + D, M[1])
    gold_field(cv, ((M[0] + O[0]) / 2, (M[1] + O[1]) / 2))

    def T(a, b):                                 # along the time axis, and across it (up)
        return (O[0] + b, O[1] + a) if portrait else (O[0] + a, O[1] - b)

    A, P = 0.13 * s * k, 0.56 * s * k            # the square wave's height and period
    ns = [1, 3, 5, 7, 9, 11]                     # its first six terms: (4A/pi) sin(n x) / n
    rn = [4 * A / (math.pi * n) for n in ns]
    th0 = 0.30                                   # the instant drawn
    end = (H - O[1] if portrait else W - O[0]) + 0.05 * s

    # the chain at that instant: circle on circle
    c, centres = (0.0, 0.0), [(0.0, 0.0)]
    for r, n in zip(rn, ns):
        c = (c[0] + r * math.cos(n * th0), c[1] + r * math.sin(n * th0))
        centres.append(c)
    aw = max(p[0] + r for p, r in zip(centres, rn)) + 0.08 * s * k   # where the wave begins

    def S(th, upto=11):
        return sum(r * np.sin(n * th) for r, n in zip(rn, ns) if n <= upto)

    along = (cv.y - O[1]) if portrait else (cv.x - O[0])
    side = (1 - 0.75 * smoothstep(0.70 * s * k, 1.60 * s * k, along)) * cv.calm

    # the axis, from beyond the mark (through its mouth in landscape, from just
    # above the first circle in portrait) to the end; a tick at every jump
    a0 = -0.20 * s if portrait else -D + 0.62 * m
    axis = _stroke_mask(cv, [[T(a0, 0), T(end, 0)]], cv.px(1.0))
    cv.over(axis * side, cv.ink, cv.a(0.22))
    shift = (th0 % math.pi) / (2 * math.pi) * P  # th = th0 - 2 pi t / P is a multiple of pi here
    ticks = [[T(aw + shift + j * P / 2, -0.010 * s), T(aw + shift + j * P / 2, 0.010 * s)]
             for j in range(int((end - aw - shift) / (P / 2)) + 1)]
    cv.over(_stroke_mask(cv, ticks, cv.px(1.1)) * side, cv.ink, cv.a(0.40))

    # the function the series converges to: the square wave itself
    sq = []
    a = aw
    first = True
    while a < end:
        th = th0 - 2 * math.pi * (a - aw) / P
        lvl = A if math.sin(th - 1e-9) > 0 else -A
        nxt = aw + shift + math.floor((a - aw - shift) / (P / 2) + 1) * (P / 2)
        nxt = min(nxt, end)
        if not first:
            sq.append(T(a, -lvl))
        sq += [T(a, lvl), T(nxt, lvl)]
        first = False
        a = nxt + 1e-6
    cv.over(_stroke_mask(cv, [sq], cv.px(1.0)) * side, cv.ink, cv.a(0.26))

    # the earlier partial sums, ghosted, and the six-term sum, traced
    d = np.arange(0.0, end - aw, 0.5)
    th = th0 - 2 * math.pi * d / P
    ghosts = [[T(aw + dd, bb) for dd, bb in zip(d, S(th, n))] for n in (1, 3, 5)]
    cv.over(_stroke_mask(cv, ghosts, cv.px(1.0)) * side, cv.ink, cv.a(0.12))
    wave = [T(aw + dd, bb) for dd, bb in zip(d, S(th))]
    cv.over(_stroke_mask(cv, [wave], cv.px(1.7)) * side, cv.ink, cv.a(0.60))

    circles = [(*T(*centres[i]), rn[i]) for i in range(len(ns))]
    cv.over(_circle_mask(cv, circles, cv.px(1.1)) * cv.calm, cv.ink, cv.a(0.40))
    arms = [[T(*centres[i]), T(*centres[i + 1])] for i in range(len(ns))]
    cv.over(_stroke_mask(cv, arms, cv.px(1.4), cap=cairo.LINE_CAP_ROUND) * cv.calm, cv.ink, cv.a(0.80))
    joints = [(*T(*p), 2.0 * u) for p in centres[:-1]]
    cv.over(_circle_mask(cv, joints) * cv.calm, cv.ink, cv.a(0.80))
    tip = centres[-1]
    cv.over(_stroke_mask(cv, [[T(*tip), T(aw, tip[1])]], cv.px(1.0), dash=[6 * u, 5 * u]) * cv.calm,
            cv.ink, cv.a(0.40))
    cv.over(_circle_mask(cv, [(*T(*tip), 3.2 * u), (*T(aw, tip[1]), 3.2 * u)]) * cv.calm, cv.ink, cv.a(0.90))

    mc, _ = mark_cov(cv, M[0], M[1], m, "ring")
    cv.solid(mc, cv.mark)


_MANDEL_N = 200                                  # iterations: enough at 0.26 s per unit of c


def _mandel_known(c):
    """Inside the main cardioid or the period-2 bulb, known without iterating."""
    x, y = c.real.astype(np.float64), c.imag.astype(np.float64)
    q = (x - 0.25) ** 2 + y * y
    return (q * (q + (x - 0.25)) <= 0.25 * y * y) | ((x + 1) ** 2 + y * y <= 1 / 16)


def _mandel_de(c):
    """For each c (complex128): the distance estimate 0.5 |z| ln|z| / |dz/dc| where
    z escapes past 1000 within _MANDEL_N iterations, and -1 where it never does."""
    de = np.full(c.size, -1.0)
    ids = np.nonzero(~_mandel_known(c))[0]
    cc = c[ids]
    z, dz = cc.copy(), np.ones_like(cc)
    for _ in range(_MANDEL_N):
        az = np.abs(z)
        esc = az > 1e3
        if esc.any():
            de[ids[esc]] = 0.5 * az[esc] * np.log(az[esc]) / np.maximum(np.abs(dz[esc]), 1e-300)
            keep = ~esc
            ids, z, dz, cc = ids[keep], z[keep], dz[keep], cc[keep]
        if ids.size == 0:
            break
        dz = 2 * z * dz + 1
        z = z * z + cc
    return de


# ---- 7.45 escape: the Mandelbrot set's lemniscates -------------------------
def d_escape(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    m = 0.20 * s
    C = (0.60 * W, cv.F[1]) if portrait else (cv.F[0] + 0.08 * s, cv.F[1])
    gold_field(cv, C)
    U = (RO / 100) * m / 0.33                    # px per unit of c: the mark's outer radius is 0.33
    c0 = -0.20                                   # the mark's ring centre, inside the main cardioid
    cre = (c0 + (cv.x.astype(np.float64) - C[0]) / U) + 0 * cv.y
    cim = -(cv.y.astype(np.float64) - C[1]) / U + 0 * cv.x
    cf = (cre + 1j * cim).astype(np.complex64).ravel()
    N = cf.size
    K = 12                                       # lemniscates L_1 .. L_K, |z_k(c)| = 2
    ids = np.arange(N)                           # the pixels still inside L_k, only those iterated
    cc, z, dz = cf, cf.copy(), np.ones_like(cf)
    d_line = np.full(N, np.inf, np.float32)      # distance to the nearest lemniscate, units of c
    gap = np.full(N, np.inf, np.float32)         # distance between the two either side of it
    prev = np.full(N, np.inf, np.float32)        # distance in to L_(k-1), for those still inside
    for k in range(1, K + 1):
        az = np.abs(z)
        adz = np.maximum(np.abs(dz), 1e-12)
        out = az > 2
        dout = (az[out] - 2) / adz[out]          # first order: (|z_k| - 2) / |dz_k/dc|
        d_line[ids[out]] = np.minimum(dout, prev[out])
        gap[ids[out]] = dout + prev[out]
        keep = ~out
        ids, cc, z, dz, az, adz, prev = ids[keep], cc[keep], z[keep], dz[keep], az[keep], adz[keep], prev[keep]
        din = ((2 - az) / adz).astype(np.float32)
        if k == K:
            d_line[ids] = din
            gap[ids] = prev - din
        prev = din
        dz = 2 * z * dz + 1
        z = z * z + cc
    dpx = (d_line * U).reshape(H, W)
    gpx = (gap * U).reshape(H, W)
    w = cv.px(1.1)
    cov = np.clip(0.5 + w / 2 - dpx, 0, 1) * smoothstep(2.0, 16.0, gpx)
    r = np.sqrt((cv.x - C[0]) ** 2 + (cv.y - C[1]) ** 2)
    fade = (1 - 0.70 * smoothstep(0.40 * s, 1.30 * s, r)) * cv.calm
    cv.over(cov * fade, cv.ink, cv.a(0.32))

    # the set's own edge: a line lying just outside it, where the distance estimate
    # 0.5 |z| ln|z| / |dz/dc| (bail-out 1000, 200 iterations) is 0 to 1.2 u; where the
    # boundary crosses a pixel, the line covers only the share of it, from a 4 x 4 grid
    # of samples, that is outside the set. Kept only near what never escapes, so the
    # bulbs are outlined and the dust of filaments between them is not
    flat = ids
    de = np.full(flat.size, np.inf)
    sub = ~_mandel_known(cc)                     # the cardioid and the 2-bulb need no iterating
    ids = np.nonzero(sub)[0]
    zc, zz, zd = (v[sub].astype(np.complex128) for v in (cc, z, dz))
    for _ in range(K, _MANDEL_N):
        az = np.abs(zz)
        esc = az > 1e3
        if esc.any():
            de[ids[esc]] = 0.5 * az[esc] * np.log(az[esc]) / np.maximum(np.abs(zd[esc]), 1e-300)
            keep = ~esc
            ids, zz, zd, zc = ids[keep], zz[keep], zd[keep], zc[keep]
        if ids.size == 0:
            break
        zd = 2 * zz * zd + 1
        zz = zz * zz + zc
    we = cv.px(1.2)
    t = np.full(H * W, np.inf, np.float32)       # px from the set, at each pixel's centre
    t[flat] = de * U
    inside = np.zeros(H * W, bool)
    inside[flat[np.isinf(de)]] = True
    t, inside = t.reshape(H, W), inside.reshape(H, W)
    rows, cols = np.nonzero(inside)
    edge = np.zeros((H, W), np.float32)
    if rows.size:
        rad = int(math.ceil(we + 2))
        y0, y1 = max(0, rows.min() - rad - 1), min(H, rows.max() + rad + 2)
        x0, x1 = max(0, cols.min() - rad - 1), min(W, cols.max() + rad + 2)
        ins = inside[y0:y1, x0:x1]
        tb = np.where(ins, 0.0, t[y0:y1, x0:x1])
        h_, w_ = ins.shape
        # the share of each pixel the boundary crosses that lies outside the set
        pad = np.pad(ins, 1, mode="edge")
        mix_ = np.zeros_like(ins)
        for oy_ in (-1, 0, 1):
            for ox_ in (-1, 0, 1):
                mix_ |= pad[1 + oy_:1 + oy_ + h_, 1 + ox_:1 + ox_ + w_] != ins
        outside = (~ins).astype(np.float32)
        by, bx = np.nonzero(mix_)
        g = (np.arange(4) + 0.5) / 4 - 0.5
        oy, ox = (v.ravel() for v in np.meshgrid(g, g, indexing="ij"))
        px_ = (bx[:, None] + x0 + 0.5 + ox[None, :]).ravel()
        py_ = (by[:, None] + y0 + 0.5 + oy[None, :]).ravel()
        dsub = _mandel_de((c0 + (px_ - C[0]) / U) - 1j * ((py_ - C[1]) / U))
        outside[by, bx] = (dsub >= 0).reshape(-1, 16).mean(axis=1)
        cover = np.clip(0.5 + we / 2 - np.abs(tb - we / 2), 0, 1) * outside
        # px to the nearest pixel that never escapes
        nd = np.where(ins, 0.0, np.inf).astype(np.float32)
        for oy_ in range(-rad, rad + 1):
            for ox_ in range(-rad, rad + 1):
                dd = math.hypot(ox_, oy_)
                if dd <= rad and (ox_ or oy_):
                    src_ = ins[max(0, -oy_):h_ - max(0, oy_), max(0, -ox_):w_ - max(0, ox_)]
                    dst = nd[max(0, oy_):h_ + min(0, oy_), max(0, ox_):w_ + min(0, ox_)]
                    np.minimum(dst, np.where(src_, np.float32(dd), np.float32(np.inf)), out=dst)
        edge[y0:y1, x0:x1] = cover * np.clip(we + 2.0 - nd, 0, 1)
    cv.over(edge * fade, cv.ink, cv.a(0.60))
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 7.46 voronoi: Fortune's sweep, building a Voronoi diagram --------------
_VOR = None


def _delaunay(pts):
    """Bowyer-Watson. pts: list of (x, y). Returns triangles as index triples."""
    big = 1e3
    P_ = list(pts) + [(-big, -big), (big, -big), (0.0, big)]
    n = len(pts)

    def circ(t):
        (ax, ay), (bx, by), (cx_, cy_) = P_[t[0]], P_[t[1]], P_[t[2]]
        dd = 2 * (ax * (by - cy_) + bx * (cy_ - ay) + cx_ * (ay - by))
        ux = ((ax * ax + ay * ay) * (by - cy_) + (bx * bx + by * by) * (cy_ - ay) + (cx_ * cx_ + cy_ * cy_) * (ay - by)) / dd
        uy = ((ax * ax + ay * ay) * (cx_ - bx) + (bx * bx + by * by) * (ax - cx_) + (cx_ * cx_ + cy_ * cy_) * (bx - ax)) / dd
        return ux, uy, (ax - ux) ** 2 + (ay - uy) ** 2

    tris = {(n, n + 1, n + 2): circ((n, n + 1, n + 2))}
    for i in range(n):
        px_, py_ = P_[i]
        bad = [t for t, (ux, uy, r2) in tris.items() if (px_ - ux) ** 2 + (py_ - uy) ** 2 < r2]
        edges = {}
        for t in bad:
            for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                key = tuple(sorted(e))
                edges[key] = edges.get(key, 0) + 1
            del tris[t]
        for (a, b), cnt in edges.items():
            if cnt == 1:
                t = (a, b, i)
                tris[t] = circ(t)
    return [(t, cc) for t, cc in tris.items() if max(t) < n]


_SWEEP = 0.30                                    # the sweep line, design units ahead of the mark
_VSEED = 835                                     # the noise seeds: sites, and the order they are taken in


def _voronoi_sites():
    """Sites in design units (s = 1) about the mark's ring centre, in the sweep's
    frame (a along it, b across), the mark's own centre first: candidates on a
    jittered grid taken in noise order and kept when at least 0.10 + 0.09 r from
    every site kept, with r from 0.25 to 0.60 behind the sweep line and to 0.80
    ahead of it, and none just ahead of the mark, so its own arc reaches the beach line."""
    global _VOR
    if _VOR is not None:
        return _VOR
    g = 0.025
    ix, iy = np.meshgrid(np.arange(-33, 34), np.arange(-33, 34))
    ix, iy = ix.ravel().astype(np.int32), iy.ravel().astype(np.int32)
    h = _hash(ix, iy, _VSEED)
    jx = (h & np.uint32(0xFFFF)).astype(np.float64) / 65535.0
    jy = (h >> np.uint32(16)).astype(np.float64) / 65535.0
    ca, cb = (ix + jx) * g, (iy + jy) * g
    order = np.argsort(_hash(ix, iy, _VSEED + 1), kind="stable")
    acc = np.zeros((1, 2))
    for j in order:
        x, y = ca[j], cb[j]
        r = math.hypot(x, y)
        if r < 0.25 or r > (0.60 if x < _SWEEP else 0.80):
            continue
        if 0 < x < _SWEEP + 0.04 and abs(y) < 0.24:   # the mark's own arc stays on the beach line
            continue
        need = 0.10 + 0.09 * r
        if np.min((acc[:, 0] - x) ** 2 + (acc[:, 1] - y) ** 2) >= need * need:
            acc = np.vstack([acc, [[x, y]]])
    pts = [tuple(p) for p in acc]
    _VOR = (pts, _delaunay(pts))
    return _VOR


def _behind(p, q, s_, L):
    """The part (t0, t1) of the segment p + t (q - p), t in 0..1, that the beach line
    has passed: closer to site s_ than to the sweep line a = L. None if no part."""
    da, db = q[0] - p[0], q[1] - p[1]
    k = L - s_[0]
    c2 = -db * db
    c1 = -2 * k * da - 2 * (p[1] - s_[1]) * db
    c0 = k * (L + s_[0] - 2 * p[0]) - (p[1] - s_[1]) ** 2
    if abs(c2) < 1e-15:
        if abs(c1) < 1e-15:
            return (0.0, 1.0) if c0 >= 0 else None
        t = -c0 / c1
        lo, hi = (t, 1.0) if c1 > 0 else (0.0, t)
    else:
        disc = c1 * c1 - 4 * c2 * c0
        if disc < 0:
            return None
        r1, r2 = (-c1 + math.sqrt(disc)) / (2 * c2), (-c1 - math.sqrt(disc)) / (2 * c2)
        lo, hi = min(r1, r2), max(r1, r2)
    lo, hi = max(lo, 0.0), min(hi, 1.0)
    return (lo, hi) if hi > lo else None


def d_voronoi(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    M, m = cv.F, 0.20 * s
    gold_field(cv, M)
    L = _SWEEP
    pts, tris = _voronoi_sites()

    def P(a, b):                                 # the sweep's frame to px: it moves right, or up
        return (M[0] + b * s, M[1] - a * s) if portrait else (M[0] + a * s, M[1] + b * s)

    swept = [p[0] < L for p in pts]
    r = cv.dist(*M)
    fade = (1 - smoothstep(0.20 * s, 0.58 * s, r)) * cv.calm
    ahead = (1 - smoothstep(0.40 * s, 0.85 * s, r)) * cv.calm

    # the diagram so far: each Voronoi edge between two swept sites, as far as the
    # beach line has traced it
    adj = {}
    for t, cc in tris:
        for e, o in (((t[0], t[1]), t[2]), ((t[1], t[2]), t[0]), ((t[2], t[0]), t[1])):
            adj.setdefault(tuple(sorted(e)), []).append((cc, o))
    edges = []
    for (i, j), lst in adj.items():
        if not (swept[i] and swept[j]):
            continue
        p0 = lst[0][0][:2]
        if len(lst) == 2:
            q0 = lst[1][0][:2]
        else:                                    # on the hull: a ray, away from the third site
            na, nb = -(pts[j][1] - pts[i][1]), pts[j][0] - pts[i][0]
            o = pts[lst[0][1]]
            mid = ((pts[i][0] + pts[j][0]) / 2, (pts[i][1] + pts[j][1]) / 2)
            if na * (mid[0] - o[0]) + nb * (mid[1] - o[1]) < 0:
                na, nb = -na, -nb
            n_ = math.hypot(na, nb)
            q0 = (p0[0] + 3 * na / n_, p0[1] + 3 * nb / n_)
        part = _behind(p0, q0, pts[i], L)
        if part:
            (t0, t1) = part
            edges.append([P(p0[0] + t * (q0[0] - p0[0]), p0[1] + t * (q0[1] - p0[1])) for t in (t0, t1)])
    cv.over(_stroke_mask(cv, edges, cv.px(1.2)) * fade, cv.ink, cv.a(0.40))

    # the beach line: for each b, the furthest of the parabolas, each the points as
    # far from a swept site as from the sweep line
    sa = np.array([p[0] for p, w in zip(pts, swept) if w])
    sb = np.array([p[1] for p, w in zip(pts, swept) if w])
    bs = np.arange(-1.0, 1.0, 0.4 / s)
    ab = ((L + sa[None, :]) / 2 - (bs[:, None] - sb[None, :]) ** 2 / (2 * (L - sa[None, :]))).max(axis=1)
    cv.over(_stroke_mask(cv, [[P(a_, b_) for a_, b_ in zip(ab, bs)]], cv.px(1.4)) * fade,
            cv.ink, cv.a(0.60))

    # the sweep line itself, across the whole canvas
    across = np.abs(cv.x - M[0]) if portrait else np.abs(cv.y - M[1])
    sfade = (1 - 0.70 * smoothstep(0.30 * s, 1.00 * s, across)) * cv.calm
    cv.over(_stroke_mask(cv, [[P(L, -3.0), P(L, 3.0)]], cv.px(1.0)) * sfade, cv.ink, cv.a(0.35))

    # a circle event still to come: the empty circle through three swept sites, its far
    # side ahead of the sweep line; its centre is the Voronoi vertex the three arcs will meet at
    cands = []
    for t, (ua, ub, r2) in tris:
        rr = math.sqrt(r2)
        if 0 in t or not all(swept[i] for i in t) or ua + rr < L + 0.03 or not 0.07 < rr < 0.20:
            continue
        if math.hypot(ua, ub) - rr < 0.16 or abs(ub) + rr > 0.42:
            continue
        cands.append((ua + rr, ua, ub, rr))
    if cands:
        _, ua, ub, rr = min(cands)
        cv.over(_circle_mask(cv, [(*P(ua, ub), rr * s)], cv.px(1.0), dash=[2.5 * u, 4 * u]) * fade,
                cv.ink, cv.a(0.45))
        cv.over(_circle_mask(cv, [(*P(ua, ub), 4.0 * u)], cv.px(1.2)) * fade, cv.ink, cv.a(0.70))
        cv.over(_circle_mask(cv, [(*P(ua + rr, ub), 2.6 * u)]) * fade, cv.ink, cv.a(0.80))

    # the sites: swept ones as dots, those still ahead of the sweep as rings
    cv.over(_circle_mask(cv, [(*P(*p), 2.2 * u) for p, w in zip(pts[1:], swept[1:]) if w]) * fade,
            cv.ink, cv.a(0.75))
    cv.over(_circle_mask(cv, [(*P(*p), 3.0 * u) for p, w in zip(pts, swept) if not w], cv.px(1.1)) * ahead,
            cv.ink, cv.a(0.55))

    mc, _ = mark_cov(cv, M[0], M[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- logic ----


# Logic: 47-gates, 48-karnaugh, 49-automaton. Executed inside make_wallpapers'
# namespace (numpy as np, math, cairo and every helper are already there).


# ---- 47 gates: a full adder, evaluating 1 + 0 + 1 ---------------------------
def _gate_or(cr, x, y, q, xor=False):
    """An OR (or XOR) body, distinctive shape: back at x, centre line y, 4q tall,
    5q long. The back is the quadratic (0, 2) (1.2, 0) (0, -2), in q."""
    cr.move_to(x, y - 2 * q)
    cr.curve_to(x + 2.5 * q, y - 2 * q, x + 4.2 * q, y - 1.2 * q, x + 5 * q, y)
    cr.curve_to(x + 4.2 * q, y + 1.2 * q, x + 2.5 * q, y + 2 * q, x, y + 2 * q)
    cr.curve_to(x + 0.8 * q, y + 2 / 3 * q, x + 0.8 * q, y - 2 / 3 * q, x, y - 2 * q)
    cr.close_path()
    if xor:                                      # the second back, 0.6 q behind the first
        b = x - 0.6 * q
        cr.move_to(b, y + 2 * q)
        cr.curve_to(b + 0.8 * q, y + 2 / 3 * q, b + 0.8 * q, y - 2 / 3 * q, b, y - 2 * q)


def _gate_and(cr, x, y, q):
    """An AND body: flat back at x, 3q straight, then a half circle of radius 2q."""
    cr.move_to(x, y - 2 * q)
    cr.line_to(x + 3 * q, y - 2 * q)
    cr.arc(x + 3 * q, y, 2 * q, -math.pi / 2, math.pi / 2)
    cr.line_to(x, y + 2 * q)
    cr.close_path()


# Gates as (kind, back x, centre y) in q, and nets as (live, [polylines], [junctions]).
# A = 1, B = 0, Cin = 1: P = A xor B = 1, S = P xor Cin = 0, P.Cin = 1, A.B = 0, Cout = 1.
_GATES = [("xor", -12, -6), ("xor", 0, -4), ("and", 0, 3), ("and", 0, 9), ("or", 10, 6)]
_EDGE = 1e4                                       # "to the edge of the canvas", in q
_NETS = [
    (True, [[(-_EDGE, -7), (-12.15, -7)], [(-16, -7), (-16, 8), (0, 8)]], [(-16, -7)]),            # A
    (False, [[(-_EDGE, -5), (-12.15, -5)], [(-18, -5), (-18, 10), (0, 10)]], [(-18, -5)]),         # B
    (True, [[(-_EDGE, 0), (-4, 0)], [(-0.15, -3), (-4, -3), (-4, 4), (0, 4)]], [(-4, 0)]),         # Cin
    (True, [[(-7, -6), (-2, -6), (-2, 2), (0, 2)], [(-2, -5), (-0.15, -5)]], [(-2, -5)]),          # P
    (False, [[(5, -4), (_EDGE, -4)]], []),                                                         # S
    (True, [[(5, 3), (7.5, 3), (7.5, 5), (10.45, 5)]], []),                                        # P.Cin
    (False, [[(5, 9), (7.5, 9), (7.5, 7), (10.45, 7)]], []),                                       # A.B
    (True, [[(15, 6), (_EDGE, 6)]], []),                                                           # Cout
]


def d_gates(cv):
    W, H, s = cv.W, cv.H, cv.s
    portrait = cv.shape == "portrait"
    C, m = (0.5 * W, (0.32 if portrait else 0.28) * H), 0.15 * s
    gold_field(cv, C)
    q = 0.86 * W / 38 if portrait else 0.019 * s  # the schematic's grid
    # the gates (x -12.6..15) centred under the mark; the span's middle (y 1.5) at 0.65 H, 0.62 H in portrait
    ox, oy = 0.5 * W - 1.2 * q, (0.62 if portrait else 0.65) * H - 1.5 * q

    def P(x, y):
        return ox + x * q, oy + y * q

    def gates(cr):
        cr.set_line_width(cv.px(1.6))
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        for kind, x, y in _GATES:
            if kind == "and":
                _gate_and(cr, *P(x, y), q)
            else:
                _gate_or(cr, *P(x, y), q, kind == "xor")
        cr.stroke()

    def nets(live):
        def draw(cr):
            cr.set_line_width(cv.px(1.5 if live else 1.2))
            cr.set_line_join(cairo.LINE_JOIN_MITER)
            for on, lines, dots in _NETS:
                if on != live:
                    continue
                for line in lines:
                    cr.move_to(*P(*line[0]))
                    for pt in line[1:]:
                        cr.line_to(*P(*pt))
                cr.stroke()
                for pt in dots:
                    cr.arc(*P(*pt), max(0.20 * q, 2.5), 0, 2 * math.pi)
                    cr.fill()
        return draw

    cov = np.maximum(cv.mask(gates) * cv.a(0.70), cv.mask(nets(True)) * cv.a(0.80))
    cov = np.maximum(cov, cv.mask(nets(False)) * cv.a(0.34))
    side = 1 - 0.65 * smoothstep(0.50 * s, 1.50 * s, np.abs(cv.x - 0.5 * W))
    cv.over(cov * side * cv.calm, cv.ink)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 48 karnaugh: F = B'D' + AD + CD, the mark in a cell that is 0 ----------
# Columns AB and rows CD in Gray code order: 00, 01, 11, 10.
_ONES = [(0, 0), (0, 3), (3, 0), (3, 3), (1, 2), (1, 3), (2, 0), (2, 1), (2, 2), (2, 3)]   # (row, col)
_LOOPS = [  # (col0, row0, col1, row1, inset), in cells; a loop past the border wraps round
    (-1, -1, 1, 1, 0.12), (3, -1, 5, 1, 0.12), (-1, 3, 1, 5, 0.12), (3, 3, 5, 5, 0.12),   # B'D', the corners
    (0, 2, 4, 3, 0.12),                                                                    # CD, row 11
    (2, 1, 4, 3, 0.22),                                                                    # AD
]
_BARS = [("top", 2, 4), ("bottom", 1, 3), ("left", 2, 4), ("right", 1, 3)]   # A, B, C, D: where each is 1


def d_karnaugh(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    c = 0.165 * s
    M = (0.5 * W, (0.42 if cv.shape == "portrait" else 0.53) * H)
    x0, y0 = M[0] - 2 * c, M[1] - 2 * c
    C, m = (x0 + 1.5 * c, y0 + 1.5 * c), 0.13 * s   # the mark is the value of cell AB 01, CD 01
    gold_field(cv, C)

    def grid(cr):                                # the four round the mark's cell open up near it
        cr.set_line_width(cv.px(1.1))
        for i in (1, 2, 3):
            cr.move_to(x0 + i * c, y0)
            cr.line_to(x0 + i * c, y0 + 4 * c)
            cr.move_to(x0, y0 + i * c)
            cr.line_to(x0 + 4 * c, y0 + i * c)
        cr.stroke()

    def border(cr):
        cr.set_line_width(cv.px(1.5))
        cr.rectangle(x0, y0, 4 * c, 4 * c)
        cr.stroke()
        off, tick = 0.28 * c, 0.10 * c
        cr.set_line_width(cv.px(1.3))
        for side, a, b in _BARS:                 # Karnaugh's own notation: a bar where the variable is 1
            if side in ("top", "bottom"):
                y = y0 - off if side == "top" else y0 + 4 * c + off
                t = tick if side == "top" else -tick
                cr.move_to(x0 + a * c + 0.06 * c, y + t)
                cr.line_to(x0 + a * c + 0.06 * c, y)
                cr.line_to(x0 + b * c - 0.06 * c, y)
                cr.line_to(x0 + b * c - 0.06 * c, y + t)
            else:
                x = x0 - off if side == "left" else x0 + 4 * c + off
                t = tick if side == "left" else -tick
                cr.move_to(x + t, y0 + a * c + 0.06 * c)
                cr.line_to(x, y0 + a * c + 0.06 * c)
                cr.line_to(x, y0 + b * c - 0.06 * c)
                cr.line_to(x + t, y0 + b * c - 0.06 * c)
        cr.stroke()

    def loops(cr):
        cr.rectangle(x0, y0, 4 * c, 4 * c)
        cr.clip()
        cr.set_line_width(cv.px(1.6))
        for a0, b0, a1, b1, k in _LOOPS:
            xa, ya, xb, yb = x0 + (a0 + k) * c, y0 + (b0 + k) * c, x0 + (a1 - k) * c, y0 + (b1 - k) * c
            r = 0.26 * c
            cr.new_sub_path()
            cr.arc(xb - r, ya + r, r, -math.pi / 2, 0)
            cr.arc(xb - r, yb - r, r, 0, math.pi / 2)
            cr.arc(xa + r, yb - r, r, math.pi / 2, math.pi)
            cr.arc(xa + r, ya + r, r, math.pi, 1.5 * math.pi)
            cr.close_path()
        cr.stroke()

    def ones(cr):
        for row, col in _ONES:
            cr.arc(x0 + (col + 0.5) * c, y0 + (row + 0.5) * c, 5.0 * u, 0, 2 * math.pi)
            cr.fill()

    near = smoothstep(0.64 * m, 1.00 * m, cv.dist(*C))
    cov = np.maximum(cv.mask(grid) * near * cv.a(0.22), cv.mask(border) * cv.a(0.55))
    cov = np.maximum(cov, cv.mask(loops) * cv.a(0.65))
    cov = np.maximum(cov, cv.mask(ones) * cv.a(0.85))
    cv.over(cov * cv.calm, cv.ink)
    mc, _ = mark_cov(cv, C[0], C[1], m)
    cv.solid(mc, cv.mark)


# ---- 49 automaton: Rule 30 from one cell -------------------------------------
def rule(n, steps):
    """The elementary cellular automaton n from a single live cell: steps rows
    of 2 steps + 1 cells, the seed in the middle of the first."""
    w = 2 * steps + 3
    row = np.zeros(w, np.uint8)
    row[w // 2] = 1
    out = [row]
    for _ in range(steps - 1):
        idx = (np.roll(row, 1) << 2) | (row << 1) | np.roll(row, -1)
        row = ((n >> idx) & 1).astype(np.uint8)
        out.append(row)
    return np.array(out)[:, 1:-1]                # (steps, 2 steps + 1)


def d_automaton(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    m = 0.17 * s
    portrait = cv.shape == "portrait"
    # ring centre; the mouth faces the way time runs. On an ultrawide the mark and the
    # figure together are centred, more or less
    C = ({"portrait": 0.30 * W, "wide": 0.36 * W}.get(cv.shape, 0.5 * W - 0.30 * s), cv.F[1])
    gold_field(cv, C)
    p = max(4, int(round(8 * u)))                 # whole pixels: every cell the same cell
    gap = max(1, int(round(0.22 * p)))
    sq = p - gap
    x0 = math.ceil(C[0] + (RO / 100 * math.cos(THETA) + 0.12) * m)   # the seed's left edge
    y0 = math.floor(C[1]) - p // 2                # the seed's top edge: the seed row on the axis
    # the figure fades out on an arc of radius R round the seed, inside the margins; in
    # portrait the screen is too narrow for that, so it runs off the right edge, fading
    R = min(math.sqrt(2) * (C[1] - 0.06 * s), math.sqrt(2) * (H - 0.06 * s - C[1]),
            1.15 * (W - x0) if portrait else W - 0.06 * s - x0)
    G = int(math.ceil(R / p))                     # generations
    cells = rule(30, G)                           # (G, 2 G + 1), the seed at column G
    k = np.floor((cv.x - x0) / p).astype(np.int32)    # generation: time runs to the right
    r = np.floor((cv.y - y0) / p).astype(np.int32)    # row from the seed's
    inside = (k >= 0) & (k < G) & (np.abs(r) <= G)
    # turned a quarter turn, not mirrored: column j of Rule 30 is row -(j - G), so l is below
    live = cells[np.clip(k, 0, G - 1), np.clip(G - r, 0, 2 * G)] * inside
    fx = cv.x - x0 - k * p                        # pixel centre within its cell, 0..p
    fy = cv.y - y0 - r * p
    lo, hi = gap // 2, gap // 2 + sq              # whole pixels: sq lit, gap dark
    box = np.clip(np.minimum(fx - lo, hi - fx) + 0.5, 0, 1) * np.clip(np.minimum(fy - lo, hi - fy) + 0.5, 0, 1)
    rs = p * np.sqrt(k * k + r * r).astype(np.float32)   # from the seed's centre to the cell's
    fall = cv.a(0.36) * (1 - smoothstep(0.45 * R, R, rs))
    cv.over(box * live * fall * cv.calm, cv.ink)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- colour ----


# Colorimetry: the CIE 1931 chromaticity diagram in line (50), the CIE 1976 UCS
# diagram as light (51), and the CIE 1931 colour-matching functions (52).
# Executed inside make_wallpapers' namespace.

# The spectral locus of the CIE 1931 2-degree observer: (nm, x, y), the CIE's
# own chromaticity coordinates, every 5 nm (10 nm past 670, where it barely moves).
LOCUS = [
    (380, 0.1741, 0.0050), (385, 0.1740, 0.0050), (390, 0.1738, 0.0049), (395, 0.1736, 0.0049),
    (400, 0.1733, 0.0048), (405, 0.1730, 0.0048), (410, 0.1726, 0.0048), (415, 0.1721, 0.0048),
    (420, 0.1714, 0.0051), (425, 0.1703, 0.0058), (430, 0.1689, 0.0069), (435, 0.1669, 0.0086),
    (440, 0.1644, 0.0109), (445, 0.1611, 0.0138), (450, 0.1566, 0.0177), (455, 0.1510, 0.0227),
    (460, 0.1440, 0.0297), (465, 0.1355, 0.0399), (470, 0.1241, 0.0578), (475, 0.1096, 0.0868),
    (480, 0.0913, 0.1327), (485, 0.0687, 0.2007), (490, 0.0454, 0.2950), (495, 0.0235, 0.4127),
    (500, 0.0082, 0.5384), (505, 0.0039, 0.6548), (510, 0.0139, 0.7502), (515, 0.0389, 0.8120),
    (520, 0.0743, 0.8338), (525, 0.1142, 0.8262), (530, 0.1547, 0.8059), (535, 0.1929, 0.7816),
    (540, 0.2296, 0.7543), (545, 0.2658, 0.7243), (550, 0.3016, 0.6923), (555, 0.3373, 0.6589),
    (560, 0.3731, 0.6245), (565, 0.4087, 0.5896), (570, 0.4441, 0.5547), (575, 0.4788, 0.5202),
    (580, 0.5125, 0.4866), (585, 0.5448, 0.4544), (590, 0.5752, 0.4242), (595, 0.6029, 0.3965),
    (600, 0.6270, 0.3725), (605, 0.6482, 0.3514), (610, 0.6658, 0.3340), (615, 0.6801, 0.3197),
    (620, 0.6915, 0.3083), (625, 0.7006, 0.2993), (630, 0.7079, 0.2920), (635, 0.7140, 0.2859),
    (640, 0.7190, 0.2809), (645, 0.7230, 0.2770), (650, 0.7260, 0.2740), (655, 0.7283, 0.2717),
    (660, 0.7300, 0.2700), (665, 0.7311, 0.2689), (670, 0.7320, 0.2680), (680, 0.7334, 0.2666),
    (690, 0.7344, 0.2656), (700, 0.7347, 0.2653),
]
D65_XY = (0.3127, 0.3290)
GAMUTS = [   # primaries R, G, B: sRGB / Rec. 709, Display P3
    ((0.640, 0.330), (0.300, 0.600), (0.150, 0.060)),
    ((0.680, 0.320), (0.265, 0.690), (0.150, 0.060)),
]


def _catmull(pts, n=8):
    """A Catmull-Rom spline through pts (N x d), n steps per span."""
    P = np.asarray(pts, np.float64)
    P = np.vstack([P[:1], P, P[-1:]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                          + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2:-1])
    return np.vstack(out)


def _locus():
    """The spectral locus, densified: columns nm, x, y."""
    return _catmull(LOCUS, 8)


def planck_xy(T):
    """The Planckian locus, 1667 K to 25000 K: Kim et al.'s cubic fits."""
    T = np.asarray(T, np.float64)
    x = np.where(T <= 4000, -0.2661239e9 / T ** 3 - 0.2343589e6 / T ** 2 + 0.8776956e3 / T + 0.179910,
                 -3.0258469e9 / T ** 3 + 2.1070379e6 / T ** 2 + 0.2226347e3 / T + 0.240390)
    y = np.where(T <= 2222, -1.1063814 * x ** 3 - 1.34811020 * x ** 2 + 2.18555832 * x - 0.20219683,
                 np.where(T <= 4000, -0.9549476 * x ** 3 - 1.37418593 * x ** 2 + 2.09137015 * x - 0.16748867,
                          3.0817580 * x ** 3 - 5.87338670 * x ** 2 + 3.75112997 * x - 0.37001483))
    return x, y


def _xy_uv(x, y):
    d = -2 * x + 12 * y + 3
    return 4 * x / d, 6 * y / d


def _uv_xy(u, v):
    d = 2 * u - 8 * v + 4
    return 3 * u / d, 2 * v / d


def _plot_lines(cv, L, pts, width, alpha, dash=None, cap=cairo.LINE_CAP_BUTT, close=False, colour=None):
    cr = L.cr
    cr.set_line_width(cv.px(width))
    cr.set_line_cap(cap)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_dash([d * cv.u for d in dash] if dash else [])
    L.source(colour or cv.ink, cv.a(alpha))
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)
    if close:
        cr.close_path()
    cr.stroke()


def _crosses(cv, pts, arm, strength):
    """Registration crosses (+) at pts, in the collection's dot colour."""
    def draw(cr):
        cr.set_line_width(cv.px(1.0))
        for x, y in pts:
            cr.move_to(x - arm, y)
            cr.line_to(x + arm, y)
            cr.move_to(x, y - arm)
            cr.line_to(x, y + arm)
        cr.stroke()
    cv.over(cv.mask(draw) * strength, cv.P["dot"], cv.dot_gain)



# ---- 7.50 the CIE 1931 chromaticity diagram, in line -----------------------
def _locus_frame(cv):
    """Scale k (px per unit of x and y) and origin of the 50 diagram."""
    W, H = cv.W, cv.H
    if cv.shape == "portrait":
        k = min(0.84 * W / 0.86, 0.60 * H / 0.94)
        cy = 0.46 * H
    else:
        k = min(0.74 * H, 0.85 * W)
        cy = 0.53 * H
    ox = W / 2 - 0.38 * k                # the figure, x -0.04 to 0.80, centred across
    oy = cy + 0.43 * k                   # and y -0.04 to 0.90 centred on cy
    return k, ox, oy


def d_locus(cv):
    s, u = cv.s, cv.u
    k, ox, oy = _locus_frame(cv)

    def X(x, y):
        return ox + x * k, oy - y * k

    C = X(0.600, 0.700)                  # the mark, in the imaginary colours past the locus
    m = 0.19 * s
    r = np.sqrt(gold_field(cv, C))
    keep = smoothstep(0.62 * m, 0.90 * m, r) * cv.calm
    # registration crosses at every 0.1 of x and y
    _crosses(cv, [X(i / 10, j / 10) for i in range(1, 9) for j in range(1, 10)], 5 * u, keep)

    L = cv.layer()
    # axes: x 0 to 0.8, y 0 to 0.9, ticks every 0.02 and a long one every 0.1
    _plot_lines(cv, L, [X(0, 0), X(0.8, 0)], 1.2, 0.40)
    _plot_lines(cv, L, [X(0, 0), X(0, 0.9)], 1.2, 0.40)
    for i in range(41):
        big = i % 5 == 0
        ln, al = (12 * u, 0.50) if big else (6 * u, 0.30)
        p = X(i * 0.02, 0)
        _plot_lines(cv, L, [p, (p[0], p[1] + ln)], 1.1, al)
    for i in range(46):
        big = i % 5 == 0
        ln, al = (12 * u, 0.50) if big else (6 * u, 0.30)
        p = X(0, i * 0.02)
        _plot_lines(cv, L, [p, (p[0] - ln, p[1])], 1.1, al)
    # the gamuts: Display P3 dashed, sRGB solid, with its primaries
    _plot_lines(cv, L, [X(*p) for p in GAMUTS[1]], 1.1, 0.36, (12, 7), close=True)
    _plot_lines(cv, L, [X(*p) for p in GAMUTS[0]], 1.2, 0.50, close=True)
    L.source(cv.ink, cv.a(0.60))
    for p in GAMUTS[0]:
        L.cr.arc(*X(*p), 3.0 * u, 0, 2 * math.pi)
        L.cr.fill()
    # the Planckian locus, with its isotherms (normal to it in CIE 1960 uv)
    T = np.geomspace(1667, 25000, 240)
    px_, py_ = planck_xy(T)
    _plot_lines(cv, L, [X(a, b) for a, b in zip(px_, py_)], 1.3, 0.55)
    for t in (2000, 2500, 3000, 4000, 5000, 10000):
        u0, v0 = _xy_uv(*planck_xy(t))
        u1, v1 = _xy_uv(*planck_xy(t * 1.002))
        tu, tv = u1 - u0, v1 - v0
        n = math.hypot(tu, tv)
        nu, nv = -tv / n, tu / n
        a = _uv_xy(u0 - 0.012 * nu, v0 - 0.012 * nv)
        b = _uv_xy(u0 + 0.012 * nu, v0 + 0.012 * nv)
        _plot_lines(cv, L, [X(*a), X(*b)], 1.1, 0.45)
    # the white point, D65, in a gap cut in the Planckian locus
    wp = X(*D65_XY)
    rw = max(5.0 * u, 4.0)
    L.cr.set_operator(cairo.OPERATOR_CLEAR)
    L.cr.arc(*wp, rw + 3.0 * u, 0, 2 * math.pi)
    L.cr.fill()
    L.cr.set_operator(cairo.OPERATOR_OVER)
    L.cr.set_dash([])
    L.cr.set_line_width(cv.px(1.2))
    L.source(cv.ink, cv.a(0.70))
    L.cr.new_sub_path()
    L.cr.arc(*wp, rw, 0, 2 * math.pi)
    L.cr.stroke()
    L.cr.arc(*wp, max(1.6 * u, 1.3), 0, 2 * math.pi)
    L.cr.fill()
    # the spectral locus, the line of purples closing it, and a tick every 10 nm
    loc = _locus()
    _plot_lines(cv, L, [X(x, y) for _, x, y in loc], 1.7, 0.80)
    _plot_lines(cv, L, [X(*LOCUS[-1][1:]), X(*LOCUS[0][1:])], 1.3, 0.45, (10, 6))
    tab = {nm: (x, y) for nm, x, y in LOCUS}
    for nm in range(460, 640, 10):
        x0, y0 = tab[nm - 5]
        x1, y1 = tab[nm + 5]
        tx, ty = (x1 - x0) * k, -(y1 - y0) * k            # the tangent, in pixels
        n = math.hypot(tx, ty)
        nx, ny = ty / n, -tx / n
        p = X(*tab[nm])
        if (p[0] - wp[0]) * nx + (p[1] - wp[1]) * ny < 0:
            nx, ny = -nx, -ny                              # outward, away from the white point
        big = nm % 50 == 0
        ln = (22 if big else 11) * u
        if (p[0] + ln * nx - ox) / k < 0.004:
            nx, ny = -nx, -ny                              # it would cross the y axis: inward instead
        _plot_lines(cv, L, [(p[0] + 3 * u * nx, p[1] + 3 * u * ny), (p[0] + ln * nx, p[1] + ln * ny)],
                    1.2 if big else 1.1, 0.70 if big else 0.50)
    L.put(fade=cv.calm)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 7.51 the CIE 1976 UCS diagram, as light -------------------------------
def _xy_uvp(x, y):
    """CIE 1931 xy to CIE 1976 u'v'."""
    d = -2 * x + 12 * y + 3
    return 4 * x / d, 9 * y / d


def _uvp_xy(u, v):
    d = 6 * u - 16 * v + 12
    return 9 * u / d, 4 * v / d


def _oklab(rgb):
    """Linear sRGB (..., 3), every channel >= 0, to OKLab L, a, b (Ottosson 2020)."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    l_ = np.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m_ = np.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s_ = np.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_)


YELLOW_H = math.radians(110.0)           # the OKLab hue of yellow


def _chroma_rgb(x, y):
    """The colour of chromaticity (x, y) in linear sRGB. Out-of-gamut colours
    are desaturated toward white until they fit (a soft minimum, so no
    creases), then scaled so that the OKLab lightness is a smooth function of
    hue alone: 1 + 0.25 cos(h - 110 deg), brightest at yellow, darkest at
    blue, with no dip toward any primary."""
    y = np.maximum(y, 1e-4)
    X_, Z_ = x / y, (1 - x - y) / y
    R = 3.2406 * X_ - 1.5372 - 0.4986 * Z_
    G = -0.9689 * X_ + 1.8758 + 0.0415 * Z_
    B = 0.0557 * X_ - 0.2040 + 1.0570 * Z_
    rgb = np.stack([R, G, B], -1)
    rgb /= np.maximum(np.sqrt((rgb * rgb).sum(-1, keepdims=True)), 1e-6)
    tau = 0.10
    low = -tau * np.log(np.exp(-rgb / tau).sum(-1, keepdims=True) + 1.0)
    rgb -= low
    Lk, a, b = _oklab(rgb)
    warm = (a * math.cos(YELLOW_H) + b * math.sin(YELLOW_H)) / (np.hypot(a, b) + 0.02 * Lk)
    target = 1.0 + 0.25 * warm
    rgb *= ((target / Lk) ** 3)[..., None]
    return rgb.astype(np.float32)


def d_gamut(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    D = _xy_uvp(*D65_XY)                 # the white point, (0.1978, 0.4683)
    k = 1.20 * s                         # px per unit of u' and v'
    # the figure, u' 0 to 0.623 and v' 0.016 to 0.587: centred across, and on 0.52 H (0.46 H in portrait)
    cy = (0.46 if cv.shape == "portrait" else 0.52) * H
    C = (W / 2 - (0.3117 - D[0]) * k, cy - (D[1] - 0.3013) * k)
    m = 0.15 * s
    ox, oy = C[0] - D[0] * k, C[1] + D[1] * k

    def X(a, b):
        return ox + a * k, oy - b * k

    r = np.sqrt(gold_field(cv, C))
    loc = _locus()
    lu, lv = _xy_uvp(loc[:, 1], loc[:, 2])
    ring = [X(a, b) for a, b in zip(lu, lv)]

    def shape(cr):
        cr.move_to(*ring[0])
        for p in ring[1:]:
            cr.line_to(*p)
        cr.close_path()
        cr.fill()

    inside = cv.mask(shape)
    # excitation purity, in u'v': how far from the white point toward the boundary
    poly = np.vstack([np.stack([lu, lv], 1), np.linspace((lu[-1], lv[-1]), (lu[0], lv[0]), 60)])
    th = np.arctan2(poly[:, 1] - D[1], poly[:, 0] - D[0])
    rad = np.hypot(poly[:, 0] - D[0], poly[:, 1] - D[1])
    order = np.argsort(th)
    us = (cv.x - ox) / k + 0 * cv.y
    vs = (oy - cv.y) / k + 0 * cv.x
    phi = np.arctan2(vs - D[1], us - D[0])
    edge = np.interp(phi, th[order], rad[order], period=2 * math.pi)
    purity = np.clip(np.hypot(us - D[0], vs - D[1]) / edge, 0, 1)
    rgb = _chroma_rgb(*_uvp_xy(us, vs))
    clear = np.clip(0.5 + r - 0.58 * m, 0, 1) * cv.calm       # a clean cut round the mark
    g0 = 0.072
    light = inside * g0 * (0.45 + 0.55 * purity ** 1.6)

    # the locus itself, brighter: the pure colours of the spectrum
    def rim(cr):
        cr.set_line_width(cv.px(1.6))
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.move_to(*ring[0])
        for p in ring[1:]:
            cr.line_to(*p)
        cr.stroke()
    light = (light + cv.mask(rim) * g0) * clear
    cv.img += rgb * light[..., None].astype(np.float32)
    # a tick every 10 nm, standing outward, each in its own wavelength's colour
    L = cv.layer()
    L.cr.set_line_width(cv.px(1.4))
    wp = X(*D)
    for nm, x, y in LOCUS:
        if nm < 460 or nm > 630 or nm % 10:
            continue
        i = [row[0] for row in LOCUS].index(nm)
        a0, b0 = _xy_uvp(*LOCUS[i - 1][1:])
        a1, b1 = _xy_uvp(*LOCUS[i + 1][1:])
        tx, ty = (a1 - a0) * k, -(b1 - b0) * k
        n = math.hypot(tx, ty)
        nx, ny = ty / n, -tx / n
        p = X(*_xy_uvp(x, y))
        if (p[0] - wp[0]) * nx + (p[1] - wp[1]) * ny < 0:
            nx, ny = -nx, -ny
        c = _chroma_rgb(np.array([x]), np.array([y]))[0].astype(np.float64)
        c /= c.max()
        L.cr.set_source_rgba(*(0.40 * c), 0.40)
        ln = (24 if nm % 50 == 0 else 16) * u
        L.cr.move_to(p[0] + 4 * u * nx, p[1] + 4 * u * ny)
        L.cr.line_to(p[0] + ln * nx, p[1] + ln * ny)
        L.cr.stroke()
    L.put(fade=cv.calm)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 7.52 the CIE 1931 standard observer ------------------------------------
def _lobe(nm, mu, s1, s2):
    return np.exp(-0.5 * ((nm - mu) / np.where(nm < mu, s1, s2)) ** 2)


def cmf(nm):
    """The CIE 1931 2-degree colour-matching functions x-bar, y-bar, z-bar:
    Wyman, Sloan and Shirley's (2013) multi-lobe piecewise-Gaussian fit."""
    nm = np.asarray(nm, np.float64)
    xb = 1.056 * _lobe(nm, 599.8, 37.9, 31.0) + 0.362 * _lobe(nm, 442.0, 16.0, 26.7) - 0.065 * _lobe(nm, 501.1, 20.4, 26.2)
    yb = 0.821 * _lobe(nm, 568.8, 46.9, 40.5) + 0.286 * _lobe(nm, 530.9, 16.3, 31.1)
    zb = 1.217 * _lobe(nm, 437.0, 11.8, 36.0) + 0.681 * _lobe(nm, 459.0, 26.0, 13.8)
    return xb, yb, zb


def d_observer(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    if cv.shape == "portrait":
        Wc, Hc = 0.84 * W, 0.70 * W
        base = 0.68 * H
    else:
        Wc, Hc = min(1.15 * s, 0.66 * W), 0.56 * s
        base = 0.78 * H
    x0 = W / 2 - Wc / 2

    def X(nm, v):
        return x0 + (nm - 380) / 400 * Wc, base - v / 2.0 * Hc

    C = X(715, 1.15)                     # the mark, in the empty quarter over the red end
    m = 0.17 * s
    r = np.sqrt(gold_field(cv, C))
    keep = smoothstep(0.62 * m, 0.90 * m, r) * cv.calm
    _crosses(cv, [X(400 + 50 * i, 0.5 * j) for i in range(8) for j in range(1, 5)], 5 * u, keep)

    L = cv.layer()
    _plot_lines(cv, L, [X(380, 0), X(780, 0)], 1.2, 0.40)
    _plot_lines(cv, L, [X(380, 0), X(380, 2.0)], 1.2, 0.40)
    for nm in range(380, 781, 10):
        big = nm % 50 == 0
        p = X(nm, 0)
        _plot_lines(cv, L, [p, (p[0], p[1] + (12 if big else 6) * u)], 1.1, 0.50 if big else 0.30)
    for i in range(21):
        big = i % 5 == 0
        p = X(380, i / 10)
        _plot_lines(cv, L, [p, (p[0] - (12 if big else 6) * u, p[1])], 1.1, 0.50 if big else 0.30)
    nm = np.arange(380, 780.5, 0.5)
    xb, yb, zb = cmf(nm)
    _plot_lines(cv, L, [X(a, b) for a, b in zip(nm, zb)], 1.5, 0.55, (12, 7))
    _plot_lines(cv, L, [X(a, b) for a, b in zip(nm, yb)], 1.5, 0.62)
    _plot_lines(cv, L, [X(a, b) for a, b in zip(nm, xb)], 1.8, 0.85)
    L.put(fade=cv.calm)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- gaming ----


# Gaming: 7.53 board (go), 7.54 polyhedra (dice), 7.55 billiards (pool).
# Executed inside make_wallpapers' namespace: every helper is available.


def _strokes(cv, draw, width, dash=None, cap=cairo.LINE_CAP_BUTT):
    """Coverage of everything draw(cr) adds to the path, stroked once at width
    (design units), so crossings inside one stroke do not build up."""
    def go(cr):
        cr.set_line_width(cv.px(width))
        cr.set_line_cap(cap)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        if dash:
            cr.set_dash([d * cv.u for d in dash])
        draw(cr)
        cr.stroke()
    return cv.mask(go)


class _Ink:
    """The design's line work in the collection's ink, gathered as one
    coverage (the strongest wins where two overlap) and put on once."""

    def __init__(self, cv):
        self.cv = cv
        self.acc = np.zeros((cv.H, cv.W), np.float32)

    def add(self, cov, alpha):
        np.maximum(self.acc, cov * np.float32(self.cv.a(alpha)), out=self.acc)

    def put(self):
        self.cv.over(self.acc * self.cv.calm, self.cv.ink)


def _fills(cv, draw):
    return cv.mask(lambda cr: (draw(cr), cr.fill()))


# ---- 7.53 board: a game of go in play ---------------------------------------
# A position from the opening. (column, row) from the upper left, 0 to 18;
# black moved first and white moved last.
# Upper right: the 3-3 invasion under black's 4-4 point, R17 R16 Q17 P17 P18
# O18, and white connecting at Q18. Upper and lower left: a 4-4 point, the
# knight's approach, the answer a knight's move from the 4-4 point on the
# far side (C14 against F17, C6 against F3), and the approach extending two
# spaces along the edge. Bottom: black crawling on the third line under
# white's wall, white blocking at Q3.
GO_BLACK = [(15, 3), (16, 3), (14, 2), (13, 1), (5, 2), (8, 2), (3, 15), (2, 13),
            (14, 16), (13, 16), (12, 16), (15, 9), (6, 14), (10, 16), (9, 9),
            (16, 7), (6, 11)]
GO_WHITE = [(16, 2), (15, 2), (14, 1), (15, 1), (3, 3), (2, 5), (5, 16), (8, 16),
            (16, 15), (15, 16), (14, 15), (13, 15), (11, 15), (16, 12), (2, 9),
            (10, 14), (9, 12)]
GO_LAST = (9, 12)
GO_STARS = [(c, r) for c in (3, 9, 15) for r in (3, 9, 15)]


def _go_liberties():
    """Every group on the board has a liberty: the position is a legal one."""
    occ = {p: "b" for p in GO_BLACK}
    occ.update({p: "w" for p in GO_WHITE})
    assert len(occ) == len(GO_BLACK) + len(GO_WHITE) and len(GO_BLACK) == len(GO_WHITE)
    for p, c in occ.items():
        seen, todo, libs = {p}, [p], 0
        while todo:
            x, y = todo.pop()
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if not (0 <= q[0] < 19 and 0 <= q[1] < 19) or q in seen:
                    continue
                if q not in occ:
                    libs += 1
                elif occ[q] == c:
                    seen.add(q)
                    todo.append(q)
        assert libs, p


_go_liberties()


def d_board(cv):
    W, H, s = cv.W, cv.H, cv.s
    portrait = cv.shape == "portrait"
    if portrait:
        C, m, gh = (0.5 * W, 0.235 * H), 0.18 * s, 0.80 * s
        B = (0.5 * W, 0.615 * H)
    else:
        C, m, gh = (cv.F[0] - 0.40 * s, cv.F[1]), 0.18 * s, 0.68 * s
        B = (cv.F[0] + 0.21 * s, cv.F[1] + 0.01 * s)
    gold_field(cv, C)
    ink = _Ink(cv)
    # a real board: lines 22.0 mm apart across and 23.7 mm along, so the
    # squares are a little taller than wide; the wood is 424 x 455 mm
    py_ = gh / 18
    px_ = py_ * 22.0 / 23.7
    x0, y0 = B[0] - 9 * px_, B[1] - 9 * py_
    gx = lambda c: x0 + c * px_
    gy = lambda r: y0 + r * py_
    mm = px_ / 22.0
    bw, bh = 424 * mm, 455 * mm
    rs = 0.475 * px_                              # a stone is 20.9 mm across
    stones = [(gx(c), gy(r)) for c, r in GO_BLACK + GO_WHITE]
    hide = _fills(cv, lambda cr: [(cr.new_sub_path(), cr.arc(x, y, rs + 1.5 * cv.u, 0, 2 * math.pi)) for x, y in stones])

    def frame(cr):
        r, x, y = 6 * mm, B[0] - bw / 2, B[1] - bh / 2
        cr.new_sub_path()
        cr.arc(x + bw - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + bw - r, y + bh - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + bh - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
        cr.close_path()
    paper = cv.light                             # on white paper the board's edges are drawn firmer
    ink.add(_strokes(cv, frame, 1.6 if paper else 1.2), 0.30 if paper else 0.20)

    def grid(cr):
        for i in range(19):
            cr.move_to(gx(i), gy(0))
            cr.line_to(gx(i), gy(18))
            cr.move_to(gx(0), gy(i))
            cr.line_to(gx(18), gy(i))
    ink.add(_strokes(cv, grid, 1.1, cap=cairo.LINE_CAP_SQUARE) * (1 - hide), 0.34)
    edge = _strokes(cv, lambda cr: cr.rectangle(gx(0), gy(0), 18 * px_, 18 * py_), 2.4 if paper else 1.8)
    ink.add(edge * (1 - hide), 0.48 if paper else 0.40)
    stars = _fills(cv, lambda cr: [(cr.new_sub_path(), cr.arc(gx(c), gy(r), 2.0 * mm, 0, 2 * math.pi))
                                  for c, r in GO_STARS if (c, r) not in GO_BLACK + GO_WHITE])
    ink.add(stars, 0.70)
    # The stones. On white paper as a game record prints them: black filled,
    # white open. On the dark and the blue fields the ink is the light, so
    # the white stones take the tone and the black ones stay the field's
    # dark inside a heavier outline, so they still weigh more.
    blk = [(gx(c), gy(r)) for c, r in GO_BLACK]
    wht = [(gx(c), gy(r)) for c, r in GO_WHITE]
    discs = lambda pts, rad: (lambda cr: [(cr.new_sub_path(), cr.arc(x, y, rad, 0, 2 * math.pi)) for x, y in pts])
    if paper:
        ink.add(_fills(cv, discs(blk, rs)), 0.30)
        ink.add(_strokes(cv, discs(blk, rs - 0.7 * cv.u), 1.4), 0.80)
        ink.add(_strokes(cv, discs(wht, rs - 0.7 * cv.u), 1.4), 0.62)
    else:
        ink.add(_fills(cv, discs(wht, rs)), 0.30)
        ink.add(_strokes(cv, discs(wht, rs - 0.7 * cv.u), 1.4), 0.62)
        ink.add(_strokes(cv, discs(blk, rs - 1.1 * cv.u), 2.2), 0.80)
    lx, ly = gx(GO_LAST[0]), gy(GO_LAST[1])        # the last move, ringed as a record marks it
    ink.add(_strokes(cv, discs([(lx, ly)], 0.48 * rs), 1.2), 0.62)
    ink.put()
    mc, _ = mark_cov(cv, C[0], C[1], m)
    cv.solid(mc, cv.mark)


# ---- 7.54 polyhedra: a set of gaming dice -----------------------------------
PHI = (1 + 5 ** 0.5) / 2


def _d10():
    """The pentagonal trapezohedron: two apexes and a zigzag of ten; the apex
    height makes each kite flat: h = z (1 + cos 36) / (1 - cos 36)."""
    c36 = math.cos(math.radians(36))
    z = 0.105
    h = z * (1 + c36) / (1 - c36)
    v = [(0, 0, h), (0, 0, -h)]
    v += [(math.cos(math.radians(36 * k)), math.sin(math.radians(36 * k)), z if k % 2 == 0 else -z) for k in range(10)]
    return v


DICE = {
    "d4": [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)],
    "d6": [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)],
    "d8": [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)],
    "d10": _d10(),
    "d12": [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    + [p for a in (-1, 1) for b in (-1, 1) for p in ((0, a / PHI, b * PHI), (a / PHI, b * PHI, 0), (a * PHI, 0, b / PHI))],
    "d20": [p for a in (-1, 1) for b in (-1, 1) for p in ((0, a, b * PHI), (a, b * PHI, 0), (a * PHI, 0, b))],
}
# How each die lies: it rests on the face whose outward normal is nearest
# the given direction (in its own frame), is turned about the vertical, and
# is seen from the given height above the table, the same for every die.
DICE_LEAN = 26
DICE_POSE = {"d4": ((1, 1, -1), 54), "d6": ((-1, 0, 0), 299), "d8": ((1, 1, 1), 75),
             "d10": ((0.6, 0.44, 0.67), 242), "d12": ((-PHI, -1, 0), 198), "d20": ((-1, -1, -1), 73)}


def _hull(v):
    """Faces (as outward plane normals) and edges of a convex solid from its vertices."""
    v = np.array(v, float)
    v /= np.linalg.norm(v, axis=1).max()
    n = len(v)
    planes = []
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                nm = np.cross(v[j] - v[i], v[k] - v[i])
                if np.linalg.norm(nm) < 1e-9:
                    continue
                nm /= np.linalg.norm(nm)
                d = nm @ v[i]
                side = v @ nm - d
                if side.max() < 1e-6:
                    pass
                elif side.min() > -1e-6:
                    nm, d = -nm, -d
                else:
                    continue
                if not any(np.allclose(nm, p[0], atol=1e-6) for p in planes):
                    on = set(np.where(np.abs(v @ nm - d) < 1e-6)[0])
                    planes.append((nm, d, on))
    edges = []
    for i in range(n):
        for j in range(i + 1, n):
            fs = [p[0] for p in planes if i in p[2] and j in p[2]]
            if len(fs) == 2:
                # the two faces must not be the same plane and the pair must be a side of both
                edges.append((i, j, fs))
    return v, planes, edges


_DICE_HULL = {k: _hull(v) for k, v in DICE.items()}


def _rot(name):
    """The die's turn: its resting face down (the face's outward normal to
    -y), then about the vertical, then its top leaned toward the eye (+z)."""
    v, planes, _ = _DICE_HULL[name]
    hint, yaw = DICE_POSE[name]
    hint = np.array(hint, float) / np.linalg.norm(hint)
    down = max(planes, key=lambda p: float(p[0] @ hint))[0]
    a = -down
    b = np.array([0.0, 1.0, 0.0])
    c = float(a @ b)
    if c > 1 - 1e-9:
        A = np.eye(3)
    elif c < -1 + 1e-9:
        A = np.diag([1.0, -1.0, -1.0])
    else:
        w = np.cross(a, b)
        K = np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]])
        A = np.eye(3) + K + K @ K / (1 + c)
    y, l = math.radians(yaw), math.radians(DICE_LEAN)
    Ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    Rx = np.array([[1, 0, 0], [0, math.cos(l), -math.sin(l)], [0, math.sin(l), math.cos(l)]])
    return Rx @ Ry @ A


def _die_lines(name, cx, cy, size):
    """Front and hidden edges of one die, orthographic, as screen segments;
    its outline fits a circle of diameter size."""
    v, planes, edges = _DICE_HULL[name]
    R = _rot(name)
    p = v @ R.T
    # no face within about 12 degrees of edge-on, where its edges would draw doubled
    assert min(abs(float((R @ f[0])[2])) for f in planes) >= 0.2, name
    # z toward the eye; screen y runs down, so the solid's +y is up
    k = size / 2 / np.sqrt(p[:, 0] ** 2 + p[:, 1] ** 2).max()
    sx, sy = cx + k * p[:, 0], cy - k * p[:, 1]
    front, back = [], []
    for i, j, fs in edges:
        seen = any((R @ f)[2] > 1e-6 for f in fs)
        (front if seen else back).append(((sx[i], sy[i]), (sx[j], sy[j])))
    return front, back


def d_polyhedra(cv):
    W, H, s = cv.W, cv.H, cv.s
    names = ["d4", "d6", "d8", "d10", "d12", "d20"]
    if cv.shape == "portrait":
        C, m, size = (0.5 * W, 0.29 * H), 0.19 * s, 0.200 * s
        slots = [((0.5 + 0.30 * (i % 3 - 1)) * W, (0.525 + 0.150 * (i // 3)) * H) for i in range(6)]
    else:
        p = min(0.25 * s, 0.124 * W)
        C, m, size = cv.F, 1.0 * p, 0.62 * p
        # the mark the largest, with more room on either side of it than between dice
        slots = [(cv.F[0] + t * p, cv.F[1]) for t in (-3.15, -2.15, -1.15, 1.15, 2.15, 3.15)]
    gold_field(cv, C)
    ink = _Ink(cv)
    front, back = [], []
    for name, (x, y) in zip(names, slots):
        f, b = _die_lines(name, x, y, size)
        front += f
        back += b

    def segs(lst):
        return lambda cr: [(cr.move_to(*a), cr.line_to(*b)) for a, b in lst]
    ink.add(_strokes(cv, segs(back), 1.0, dash=(7, 6)), 0.24)
    ink.add(_strokes(cv, segs(front), 1.5, cap=cairo.LINE_CAP_ROUND), 0.72)
    ink.put()
    mc, _ = mark_cov(cv, C[0], C[1], m)
    cv.solid(mc, cv.mark)


# ---- 7.55 billiards: a kick shot on a pool table ----------------------------
# A nine-foot table in inches: the cushion nose is 100 x 50, centred on 0.
POOL_R = 1.125                                   # a ball is 2.25 in across
# the object ball first, then the ball that blocks the straight shot, then the rest
POOL_BALLS = [(34.0, -2.0), (-22.0, 14.0), (-14.0, -17.0), (36.0, -14.0), (-40.0, -6.0), (14.0, 19.0)]
POOL_CUE = (-40.0, 20.0)
POOL_POCKET = (50.0, 25.0)


def _seg_dist(p, a, b):
    ab = b - a
    t = min(1.0, max(0.0, float((p - a) @ ab / (ab @ ab))))
    return float(np.linalg.norm(p - (a + t * ab)))


def _pool_shot():
    """A one-rail kick: the straight shot is blocked, so the cue ball goes off
    the top cushion into the ghost ball, which sends the object ball into the
    lower corner at the foot. Mirror law on the line the ball's centre can
    reach, one radius inside the cushion. The asserts are the rules of the
    table: a cut a player can make, no ball in the way, the rail struck clear
    of the pockets, and the straight line truly blocked."""
    R = POOL_R
    o = np.array(POOL_BALLS[0])
    P = np.array(POOL_POCKET)
    d = P - o
    d /= np.linalg.norm(d)
    g = o - 2 * R * d                            # the ghost ball: where the cue ball must be at contact
    top = -25 + R
    c = np.array(POOL_CUE)
    g1 = np.array([g[0], 2 * top - g[1]])        # the ghost ball seen in the top cushion
    h = c + (top - c[1]) / (g1[1] - c[1]) * (g1 - c)
    d3 = (g - h) / np.linalg.norm(g - h)
    cut = math.degrees(math.acos(float(np.clip(d3 @ d, -1, 1))))
    assert cut <= 45, cut
    assert 2.625 + 4 < abs(h[0]) < 50 - 4.75 / math.sqrt(2) - 4, h      # clear of the jaws
    assert abs(math.degrees(math.atan2(d[1], d[0])) - 45) <= 15           # into the corner's throat
    assert _seg_dist(o, c, h) >= 2 * R + 0.5
    others = [np.array(b) for b in POOL_BALLS[1:]]
    for b in others:
        assert _seg_dist(b, c, h) >= 2 * R + 0.5 and _seg_dist(b, h, g) >= 2 * R + 0.5, b
        assert _seg_dist(b, o, P) >= 2 * R + 0.5, b
    assert _seg_dist(others[0], c, g) < 2 * R, "the straight shot must be blocked"
    return c, h, g, o, cut


_pool_shot()


def d_billiards(cv):
    W, H, s = cv.W, cv.H, cv.s
    portrait = cv.shape == "portrait"
    if portrait:
        T, k = (0.5 * W, 0.5 * H), 0.66 * W / 63.0

        def P(x, y):                             # the table stands on end; its head is at the bottom
            return T[0] + k * y, T[1] - k * x
    else:
        k = (0.70 if cv.shape == "ultrawide" else 0.60) * H / 63.0
        T = cv.F

        def P(x, y):
            return T[0] + k * x, T[1] + k * y
    m = 15.3 * k                                 # the mark is 15.3 in across at the table's scale
    gold_field(cv, T)
    ink = _Ink(cv)
    u = cv.u

    def poly(pts, close=False):
        def go(cr):
            cr.move_to(*P(*pts[0]))
            for q in pts[1:]:
                cr.line_to(*P(*q))
            if close:
                cr.close_path()
        return go

    def circle(x, y, r):
        def go(cr):
            cr.new_sub_path()
            cr.arc(*P(x, y), r * k, 0, 2 * math.pi)
        return go

    def many(*fs):
        return lambda cr: [f(cr) for f in fs]

    # the rail: the outside of the wood, 6.5 in beyond the cushion nose, corners rounded
    ox, oy, rr = 56.5, 31.5, 3.0
    out = []
    for cx_, cy_, a0 in ((ox - rr, -oy + rr, -90), (ox - rr, oy - rr, 0), (-ox + rr, oy - rr, 90), (-ox + rr, -oy + rr, 180)):
        out += [(cx_ + rr * math.cos(math.radians(a0 + 10 * i)), cy_ + rr * math.sin(math.radians(a0 + 10 * i))) for i in range(10)]
    rail = _strokes(cv, poly(out, True), 1.3)
    # the cushions: six noses between the pockets, each ending in its jaws
    cm, sm = 4.75 / math.sqrt(2), 5.25 / 2   # corner mouth 4.75 in across, side mouth 5.25 in
    back = 2.0                                  # the cushion's depth
    lines = []
    for sy in (-1, 1):
        for x0, x1, j0, j1 in ((-50 + cm, -sm, 1.6, 0.5), (sm, 50 - cm, 0.5, 1.6)):
            lines.append([(x0 - j0 * back / 2 * 1.0, sy * (25 + back)), (x0, sy * 25), (x1, sy * 25),
                          (x1 + j1 * back / 2 * 1.0, sy * (25 + back))])
    for sx in (-1, 1):
        lines.append([(sx * (50 + back), -25 + cm - 1.6 * back / 2), (sx * 50, -25 + cm), (sx * 50, 25 - cm),
                      (sx * (50 + back), 25 - cm + 1.6 * back / 2)])
    # where the cushion meets the wood
    inner = []
    for sy in (-1, 1):
        inner.append([(-50 + cm - 0.8 * back, sy * (25 + back)), (-sm - 0.5 * back / 2, sy * (25 + back))])
        inner.append([(sm + 0.5 * back / 2, sy * (25 + back)), (50 - cm + 0.8 * back, sy * (25 + back))])
    for sx in (-1, 1):
        inner.append([(sx * (50 + back), -25 + cm - 0.8 * back), (sx * (50 + back), 25 - cm + 0.8 * back)])
    pockets = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            pockets.append(circle(sx * 51.4, sy * 26.4, 2.6))
        pockets.append(circle(0, sx * 27.6, 2.7))
    ink.add(rail, 0.26)
    ink.add(_strokes(cv, many(*[poly(l) for l in inner]), 1.0), 0.18)
    ink.add(_strokes(cv, many(*[poly(l) for l in lines]), 1.3), 0.46)
    ink.add(_strokes(cv, many(*pockets), 1.3), 0.46)
    # the sights: diamonds every 12.5 in, on the middle of the wood
    dm = []
    mid = back + (6.5 - back) / 2                # 4.25 in beyond the nose, between cushion and edge
    for i in range(1, 8):
        if i != 4:
            for sy in (-1, 1):
                dm.append((-50 + 12.5 * i, sy * (25 + mid), "h"))
    for i in range(1, 4):
        for sx in (-1, 1):
            dm.append((sx * (50 + mid), -25 + 12.5 * i, "v"))
    q = 0.55

    def diamonds(cr):
        for x, y, o in dm:
            a, b = (q * 1.5, q) if o == "h" else (q, q * 1.5)
            cr.move_to(*P(x - a, y))
            cr.line_to(*P(x, y - b))
            cr.line_to(*P(x + a, y))
            cr.line_to(*P(x, y + b))
            cr.close_path()
    ink.add(_fills(cv, diamonds), 0.55)
    # the head string, the head spot and the foot spot
    ink.add(_strokes(cv, poly([(-25, -25), (-25, 25)]), 1.0, dash=(10, 8)), 0.20)
    spots = _strokes(cv, many(poly([(-25.9, 0), (-24.1, 0)]), poly([(-25, -0.9), (-25, 0.9)]),
                              poly([(24.1, 0), (25.9, 0)]), poly([(25, -0.9), (25, 0.9)])), 1.2)
    ink.add(spots, 0.46)
    # the shot
    c, h1, g, o, _ = _pool_shot()
    r = POOL_R
    d0 = (h1 - c) / np.linalg.norm(h1 - c)
    d3 = (g - h1) / np.linalg.norm(g - h1)
    pts = [tuple(c + d0 * (r + 0.8)), tuple(h1), tuple(g - d3 * (r + 0.3))]
    ink.add(_strokes(cv, poly(pts), 1.4), 0.60)
    do = np.array(POOL_POCKET) - o
    do /= np.linalg.norm(do)
    tip = np.array(POOL_POCKET) - do * 3.4
    ink.add(_strokes(cv, poly([tuple(o + do * (r + 0.8)), tuple(tip)]), 1.3, dash=(8, 6)), 0.50)

    def head(at, d, size=1.6):
        n = np.array([-d[1], d[0]])
        b = at - d * size
        return poly([tuple(b + n * size * 0.42), tuple(at), tuple(b - n * size * 0.42)], True)
    ink.add(_fills(cv, many(head(np.array(pts[-1]), d3), head(tip, do))), 0.60)
    ink.add(_strokes(cv, circle(*g, r), 1.1, dash=(5, 4)), 0.36)
    # the balls: the object balls filled, the cue ball open, as a diagram draws them
    obj = many(*[circle(x, y, r) for x, y in POOL_BALLS])
    ink.add(_fills(cv, obj), 0.30)
    ink.add(_strokes(cv, many(*[circle(x, y, r - 0.02) for x, y in POOL_BALLS]), 1.4), 0.80)
    ink.add(_strokes(cv, circle(*c, r - 0.02), 1.4), 0.80)
    # the cue, 58 in, its tip 13 mm and butt 30 mm, an inch behind the cue ball on the line of the shot
    t0 = c - d0 * (r + 1.0)
    nn = np.array([-d0[1], d0[0]])
    a1, a2 = 13 / 25.4 / 2, 30 / 25.4 / 2
    t1 = t0 - d0 * 58
    cue = [tuple(t0 + nn * a1), tuple(t1 + nn * a2), tuple(t1 - nn * a2), tuple(t0 - nn * a1)]
    wrap = t0 - d0 * 30                          # where the wrap begins
    aw = a1 + (a2 - a1) * 30 / 58
    ferrule = t0 - d0 * 0.5                      # the ferrule, half an inch
    ink.add(_strokes(cv, many(poly(cue, True), poly([tuple(ferrule + nn * a1), tuple(ferrule - nn * a1)]),
                              poly([tuple(wrap + nn * aw), tuple(wrap - nn * aw)])), 1.2), 0.46)
    ink.put()
    mc, _ = mark_cov(cv, T[0], T[1], m)
    cv.solid(mc, cv.mark)


# ---- industry1 ----


# industry1: energy, manufacturing, finance (PROMPT 7.56 to 7.58).
# Executed inside make_wallpapers' namespace: every helper is in scope.

def _head(cr, tip, angle, length, half):
    """A filled arrowhead with its tip at tip, pointing along angle (screen radians)."""
    cr.save()
    cr.translate(*tip)
    cr.rotate(angle)
    cr.move_to(0, 0)
    cr.line_to(-length, half)
    cr.line_to(-length, -half)
    cr.close_path()
    cr.fill()
    cr.restore()


def _poly_industry1(cr, pts):
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)


def _unit(n, seed):
    """Uniform 0..1 per integer n, from the hash: the same on every canvas."""
    n = np.asarray(n, np.int64)
    return (_hash(n.astype(np.int32), np.zeros_like(n, np.int32), seed) & np.uint32(0xFFFFFF)).astype(np.float64) / 16777216.0


# ---- 7.56 three-phase -------------------------------------------------------
def d_threephase(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    m, R = 0.16 * s, 0.19 * s
    R3 = math.sqrt(3) * R                          # a line voltage: sqrt 3 times a phase voltage
    C = (cv.F[0], cv.F[1] - (0.06 * H if portrait else 0.0))
    r2 = gold_field(cv, C)
    cv.glow(np.exp(-r2 / (2 * (0.26 * s) ** 2)) * cv.calm, 0.0070)

    def at(theta, rad, c=C):                       # angle counter-clockwise, y up
        return (c[0] + rad * math.cos(theta), c[1] - rad * math.sin(theta))

    d = math.radians
    phase = (d(90), d(-30), d(210))                # V1N, V2N lagging 120, V3N lagging 240
    line = tuple(t + d(30) for t in phase)         # V12 = V1N - V2N, 30 degrees ahead of V1N; V23, V31
    r0 = (RO / 100 + 0.16) * m                     # where every phasor starts: clear of the mark
    L = cv.layer()
    cr = L.cr
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)

    def stroke(alpha, width, dash=()):
        L.source(cv.ink, cv.a(alpha))
        cr.set_line_width(cv.px(width))
        cr.set_dash(list(dash))
        cr.stroke()

    def arrow(theta, rad, alpha, width, hl, hw):
        _poly_industry1(cr, [at(theta, r0), at(theta, rad - 0.8 * hl)])
        stroke(alpha, width)
        L.source(cv.ink, cv.a(alpha))
        _head(cr, at(theta, rad), -theta, hl, hw)

    def dim_arc(t0, t1, rad, alpha=0.40, hl=0.011 * s):
        """An angle, as a dimension: an arc with a head at each end, touching both phasors."""
        cr.new_sub_path()
        cr.arc_negative(C[0], C[1], rad, -t0 - 0.8 * hl / rad, -t1 + 0.8 * hl / rad)
        stroke(alpha, 1.0)
        L.source(cv.ink, cv.a(alpha))
        _head(cr, at(t0, rad), -t0 + math.pi / 2 - 0.5 * hl / rad, hl, 0.0038 * s)
        _head(cr, at(t1, rad), -t1 - math.pi / 2 + 0.5 * hl / rad, hl, 0.0038 * s)

    # the phase voltages' circle, which is also the delta's circumcircle
    cr.new_sub_path()
    cr.arc(C[0], C[1], R, 0, 2 * math.pi)
    stroke(0.22, 1.0)
    # the delta: from each phase's tip to the next, V12 = V1N - V2N closing the triangle
    _poly_industry1(cr, [at(t, R) for t in phase])
    cr.close_path()
    stroke(0.34, 1.0, [5 * u, 5 * u])
    # the line voltages, sqrt 3 long and 30 degrees ahead, parallel to the delta's sides
    for t in line:
        arrow(t, R3, 0.58, 1.3, 0.020 * s, 0.0068 * s)
    # the phase voltages
    for t in phase:
        arrow(t, R, 0.85, 1.6, 0.024 * s, 0.0085 * s)
    # the angles: 120 degrees between V3N and V1N, 30 degrees between V2N and V23
    dim_arc(phase[0], phase[2], 0.64 * R)
    dim_arc(phase[1], line[1], 0.74 * R)
    # which way they turn: counter-clockwise, on the open left side
    ra, hl = R + 0.040 * s, 0.016 * s
    a0, a1 = d(145), d(185)
    cr.new_sub_path()
    cr.arc_negative(C[0], C[1], ra, -a0, -a1 + 0.8 * hl / ra)
    stroke(0.45, 1.2)
    L.source(cv.ink, cv.a(0.45))
    _head(cr, at(a1, ra), -a1 - math.pi / 2 + 0.5 * hl / ra, hl, 0.0055 * s)
    if portrait:
        # one cycle of the three phase voltages under the figure, read on the vertical
        A, lam = 0.085 * s, 0.64 * s
        O = (C[0] - lam / 2, C[1] + 1.5 * R + 0.11 * s + A)

        def P(t, v):
            return (O[0] + t, O[1] - v)

        _poly_industry1(cr, [P(-0.02 * s, 0), P(lam + 0.04 * s, 0)])
        stroke(0.30, 1.1)
        _poly_industry1(cr, [P(0, -1.15 * A), P(0, 1.15 * A)])
        stroke(0.30, 1.1)
        for k in range(13):                        # a tick every 30 degrees, a longer one every 120
            t = k * lam / 12
            h = 0.016 * s if k % 4 == 0 else 0.007 * s
            _poly_industry1(cr, [P(t, -h / 2), P(t, h / 2)])
            stroke(0.40 if k % 4 == 0 else 0.30, 1.1)
        ts = np.linspace(0, lam, int(lam / 1.5) + 2)
        dashes = ([], [14 * u, 7 * u], [16 * u, 5 * u, 2.5 * u, 5 * u])
        for t0, dash in zip(phase, dashes):
            v = A * np.sin(t0 + 2 * math.pi * ts / lam)
            _poly_industry1(cr, [P(t, y) for t, y in zip(ts, v)])
            stroke(0.70, 1.5, dash)
    L.put(fade=np.broadcast_to(cv.calm, (H, W)))
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 7.57 gears -------------------------------------------------------------
def _gear_outline(cx, cy, z, mod, phase, alpha=math.radians(20), backlash=0.14, steps=10):
    """The outline of an involute spur gear: tooth centres at phase + 2 pi k / z
    (screen angles), module mod in px. Returns the closed polygon."""
    rp = mod * z / 2
    rb, ra, rf = rp * math.cos(alpha), rp + mod, rp - 1.25 * mod

    def inv(a):
        return math.tan(a) - a

    def psi(r):                                   # half the tooth's angular thickness at radius r
        ar = math.acos(min(1.0, rb / r))
        return math.pi / (2 * z) - backlash * mod / (2 * rp) + inv(alpha) - inv(ar)

    r_lo = max(rb, rf)
    flank = [r_lo + (ra - r_lo) * (i / steps) ** 0.8 for i in range(steps + 1)]
    pts = []
    pitch = 2 * math.pi / z
    for k in range(z):
        c = phase + k * pitch
        # root arc from the gap centre to the foot of the flank
        g0, g1 = c - pitch / 2, c - psi(r_lo)
        for i in range(4):
            a = g0 + (g1 - g0) * i / 3
            pts.append((cx + rf * math.cos(a), cy + rf * math.sin(a)))
        for r in flank:                           # rising flank
            a = c - psi(r)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        t0, t1 = c - psi(ra), c + psi(ra)
        for i in range(1, 4):                     # the tip
            a = t0 + (t1 - t0) * i / 4
            pts.append((cx + ra * math.cos(a), cy + ra * math.sin(a)))
        for r in reversed(flank):                 # falling flank
            a = c + psi(r)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        g0, g1 = c + psi(r_lo), c + pitch / 2
        for i in range(4):
            a = g0 + (g1 - g0) * i / 3
            pts.append((cx + rf * math.cos(a), cy + rf * math.sin(a)))
    return pts, rp, ra, rf


def d_gears(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    m = 0.17 * s
    # (teeth, the gear it meshes with, direction from that gear in degrees, y down)
    if portrait:
        mod = 0.0145 * s
        C = (0.5 * W, 0.34 * H)
        train = [(40, None, 0), (18, 0, 62), (28, 1, 118)]
    elif cv.shape == "ultrawide":
        mod = 0.0145 * s
        C = (0.5 * W - 0.14 * s, 0.5 * H - 0.02 * s)
        train = [(40, None, 0), (18, 0, -20), (28, 1, 35), (22, 0, 158)]
    else:                                          # wide: three gears, a finer module, the cluster centred
        mod = 0.0125 * s
        C = (0.5 * W - 20 * mod, 0.5 * H)
        train = [(40, None, 0), (18, 0, -20), (28, 1, 35)]
    r2 = gold_field(cv, C)
    r = np.sqrt(r2)
    gears = []                                    # (cx, cy, z, phase)
    for z, parent, deg in train:
        if parent is None:
            gears.append((C[0], C[1], z, -math.pi / 2))
            continue
        px, py, zp, php = gears[parent]
        g = math.radians(deg)
        d = mod * (zp + z) / 2
        delta = (php - g) % (2 * math.pi / zp)    # the parent's tooth nearest the line of centres
        gears.append((px + d * math.cos(g), py + d * math.sin(g), z,
                      g + math.pi - delta * zp / z + math.pi / z))
    L = cv.layer()
    cr = L.cr
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    chain = [16 * u, 5 * u, 2.5 * u, 5 * u]

    def stroke(alpha, width, dash=()):
        L.source(cv.ink, cv.a(alpha))
        cr.set_line_width(cv.px(width))
        cr.set_dash(list(dash))
        cr.stroke()

    def bore(cx, cy, rb, key=True):
        """The bore with a keyway at the top: a slot 0.50 rb wide, 0.22 rb deep."""
        if not key:                               # the mark is the main shaft: a plain bore
            cr.new_sub_path()
            cr.arc(cx, cy, rb, 0, 2 * math.pi)
            return
        hw = 0.25 * rb
        a = math.asin(hw / rb)
        cr.new_sub_path()
        cr.arc(cx, cy, rb, -math.pi / 2 + a, 1.5 * math.pi - a)
        cr.line_to(cx - hw, cy - rb * math.cos(a) - 0.22 * rb)
        cr.line_to(cx + hw, cy - rb * math.cos(a) - 0.22 * rb)
        cr.close_path()

    rb1 = (RO / 100 + 0.10) * m + 0.014 * s     # the main gear's bore: the mark is its shaft
    for i, (cx, cy, z, ph) in enumerate(gears):
        pts, rp, ra, rf = _gear_outline(cx, cy, z, mod, ph)
        # the pitch circle and the centre lines, chain lines
        cr.new_sub_path()
        cr.arc(cx, cy, rp, 0, 2 * math.pi)
        stroke(0.26, 1.0, chain)
        ext = ra + 0.035 * s
        inner = rb1 + 0.02 * s if i == 0 else 0.0
        for dx, dy in ((1, 0), (0, 1)):
            if i == 0:
                for sg in (1, -1):
                    _poly_industry1(cr, [(cx + sg * dx * inner, cy + sg * dy * inner), (cx + sg * dx * ext, cy + sg * dy * ext)])
            else:
                _poly_industry1(cr, [(cx - dx * ext, cy - dy * ext), (cx + dx * ext, cy + dy * ext)])
            stroke(0.26, 1.0, chain)
        # the teeth
        _poly_industry1(cr, pts)
        cr.close_path()
        stroke(0.70, 1.4)
        # web: lightening holes in the two larger gears, then the bore
        if z >= 28:
            n_h = 6 if z >= 40 else 5
            rh = (rb1 if i == 0 else 0.20 * rp)
            ring = (rh + rf) / 2
            hole = 0.22 * (rf - rh)
            for j in range(n_h):
                a = ph + math.pi / n_h + 2 * math.pi * j / n_h
                cr.new_sub_path()
                cr.arc(cx + ring * math.cos(a), cy + ring * math.sin(a), hole, 0, 2 * math.pi)
            stroke(0.50, 1.2)
            if i:
                cr.new_sub_path()
                cr.arc(cx, cy, 0.30 * rp, 0, 2 * math.pi)
                stroke(0.30, 1.0)
        bore(cx, cy, rb1 if i == 0 else 0.20 * rp, key=i > 0)
        stroke(0.60, 1.3)
    fade = (1 - 0.55 * smoothstep(0.7 * s, 1.7 * s, r)) * cv.calm
    L.put(fade=fade)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 7.58 candles -----------------------------------------------------------
def d_candles(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    m = 0.18 * s
    vs = 1.6 if portrait else 1.0                  # the price axis is scaled to the canvas's height, as a chart is
    M = ({"ultrawide": 0.68, "wide": 0.70, "portrait": 0.70}[cv.shape] * W, (0.40 if portrait else 0.42) * H)
    r2 = gold_field(cv, M)
    cv.glow(np.exp(-r2 / (2 * (0.26 * s) ** 2)) * cv.calm, 0.0060)
    p = 0.024 * s                                  # one session per candle
    bw = 0.60 * p
    x_last = M[0] - (RO / 100 + 0.14) * m - 0.5 * p
    N = int((x_last + p) / p) + 2
    # the series, in s from the mark's centre line (down is positive), walked back from now
    k = np.arange(N + 40)
    def nrm(seed):                                 # roughly normal, from three uniforms
        return (_unit(k, seed) + _unit(k, seed + 1) + _unit(k, seed + 2) - 1.5) * 2.0
    trend = (0.20 * (1 - np.exp(-k / 38.0)) + 0.045 * np.sin(k / 9.0 + 0.6) + 0.025 * np.sin(k / 3.7)
             + 0.07 * np.exp(-((k - 13) / 7.0) ** 2))
    e = np.zeros(len(k))
    shock = nrm(61) * 0.014
    for i in range(1, len(k)):
        e[i] = 0.86 * e[i - 1] + shock[i]
    close = trend + e - (trend[0] + e[0])
    opn = np.empty_like(close)
    opn[:-1] = close[1:] + nrm(67)[:-1] * 0.002     # opens near the session before's close
    opn[-1] = close[-1]
    wick = np.abs(nrm(71)) * 0.006 + 0.002
    wick2 = np.abs(nrm(81)) * 0.006 + 0.002
    hi = np.minimum(opn, close) - wick
    lo = np.maximum(opn, close) + wick2
    vol = 0.018 + 0.040 * _unit(k, 79) ** 2 + 0.25 * np.abs(close - opn)
    ma = np.array([close[i:i + 20].mean() for i in range(len(k) - 20)])

    def X(i):
        return math.floor(x_last - i * p) + 0.5

    def Y(v):
        return M[1] + v * s * vs

    L = cv.layer()
    cr = L.cr
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    cr.set_line_join(cairo.LINE_JOIN_MITER)

    def stroke(alpha, width, dash=()):
        L.source(cv.ink, cv.a(alpha))
        cr.set_line_width(cv.px(width))
        cr.set_dash(list(dash))
        cr.stroke()

    # the price grid, in the collection's dot colour, kept clear of the mark
    lo_band, hi_band = -0.10, 0.34
    grid = 0.0
    gp = 0.06 * s * vs
    for j in range(int(lo_band * s * vs // gp), int(hi_band * s * vs // gp) + 1):
        y = math.floor(M[1] + j * gp) + 0.5
        # the line on M's centre stops at the mark, so that the last price stands alone beyond it
        along = np.ones((1, W)) if j else (cv.x < M[0]).astype(np.float32)
        grid = np.maximum(grid, np.clip(0.5 + cv.px(1.0) / 2 - np.abs(cv.y - y), 0, 1) * along)
    clear = box_dist(cv, M[0] - (RO / 100) * m, M[1] - RO / 100 * m,
                     M[0] + RO / 100 * math.cos(THETA) * m, M[1] + RO / 100 * m)
    near = smoothstep(0.12 * m, 0.30 * m, clear)
    side = 1 - 0.65 * smoothstep(0.6 * s, 2.0 * s, np.abs(cv.x - M[0]))
    cv.over(grid * near * side * cv.calm, cv.P["dot"], cv.dot_gain)
    # the moving average, under the candles
    _poly_industry1(cr, [(X(i), Y(ma[i])) for i in range(min(N, len(ma)))])
    stroke(0.40, 1.3)
    # the last price: a short dashed marker beyond the mark, ending in a head that points back at it
    yl = math.floor(M[1]) + 0.5
    xb = M[0] + (RO / 100 * math.cos(THETA) + 0.14) * m
    xe, hl = min(xb + 0.22 * s, W - 0.05 * s), 0.014 * s   # kept 0.05 s inside the edge
    _poly_industry1(cr, [(xb, yl), (xe - hl, yl)])
    stroke(0.45, 1.0, [6 * u, 5 * u])
    L.source(cv.ink, cv.a(0.45))
    _head(cr, (xe - hl, yl), math.pi, hl, 0.0055 * s)
    # volume, along the bottom: one hairline per session
    vb = M[1] + 0.38 * s * vs
    for i in range(N):
        x = X(i)
        _poly_industry1(cr, [(x, math.floor(vb)), (x, vb - vol[i] * s)])
    stroke(0.30, 1.2)
    _poly_industry1(cr, [(-10, math.floor(vb) + 0.5), (X(0) + p, math.floor(vb) + 0.5)])
    stroke(0.30, 1.0)
    # the candles: a rising session hollow, a falling one filled
    w = cv.px(1.2)
    for i in range(N):
        x = X(i)
        top, bot = Y(min(opn[i], close[i])), Y(max(opn[i], close[i]))
        bot = max(bot, top + w)
        _poly_industry1(cr, [(x, Y(hi[i])), (x, top)])
        _poly_industry1(cr, [(x, bot), (x, Y(lo[i]))])
        stroke(0.70, 1.2)
        x0 = round(x - bw / 2) + 0.5 * (round(w) % 2)
        x1 = round(x + bw / 2) - 0.5 * (round(w) % 2)
        cr.rectangle(x0, top, x1 - x0, bot - top)
        if close[i] > opn[i]:                     # fell: close below open on the screen's axis
            L.source(cv.ink, cv.a(0.28))
            cr.fill_preserve()
        stroke(0.75, 1.2)
    L.put(fade=side * cv.calm)
    mc, _ = mark_cov(cv, M[0], M[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- industry2 ----


# industries: logistics, agriculture, aviation (PROMPT 7.59 to 7.61)

# ---- 7.59 routes: great-circle freight routes on a Mercator chart -----------
AIRPORTS = {   # air-freight hubs, latitude and longitude in degrees
    "MEX": (19.44, -99.07), "LAX": (33.94, -118.41), "MIA": (25.79, -80.29), "JFK": (40.64, -73.78),
    "BOG": (4.70, -74.15), "LIM": (-12.02, -77.11), "GRU": (-23.43, -46.47), "SCL": (-33.39, -70.79),
    "MAD": (40.47, -3.56), "FRA": (50.03, 8.57), "DXB": (25.25, 55.36), "HKG": (22.31, 113.91),
    "PVG": (31.14, 121.81), "NRT": (35.77, 140.39), "HNL": (21.32, -157.92), "PPT": (-17.55, -149.61),
    "SYD": (-33.95, 151.18),
}
SPOKES = ["LAX", "MIA", "BOG", "LIM", "GRU", "SCL", "MAD", "FRA"]
LINKS = [("LAX", "NRT"), ("LAX", "HKG"), ("LAX", "HNL"), ("LAX", "PPT"), ("HNL", "SYD"), ("SCL", "PPT"),
         ("JFK", "FRA"), ("JFK", "MAD"), ("MIA", "GRU"), ("BOG", "MAD"), ("FRA", "DXB"), ("DXB", "HKG"),
         ("FRA", "PVG"), ("NRT", "PVG"), ("PVG", "HKG")]


def _merc(lat):
    """Mercator northing, in degrees of longitude, for a latitude in degrees."""
    return np.degrees(np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)))


def _great_circle(p, q, n=360):
    """Points along the great circle from p to q (lat, lon in degrees), longitude unwrapped."""
    def vec(lat, lon):
        la, lo = math.radians(lat), math.radians(lon)
        return np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])
    a, b = vec(*p), vec(*q)
    om = math.acos(max(-1.0, min(1.0, float(a @ b))))
    t = np.linspace(0, 1, n)[:, None]
    v = (np.sin((1 - t) * om) * a + np.sin(t * om) * b) / math.sin(om)
    lat = np.degrees(np.arcsin(np.clip(v[:, 2], -1, 1)))
    lon = np.degrees(np.unwrap(np.arctan2(v[:, 1], v[:, 0])))
    return lat, lon


def d_routes(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    C = cv.F if cv.shape == "portrait" else (0.46 * W, 0.5 * H)
    m = 0.18 * s
    k = 0.0075 * s                                # pixels per degree of longitude
    lat0, lon0 = AIRPORTS["MEX"]
    n0 = float(_merc(lat0))
    r = np.sqrt(gold_field(cv, C))
    edge = 0.06 * s                               # a hub is meaning: it keeps the margins

    def wrap(lon):
        return (lon - lon0 + 180.0) % 360.0 - 180.0

    def XY(lat, lon_rel):
        return C[0] + k * lon_rel, C[1] - k * (_merc(lat) - n0)

    def shown(x, y):
        return edge < x < W - edge and edge < y < H - edge

    def cut(x, y):                                # on the canvas but in the margin: a hub left out
        return 0 <= x <= W and 0 <= y <= H and not shown(x, y)

    dx = cv.x - C[0]
    seam = 180.0 * k
    side = (1 - 0.70 * smoothstep(0.50 * s, 1.30 * s, np.abs(dx))) * (1 - smoothstep(seam - 0.30 * s, seam, np.abs(dx)))
    clear = smoothstep(0.62 * m, 0.80 * m, r)
    margin = smoothstep(0, edge, np.minimum(cv.x, W - cv.x)) * smoothstep(0, edge, np.minimum(cv.y, H - cv.y))
    fade = side * clear * cv.calm

    # the chart: a cross every 15 degrees, and the equator dashed
    lam = dx / k + lon0                           # longitude under each pixel
    phi = np.degrees(2 * np.arctan(np.exp(np.radians((C[1] - cv.y) / k + n0))) - np.pi / 2)
    gl = 15.0 * np.rint(lam / 15.0)
    gp = 15.0 * np.clip(np.rint(phi / 15.0), -5, 5)
    ex = np.abs(cv.x - (C[0] + k * (gl - lon0))) + 0 * cv.y
    ey = np.abs(cv.y - (C[1] - k * (_merc(gp) - n0))) + 0 * cv.x
    arm, w = 5.0 * u, cv.px(1.0)
    cross = np.maximum(np.clip(0.5 + w / 2 - ex, 0, 1) * np.clip(0.5 + arm - ey, 0, 1),
                       np.clip(0.5 + w / 2 - ey, 0, 1) * np.clip(0.5 + arm - ex, 0, 1))
    cross *= (gp != 0)
    yq = C[1] + k * n0
    period = 18 * u
    dash = np.clip(0.5 + 5 * u - np.abs(np.mod(dx, period) - period / 2), 0, 1)
    equator = np.clip(0.5 + w / 2 - np.abs(cv.y - yq), 0, 1) * dash
    cv.over(np.maximum(cross, equator) * fade * smoothstep(0.80 * m, 1.10 * m, r), cv.ink, cv.a(0.24))

    # the routes, each drawn again a world to either side so that none breaks at the seam
    L = cv.layer()
    cr = L.cr
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)

    def route(a, b, width, alpha):
        lat, lon = _great_circle(AIRPORTS[a], AIRPORTS[b])
        rel = lon - lon[0] + wrap(lon[0])
        cr.set_line_width(cv.px(width))
        L.source(cv.ink, cv.a(alpha))
        for off in (-360.0, 0.0, 360.0):
            xs, ys = XY(lat, rel + off)
            if xs.max() < 0 or xs.min() > W:
                continue
            if (a != "MEX" and cut(xs[0], ys[0])) or cut(xs[-1], ys[-1]):
                continue                          # a lane never ends where no hub is drawn
            cr.move_to(xs[0], ys[0])
            for x, y in zip(xs[1:], ys[1:]):
                cr.line_to(x, y)
            cr.stroke()

    for a, b in LINKS:
        route(a, b, 1.1, 0.26)
    for b in SPOKES:
        route("MEX", b, 1.3, 0.50)
    L.put(fade=fade * margin)

    # the hubs: a ring and a dot
    Hb = cv.layer()
    Hb.source(cv.ink, cv.a(0.80))
    Hb.cr.set_line_width(cv.px(1.3))
    for name, (lat, lon) in AIRPORTS.items():
        if name == "MEX":
            continue
        for off in (-360.0, 0.0, 360.0):
            x, y = XY(lat, wrap(lon) + off)
            if shown(x, y):
                Hb.cr.new_sub_path()
                Hb.cr.arc(x, y, max(5.0 * u, 3.5), 0, 2 * math.pi)
                Hb.cr.stroke()
                Hb.cr.arc(x, y, max(1.8 * u, 1.2), 0, 2 * math.pi)
                Hb.cr.fill()
    Hb.put(fade=side * cv.calm)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 7.60 pivots: a farm of centre-pivot fields on the section grid ---------
def _u01(i, j, seed):
    """A number in 0..1 for the integer pair (i, j)."""
    return float(_hash(np.array([i]), np.array([j]), seed)[0] & np.uint32(0xFFFF)) / 65535.0


def d_pivots(cv):
    W, H, s, u, F = cv.W, cv.H, cv.s, cv.u, cv.F
    m = 0.17 * s
    gold_field(cv)
    P = 0.30 * s                                  # one section, a mile square
    reach = 0.85 * s                              # the farm: sections within this of F ...
    L = cv.layer()
    cr = L.cr
    cr.set_line_cap(cairo.LINE_CAP_BUTT)

    def strength(x, y):
        return 1 - smoothstep(0.25 * s, 1.0 * s, math.hypot(x - F[0], y - F[1]))

    def pen(alpha, width):
        L.source(cv.ink, cv.a(alpha))
        cr.set_line_width(cv.px(width))

    def pivot(x, y, R, turn, f):
        """One centre-pivot field seen from the air: the watered disc, the
        tracks of its five inner towers, its edge, and the arm."""
        L.source(cv.ink, cv.a(0.04 * f))
        cr.arc(x, y, R, 0, 2 * math.pi)
        cr.fill()
        pen(0.14 * f, 1.0)
        for q in range(1, 6):
            cr.new_sub_path()
            cr.arc(x, y, q * R / 6, 0, 2 * math.pi)
            cr.stroke()
        pen(0.30 * f, 1.0)
        cr.new_sub_path()
        cr.arc(x, y, R, 0, 2 * math.pi)
        cr.stroke()
        pen(0.36 * f, 1.3)
        ca, sa = math.cos(turn), math.sin(turn)
        cr.move_to(x, y)
        cr.line_to(x + R * ca, y + R * sa)
        cr.stroke()
        for q in range(1, 7):
            cr.new_sub_path()
            cr.arc(x + q * R / 6 * ca, y + q * R / 6 * sa, 2.2 * u, 0, 2 * math.pi)
            cr.fill()
        cr.new_sub_path()
        cr.arc(x, y, 3.0 * u, 0, 2 * math.pi)
        cr.fill()

    # which sections are farmed: near F, and where a slow noise (seed 88) says so
    ni, nj = int(math.ceil(reach / P)), int(math.ceil(reach / P))
    farmed = {}
    for i in range(-ni, ni + 1):
        for j in range(-nj, nj + 1):
            away = math.hypot(i * P, j * P)
            x, y = F[0] + i * P, F[1] + j * P
            if away > reach or not (0 <= x <= W and 0 <= y <= H):
                continue                          # a section is drawn whole or not at all
            n = float(fbm(np.array([i * 0.30 / 0.9]), np.array([j * 0.30 / 0.9]), 3, 88)[0])
            if (i, j) == (0, 0) or n + 0.20 * (1 - away / reach) > 0.02:
                farmed[(i, j)] = (x, y)

    for (i, j), (x, y) in farmed.items():
        if (i, j) == (0, 0):
            continue                              # the mark's own section is the yard
        f = strength(x, y)
        pick = _u01(i, j, 71)
        turn = _u01(i, j, 61) * 2 * math.pi
        if pick < 0.48:                           # four quarter-section pivots, dry corners between
            for q, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
                if _u01(2 * i + (sx > 0), 2 * j + (sy > 0), 63) < 0.22:
                    continue                      # now and then a quarter lies fallow
                pivot(x + sx * P / 4, y + sy * P / 4, 0.225 * P, turn + 1.9 * q, f)
        elif pick < 0.64:                         # one pivot for the whole section
            pivot(x, y, 0.47 * P, turn, f)
        elif pick < 0.84:                         # ploughed: straight furrows
            pen(0.10 * f, 1.0)
            inset = P / 2 - 0.022 * s
            along = _u01(i, j, 64) < 0.5
            t = -inset + 4.5 * u
            while t < inset:
                if along:
                    cr.move_to(x + t, y - inset)
                    cr.line_to(x + t, y + inset)
                else:
                    cr.move_to(x - inset, y + t)
                    cr.line_to(x + inset, y + t)
                t += 9.0 * u
            cr.stroke()
        # above 0.84: fallow, the roads alone

    # the section roads round every farmed section; a few stop at a corner
    edges = set()
    for (i, j) in farmed:
        edges |= {("h", i, j), ("h", i, j + 1), ("v", i, j), ("v", i + 1, j)}
    for kind, i, j in sorted(edges):
        if _u01(2 * i + (kind == "v"), j, 65) < 0.14:
            continue
        if kind == "h":                           # the road along the top of section (i, j)
            x0, y0 = F[0] + (i - 0.5) * P, F[1] + (j - 0.5) * P
            x1, y1 = x0 + P, y0
        else:                                     # the road along its left side
            x0, y0 = F[0] + (i - 0.5) * P, F[1] + (j - 0.5) * P
            x1, y1 = x0, y0 + P
        f = strength(0.5 * (x0 + x1), 0.5 * (y0 + y1))
        pen(0.18 * f, 1.2)
        cr.move_to(x0, y0)
        cr.line_to(x1, y1)
        cr.stroke()
    L.put(fade=cv.calm)
    mc, _ = mark_cov(cv, F[0], F[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- 7.61 approach: an ILS approach in plan and in profile ------------------
def d_approach(cv):
    W, H, s, u = cv.W, cv.H, cv.s, cv.u
    portrait = cv.shape == "portrait"
    m = 0.15 * s
    nm = (0.060 if portrait else 0.075) * s       # one nautical mile
    hv = 0.042 * s / 1000.0                       # one foot, in the profile
    if portrait:
        C = (0.50 * W, 0.47 * H)
        pn = 0.80 * W / 16.0                      # the profile's mile: 16 nm across 0.80 W
        Q0 = (0.10 * W + 7.2 * pn, 0.90 * H)      # where the fix stands on its ground line
    else:
        C = (0.5 * W + 0.06 * s, 0.5 * H)
        pn = nm
        Q0 = (C[0], C[1] + 0.34 * s)              # the profile is 0.34 s under the course
    gold_field(cv, C)

    def P(a, c):                                   # plan: along the course from the FAF, and left of it
        return (C[0] + c * nm, C[1] + a * nm) if portrait else (C[0] + a * nm, C[1] - c * nm)

    def Q(a, ft):                                  # profile: along the course, and height; never turned
        return Q0[0] + a * pn, Q0[1] - ft * hv

    L = cv.layer()
    cr = L.cr
    cr.set_line_join(cairo.LINE_JOIN_ROUND)

    def pen(alpha, width, dash=None):
        L.source(cv.ink, cv.a(alpha))
        cr.set_line_width(cv.px(width))
        cr.set_dash([v * u for v in dash] if dash else [])

    def poly(pts, close=False):
        cr.move_to(*pts[0])
        for p in pts[1:]:
            cr.line_to(*p)
        if close:
            cr.close_path()

    def head(tip, frm, size=9.0):
        ang = math.atan2(tip[1] - frm[1], tip[0] - frm[0])
        ln, hw = size * u, 0.36 * size * u
        cr.set_dash([])
        poly([tip, (tip[0] - ln * math.cos(ang) + hw * math.sin(ang), tip[1] - ln * math.sin(ang) - hw * math.cos(ang)),
              (tip[0] - ln * math.cos(ang) - hw * math.sin(ang), tip[1] - ln * math.sin(ang) + hw * math.cos(ang))], True)
        cr.fill()

    def triangle(p, size=7.0):
        r_ = size * u
        poly([(p[0], p[1] - r_), (p[0] + 0.866 * r_, p[1] + 0.5 * r_), (p[0] - 0.866 * r_, p[1] + 0.5 * r_)], True)
        cr.stroke()

    thr, end = 5.6, 7.2                            # runway threshold and far end, nm from the FAF
    IF, IAF = -3.4, -6.4
    # the final approach course, IAF to threshold
    pen(0.60, 1.4)
    poly([P(IAF, 0), P(thr - 0.45, 0)])
    cr.stroke()
    # the hold at the IAF: inbound on the course, left turns, 1 nm radius, 3 nm legs
    pen(0.46, 1.2)
    cr.new_sub_path()
    a0, a1 = IAF, IAF - 3.0
    pts = [P(a1, 0), P(a0, 0)]
    t = np.linspace(-math.pi / 2, math.pi / 2, 48)
    pts += [P(a0 + math.cos(v), 1 + math.sin(v)) for v in t]
    pts += [P(a1, 2)]
    pts += [P(a1 - math.cos(v), 1 - math.sin(v)) for v in t]
    poly(pts, True)
    cr.stroke()
    pen(0.46, 1.2)
    head(P(a1 + 1.8, 0), P(a1, 0))
    head(P(a0 - 1.8, 2), P(a0, 2))
    # a feeder from the south-west into the IAF
    pen(0.30, 1.1)
    fa, fc = 3.6 * 4.4 / math.hypot(4.4, 3.1), 3.6 * 3.1 / math.hypot(4.4, 3.1)   # 3.6 nm long
    poly([P(IAF - fa, -fc), P(IAF, 0)])
    cr.stroke()
    head(P(IAF - 0.30, -0.21), P(IAF - fa, -fc))
    # the localizer feather: right half shaded
    f0, f1, fm, fw = thr - 1.2, thr - 3.7, thr - 3.25, 0.34
    right = [P(f0, 0), P(fm, -fw), P(f1, 0)]
    L.source(cv.ink, cv.a(0.10))
    poly(right, True)
    cr.fill()
    pen(0.55, 1.1)
    poly([P(f0, 0), P(fm, fw), P(f1, 0), P(fm, -fw)], True)
    cr.stroke()
    # fixes: IF and IAF, the middle marker
    pen(0.75, 1.3)
    for a in (IF, IAF):
        triangle(P(a, 0))
    mm = thr - 0.55
    pen(0.60, 1.1)
    cx_, cy_ = P(mm, 0)
    cr.save()
    cr.translate(cx_, cy_)
    if not portrait:
        cr.rotate(math.pi / 2)
    cr.scale(1.0, 0.38)
    cr.new_sub_path()
    cr.arc(0, 0, 0.17 * nm, 0, 2 * math.pi)
    cr.restore()
    cr.stroke()
    # approach lights: a dot every 200 ft for 2400 ft, a crossbar at 1000 ft;
    # one line where the dots would fuse
    L.source(cv.ink, cv.a(0.70))
    if 200 / 6076.0 * nm >= 4.0:
        for q in range(1, 13):
            x, y = P(thr - q * 200 / 6076.0, 0)
            cr.new_sub_path()
            cr.arc(x, y, 1.5 * u, 0, 2 * math.pi)
            cr.fill()
    else:
        pen(0.70, 1.0)
        poly([P(thr - 2400 / 6076.0, 0), P(thr, 0)])
        cr.stroke()
    pen(0.70, 1.2)
    poly([P(thr - 1000 / 6076.0, 0.07), P(thr - 1000 / 6076.0, -0.07)])
    cr.stroke()
    # the runway: outline, the pavement's tone, centreline
    rw = 0.045
    L.source(cv.ink, cv.a(0.10))
    poly([P(thr, rw), P(end, rw), P(end, -rw), P(thr, -rw)], True)
    cr.fill()
    pen(0.80, 1.3)
    poly([P(thr, rw), P(end, rw), P(end, -rw), P(thr, -rw)], True)
    cr.stroke()
    pen(0.55, 1.0, [6, 5])
    poly([P(thr + 0.13, 0), P(end - 0.13, 0)])
    cr.stroke()
    # localizer antenna beyond the far end, glide-slope antenna abeam the aiming point
    pen(0.60, 1.0, None)
    x, y = P(end + 0.16, 0)
    cr.rectangle(x - 3 * u, y - 7 * u, 6 * u, 14 * u) if not portrait else cr.rectangle(x - 7 * u, y - 3 * u, 14 * u, 6 * u)
    cr.stroke()
    x, y = P(thr + 0.17, -rw - 0.12)
    cr.new_sub_path()
    cr.arc(x, y, 3.0 * u, 0, 2 * math.pi)
    cr.stroke()
    # the missed approach: straight on, climbing left turn to the north, to its holding fix
    pen(0.46, 1.2, [9, 6])
    t = np.linspace(0, math.pi / 2, 32)
    ma0, rad = end + 0.5, 0.8
    pts = [P(end + 0.1, 0), P(ma0, 0)] + [P(ma0 + rad * math.sin(v), rad - rad * math.cos(v)) for v in t]
    pts += [P(ma0 + rad, 3.4)]
    poly(pts)
    cr.stroke()
    head(P(ma0 + rad, 3.55), P(ma0 + rad, 2.6))
    pen(0.75, 1.3)
    triangle(P(ma0 + rad, 3.95))

    # the profile
    pen(0.40, 1.2)
    poly([Q(IAF - 0.8, 0), Q(end + 1.6, 0)])
    cr.stroke()
    pen(0.70, 1.0)
    a_, b_ = Q(thr, 0), Q(end, 70)
    cr.rectangle(min(a_[0], b_[0]), min(a_[1], b_[1]), abs(b_[0] - a_[0]), abs(b_[1] - a_[1]))
    cr.stroke()
    gs = 318.0                                     # feet per nm on a 3 degree glide slope
    faf_ft, tch = 50 + gs * thr, 50.0
    path = [Q(IAF, 3000), Q(IF, 3000), Q(-1.6, faf_ft), Q(0, faf_ft), Q(thr, tch)]
    pen(0.75, 1.5)
    poly(path)
    cr.stroke()
    da_a = thr - (200 - tch) / gs
    pen(0.46, 1.2, [9, 6])
    poly([Q(da_a, 200), Q(end + 1.2, 2000)])
    cr.stroke()
    head(Q(end + 1.35, 2160), Q(da_a, 200))
    pen(0.26, 1.0, [3, 4])
    for a, ft in ((IAF, 3000), (IF, 3000), (0, faf_ft), (mm, 50 + gs * 0.55), (thr, tch)):
        poly([Q(a, 0), Q(a, ft)])
        cr.stroke()
    # the glide-slope intercept: a lightning arrow onto the path at the FAF
    pen(0.75, 1.2)
    zz = [Q(-0.95, faf_ft - 900), Q(-0.40, faf_ft - 560), Q(-0.62, faf_ft - 420), Q(-0.08, faf_ft - 60)]
    poly(zz)
    cr.stroke()
    head(Q(0, faf_ft - 8), zz[-2], 8.0)
    pen(0.75, 1.3)
    x, y = Q(IF, 3000)
    triangle((x, y), 6.0)

    r = cv.dist(*C)
    L.put(fade=smoothstep(0.62 * m, 0.80 * m, r) * cv.calm)
    mc, _ = mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(mc, cv.mark)


# ---- collections (PROMPT 3.5) and the registry ------------------------------
# What a design draws with, per collection. The mark is gold in three and
# rose in the pink one, where gold would not show.
PALETTES = {
    "dark": {"field": BG, "ink": GOLD, "dot": BORDER, "dot_gain": 1.0,
             "text": TEXT, "sec": SEC, "muted": MUTED, "budget": 0.030},
    "white": {"field": "#eef3fc", "ink": "#7b8aa3", "dot": "#d2dcec", "dot_gain": 1.0,
              "text": "#1f1f1f", "sec": "#444746", "muted": "#5f6368", "budget": None},
    "blue": {"field": PAPER, "ink": "#ffffff", "dot": "#ffffff", "dot_gain": 0.20,
             "text": "#ffffff", "sec": "#ffffff", "muted": "#ffffff", "budget": 0.110},
    "pink": {"field": "#fbe9ef", "ink": "#d68aa8", "dot": "#e9b7c9", "dot_gain": 0.9,
             "text": "#4a3640", "sec": "#6b525e", "muted": "#735a66", "budget": None},
}
MARK = {"dark": GOLD, "white": GOLD, "blue": GOLD, "pink": "#d6457f"}

# name, function, field, brightness budget, and whether it is drawn again in
# the white, the blue and the pink collection (a design that is its own colour is not)
_BASE = [
    ("01-sharp-gold", d_sharp_gold, BG, 0.030, True),
    ("02-lockup", d_lockup, BG, 0.030, True),
    ("03-echo", d_echo, BG, 0.030, True),
    ("04-contour", d_contour, BG, 0.030, True),
    ("05-fleet", d_fleet, BG, 0.030, True),
    ("06-construction", d_construction, BG, 0.030, False),
    ("07-macro", d_macro, BG, 0.030, True),
    ("08-blueprint", d_blueprint, PAPER, 0.110, False),
    ("09-aurora", d_aurora, "#0e1420", 0.060, False),
    ("10-daylight", d_daylight, "#eef3fc", None, False),
    ("11-flow", d_flow, BG, 0.030, True),
    ("12-ridge", d_ridge, BG, 0.030, True),
    ("13-wake", d_wake, BG, 0.030, True),
    ("14-horizon", d_horizon, BG, 0.030, True),
    ("15-prism", d_prism, "#0e1420", 0.060, False),
    ("16-graph", d_graph, "#eef3fc", None, False),
    ("17-dial", d_dial, BG, 0.030, True),
    ("18-lattice", d_lattice, BG, 0.030, True),
    ("19-meridian", d_meridian, BG, 0.030, True),
    ("20-pulse", d_pulse, BG, 0.030, True),
    ("21-helix", d_helix, BG, 0.030, True),
    ("22-series", d_series, BG, 0.030, True),
    ("23-carrier", d_carrier, BG, 0.030, True),
    ("24-cells", d_cells, BG, 0.030, True),
    ("25-constellation", d_constellation, BG, 0.030, True),
    ("26-sonogram", d_sonogram, BG, 0.030, True),
    ("27-tomograph", d_tomograph, BG, 0.030, True),
    ("28-neuron", d_neuron, BG, 0.030, True),
    ("29-cipher", d_cipher, BG, 0.030, True),
    ("30-avalanche", d_avalanche, BG, 0.030, True),
    ("31-perimeter", d_perimeter, BG, 0.030, True),
    ("32-graticule", d_graticule, BG, 0.030, True),
    ("33-watershed", d_watershed, BG, 0.030, True),
    ("34-soundings", d_soundings, BG, 0.030, True),
    ("35-orbit", d_orbit, BG, 0.030, True),
    ("36-transit", d_transit, BG, 0.030, True),
    ("37-spiral", d_spiral, BG, 0.030, True),
    ("38-strata", d_strata, BG, 0.030, True),
    ("39-seismogram", d_seismogram, BG, 0.030, True),
    ("40-crystal", d_crystal, BG, 0.030, True),
    ("41-ring", d_ring, BG, 0.030, True),
    ("42-orbital", d_orbital, BG, 0.030, True),
    ("43-spectrum", d_spectrum, BG, 0.030, True),
    ("44-epicycles", d_epicycles, BG, 0.030, True),
    ("45-escape", d_escape, BG, 0.030, True),
    ("46-voronoi", d_voronoi, BG, 0.030, True),
    ("47-gates", d_gates, BG, 0.030, True),
    ("48-karnaugh", d_karnaugh, BG, 0.030, True),
    ("49-automaton", d_automaton, BG, 0.030, True),
    ("50-locus", d_locus, BG, 0.030, True),
    ("51-gamut", d_gamut, BG, 0.060, False),
    ("52-observer", d_observer, BG, 0.030, True),
    ("53-board", d_board, BG, 0.030, True),
    ("54-polyhedra", d_polyhedra, BG, 0.030, True),
    ("55-billiards", d_billiards, BG, 0.030, True),
    ("56-threephase", d_threephase, BG, 0.030, True),
    ("57-gears", d_gears, BG, 0.030, True),
    ("58-candles", d_candles, BG, 0.030, True),
    ("59-routes", d_routes, BG, 0.030, True),
    ("60-pivots", d_pivots, BG, 0.030, True),
    ("61-approach", d_approach, BG, 0.030, True),
]
GROUPS = {"medical": ["20-pulse", "21-helix", "22-series", "26-sonogram", "27-tomograph", "28-neuron"],
          "telecom": ["23-carrier", "24-cells", "25-constellation"],
          "security": ["29-cipher", "30-avalanche", "31-perimeter"],
          "geography": ["32-graticule", "33-watershed", "34-soundings"],
          "space": ["35-orbit", "36-transit", "37-spiral"],
          "geology": ["38-strata", "39-seismogram", "40-crystal"],
          "chemistry": ["41-ring", "42-orbital", "43-spectrum"],
          "maths": ["44-epicycles", "45-escape", "46-voronoi"],
          "logic": ["47-gates", "48-karnaugh", "49-automaton"],
          "colour": ["50-locus", "51-gamut", "52-observer"],
          "gaming": ["53-board", "54-polyhedra", "55-billiards"],
          "industry": ["56-threephase", "57-gears", "58-candles", "59-routes", "60-pivots", "61-approach"]}

# (file stem, function, field, budget, collection): the dark collection keeps
# the plain names, the others carry theirs
DESIGNS = [("carino-" + n, fn, field, budget, "dark") for n, fn, field, budget, _ in _BASE]
for _pal in ("white", "blue", "pink"):
    DESIGNS += [(f"carino-{_pal}-{n}", fn, PALETTES[_pal]["field"], PALETTES[_pal]["budget"], _pal)
                for n, fn, _, _, versions in _BASE if versions]


# ---- encode, save, check ----------------------------------------------------
def design(name):
    return next(d for d in DESIGNS if d[0] == name)


def render(name, W, H):
    """One design at one canvas: (uint8 HxWx3, meta). Deterministic."""
    _, fn, field, _, pal = design(name)
    cv = Canvas(W, H, field, pal)
    fn(cv)
    v = l2s(cv.img) * 255.0
    rng = np.random.default_rng(zlib.crc32(f"{name}:{W}x{H}".encode()))
    t = rng.random((H, W), dtype=np.float32) + rng.random((H, W), dtype=np.float32) - 1.0   # triangular, +/-1 LSB
    t *= (cv.exact < 0.999)
    out = np.clip(np.floor(v + 0.5 + t[..., None]), 0, 255).astype(np.uint8)
    return out, cv.meta


def save(arr, path, level=9):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    info = PngImagePlugin.PngInfo()
    info.add(b"sRGB", b"\x00")
    Image.fromarray(arr, "RGB").save(path, "PNG", pnginfo=info, compress_level=level)


def file_sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def pixel_sha(arr):
    return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()


def luminance(arr):
    return float((s2l(arr.astype(np.float32) / 255.0) @ np.array([0.2126, 0.7152, 0.0722], np.float32)).mean())


def manifest_path(out):
    return os.path.join(out, "manifest.json")


def load_manifest(out):
    try:
        with open(manifest_path(out)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def screens():
    """The connected screens as (output, width, height), as they are seen:
    a rotated screen reports its size turned."""
    try:
        mons = json.loads(subprocess.run(["hyprctl", "monitors", "-j"], capture_output=True, text=True, timeout=5).stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    out = []
    for mon in mons:
        w, h = mon["width"], mon["height"]
        if mon.get("transform", 0) % 2:
            w, h = h, w
        out.append((mon["name"], w, h))
    return out


def check(out):
    """PROMPT.md section 9. Prints one line per failure and the totals."""
    man = load_manifest(out)
    passed = failed = 0
    for key in sorted(man):
        entry = man[key]
        name, (W, H) = entry["name"], entry["size"]
        _, _, field, budget, pal = design(name)
        gold = np.array(rgb8(MARK[pal]), np.uint8)      # the collection's mark colour
        path = os.path.join(out, key)
        results = []
        im = Image.open(path)
        results.append(("1 size and mode", im.size == (W, H) and im.mode == "RGB", f"{im.size} {im.mode}"))
        arr = np.asarray(im.convert("RGB"))
        mk = entry["meta"].get("mark")
        if mk and mk["solid"]:
            class Box:          # the mark's coverage again, straight from the SVG
                pass
            box = Box()
            box.W, box.H, box.meta = W, H, {}
            cov, _ = mark_cov(box, mk["x"] + mk["m"] / 2, mk["y"] + mk["m"] / 2, mk["m"])
            full = cov >= 1.0
            wrong = int((arr[full] != gold).any(axis=1).sum())
            results.append(("2 mark is exactly the collection's mark colour", wrong == 0 and full.any(), f"{wrong} of {int(full.sum())} pixels differ"))
            x0, y0 = int(max(0, math.floor(mk["x"]))), int(max(0, math.floor(mk["y"])))
            x1, y1 = int(min(W, math.ceil(mk["x"] + mk["m"]))), int(min(H, math.ceil(mk["y"] + mk["m"])))
            g = (arr[y0:y1, x0:x1] == gold).all(axis=2)
            ys, xs = np.where(g)
            got = (x0 + xs.min(), x0 + xs.max() + 1, y0 + ys.min(), y0 + ys.max() + 1)
            want = (mk["x"] + INK[0] / 100 * mk["m"], mk["x"] + INK[1] / 100 * mk["m"],
                    mk["y"] + INK[2] / 100 * mk["m"], mk["y"] + INK[3] / 100 * mk["m"])
            off = max(abs(a - b) for a, b in zip(got, want))
            results.append(("3 mark's ink box", off <= 2.0, f"off by {off:.2f} px"))
        lum = luminance(arr)
        ok = lum >= 0.80 if budget is None else lum <= budget
        results.append(("4 brightness budget", ok, f"mean luminance {lum:.4f}"))
        band = arr[: max(1, int(0.04 * H))].astype(np.int32) - np.array(rgb8(field), np.int32)
        results.append(("5 top band is calm", int(band.max()) <= 40, f"{int(band.max())} levels over the field"))
        keep = np.ones((H, W - 1), bool)
        if mk:
            xa, xb = int(max(0, mk["x"])), int(min(W - 1, mk["x"] + mk["m"]))
            ya, yb = int(max(0, mk["y"])), int(min(H, mk["y"] + mk["m"]))
            keep[ya:yb, xa:xb] = False
        differ = (arr[:, 1:] != arr[:, :-1]).any(axis=2)[keep].mean()
        results.append(("6 dither is present", differ >= 0.20, f"{differ:.2f} of adjacent pairs differ"))
        again, _ = render(name, W, H)
        same = pixel_sha(again) == entry["pixels"] and file_sha(path) == entry["sha256"] and pixel_sha(arr) == entry["pixels"]
        results.append(("7 renders the same again", same, "pixels or file changed"))
        for label, ok, detail in results:
            passed += ok
            failed += not ok
            if not ok:
                print(f"FAIL  {key}  {label}: {detail}")
    print(f"{len(man)} files, {passed + failed} checks: {passed} passed, {failed} failed")
    return failed == 0


def sheet(out, size=None, pal="dark"):
    """out/preview.jpg: one collection at one canvas (the first rendered, or size), numbered."""
    man = load_manifest(out)
    sizes = sorted({tuple(e["size"]) for e in man.values()}, key=lambda wh: CANVASES.index(wh) if wh in CANVASES else 99)
    if not sizes:
        return None
    W, H = size or sizes[0]
    names = [d[0] for d in DESIGNS if d[4] == pal and f"{W}x{H}/{d[0]}.png" in man]
    if not names:
        return None
    cols = 2 if W >= H else 5
    tw = 1200 if W >= H else 480
    th = round(tw * H / W)
    gap, cap = 18, 44
    rows = math.ceil(len(names) / cols)
    page = Image.new("RGB", (cols * tw + (cols + 1) * gap, rows * (th + cap) + (rows + 1) * gap), rgb8("#141414"))
    for i, name in enumerate(names):
        x, y = gap + (i % cols) * (tw + gap), gap + (i // cols) * (th + cap + gap)
        tile = Image.open(os.path.join(out, f"{W}x{H}", name + ".png")).resize((tw, th), Image.LANCZOS)
        page.paste(tile, (x, y))
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, tw, cap)
        cr = cairo.Context(surf)
        cr.set_source_rgb(*(v / 255 for v in rgb8("#141414")))
        cr.paint()
        label = name.replace("carino-", "").replace(pal + "-", "")
        Text(label.replace("-", "  ", 1).replace("-", " ").upper(), MONO, 17, 500, 0.12).path(cr, 2, 29)
        cr.set_source_rgb(*(v / 255 for v in rgb8(SEC)))
        cr.fill()
        surf.flush()
        lab = np.frombuffer(surf.get_data(), np.uint8).reshape(cap, tw, 4)[..., 2::-1]
        page.paste(Image.fromarray(np.ascontiguousarray(lab), "RGB"), (x, y + th))
    tag = "" if pal == "dark" else "-" + pal
    path = os.path.join(out, f"preview{tag}.jpg" if W >= H else f"preview{tag}-portrait.jpg")
    page.save(path, "JPEG", quality=90, subsampling=0)
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="", help="comma-separated names, parts of names, or a group: " + ", ".join(GROUPS))
    ap.add_argument("--collection", default="", choices=["", "dark", "white", "blue", "pink", "all"],
                    help="one collection (default: all of them; --install: dark)")
    ap.add_argument("--size", action="append", default=[], help="WxH; repeatable")
    ap.add_argument("--screens", action="store_true", help="the connected screens' sizes instead of the canvas list")
    ap.add_argument("--install", action="store_true", help="copy each screen's set into ~/Pictures/Wallpapers/<OUTPUT>/")
    ap.add_argument("--check", action="store_true", help="run the acceptance checks on what is in --out")
    ap.add_argument("--sheet", action="store_true", help="write the contact sheets")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--fast", action="store_true", help="light PNG compression, for previews")
    args = ap.parse_args()

    if args.check:
        sys.exit(0 if check(args.out) else 1)
    if args.sheet:
        for pal in PALETTES:
            for size in ((3440, 1440), (1080, 1920)):
                if any(tuple(e["size"]) == size for e in load_manifest(args.out).values()):
                    made = sheet(args.out, size, pal)
                    if made:
                        print(made)
        return

    live = screens() if (args.screens or args.install) else []
    if (args.screens or args.install) and not live:
        sys.exit("no screens found (is Hyprland running?)")
    sizes = [tuple(int(v) for v in s.lower().split("x")) for s in args.size]
    sizes = sizes or (sorted({(w, h) for _, w, h in live}, reverse=True) if live else CANVASES)
    want = [w for w in args.only.split(",") if w]
    want = [n for w in want for n in GROUPS.get(w, [w])]
    pal = args.collection or ("dark" if args.install else "all")
    names = [d[0] for d in DESIGNS if (pal == "all" or d[4] == pal) and (not want or any(w in d[0] for w in want))]
    man = load_manifest(args.out)
    for W, H in sizes:
        for name in names:
            t0 = time.time()
            arr, meta = render(name, W, H)
            key = f"{W}x{H}/{name}.png"
            path = os.path.join(args.out, key)
            save(arr, path, 3 if args.fast else 9)
            man[key] = {"name": name, "size": [W, H], "sha256": file_sha(path), "pixels": pixel_sha(arr),
                        "luminance": round(luminance(arr), 5), "meta": meta}
            print(f"{key}  {time.time() - t0:.1f}s  {os.path.getsize(path) / 1e6:.2f} MB")
    with open(manifest_path(args.out), "w") as f:
        json.dump(man, f, indent=1, sort_keys=True)
    if args.install:
        import shutil
        for output, w, h in live:
            dest = os.path.expanduser(f"~/Pictures/Wallpapers/{output}")
            os.makedirs(dest, exist_ok=True)
            for name in names:
                shutil.copy2(os.path.join(args.out, f"{w}x{h}", name + ".png"), os.path.join(dest, name + ".png"))
            print(f"{output}: {len(names)} files -> {dest}")


if __name__ == "__main__":
    main()
