#!/usr/bin/env python3
"""Carino Systems wallpapers: the implementation of PROMPT.md, in this folder.

    make_wallpapers.py                      every design at every canvas -> out/<W>x<H>/
    make_wallpapers.py --only echo,fleet    some designs (a name, part of one, or a group:
                                            medical, telecom)
    make_wallpapers.py --collection white   one collection: dark, white or blue (default: all;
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
        return min(1.0, 1.9 * alpha) if self.pal == "white" else min(0.90, 1.5 * alpha)

    def glow(self, cov, amount):
        """Light on the field: gold on black, a little white on the blue
        paper, and none on white paper, which cannot be lit."""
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
    if cv.pal == "white":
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
    cv.solid(cov, GOLD)
    cv.solid(gold, GOLD)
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
    cv.solid(cov, GOLD)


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
    cv.solid(cov, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(cov, GOLD)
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
    cv.solid(cov, GOLD)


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
    cv.over(cov * cv.calm, GOLD, {"dark": css(MACRO_TONE, GOLD), "white": 0.12, "blue": 0.0}[cv.pal])
    small = np.clip(0.5 + 1.25 * u - d, 0, 1) * cv.calm
    cv.over(small * ~inside * (1 - smoothstep(0.50 * cv.s, 1.60 * cv.s, r)), cv.P["dot"], cv.dot_gain)
    big = 2.5 * u if cv.pal == "dark" else 3.4 * u      # on paper the print is heavier, and solid
    cv.over(np.clip(0.5 + big - d, 0, 1) * cv.calm * inside, GOLD, css(0.80, GOLD) if cv.pal == "dark" else 1.0)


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
    cv.solid(cov, GOLD)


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
    cv.solid(cov, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(cov, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(cov, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(mc, GOLD)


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
    cv.solid(mc, GOLD)


# ---- collections (PROMPT 3.5) and the registry ------------------------------
# What a design draws with, per collection. The mark is gold in all three.
PALETTES = {
    "dark": {"field": BG, "ink": GOLD, "dot": BORDER, "dot_gain": 1.0,
             "text": TEXT, "sec": SEC, "muted": MUTED, "budget": 0.030},
    "white": {"field": "#eef3fc", "ink": "#7b8aa3", "dot": "#d2dcec", "dot_gain": 1.0,
              "text": "#1f1f1f", "sec": "#444746", "muted": "#5f6368", "budget": None},
    "blue": {"field": PAPER, "ink": "#ffffff", "dot": "#ffffff", "dot_gain": 0.20,
             "text": "#ffffff", "sec": "#ffffff", "muted": "#ffffff", "budget": 0.110},
}

# name, function, field, brightness budget, and whether it is drawn again in
# the white and the blue collection (a design that is its own colour is not)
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
]
GROUPS = {"medical": ["20-pulse", "21-helix", "22-series"],
          "telecom": ["23-carrier", "24-cells", "25-constellation"]}

# (file stem, function, field, budget, collection): the dark collection keeps
# the plain names, the other two carry theirs
DESIGNS = [("carino-" + n, fn, field, budget, "dark") for n, fn, field, budget, _ in _BASE]
for _pal in ("white", "blue"):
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
    gold = np.array(rgb8(GOLD), np.uint8)
    passed = failed = 0
    for key in sorted(man):
        entry = man[key]
        name, (W, H) = entry["name"], entry["size"]
        _, _, field, budget, _ = design(name)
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
            results.append(("2 mark is exactly #eab308", wrong == 0 and full.any(), f"{wrong} of {int(full.sum())} pixels differ"))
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
    ap.add_argument("--only", default="", help="comma-separated names, parts of names, or the groups medical, telecom")
    ap.add_argument("--collection", default="", choices=["", "dark", "white", "blue", "all"],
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
