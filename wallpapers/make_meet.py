#!/usr/bin/env python3
"""Carino Systems video-call backgrounds (Google Meet, and any app that takes an image).

    make_meet.py                 every background at every canvas -> out/meet/<W>x<H>/
    make_meet.py --size 1280x720 one canvas instead (repeatable)
    make_meet.py --mirrored      only the mirrored copies -> out/meet-mirrored/<W>x<H>/

Mirrored copies are flipped left to right, text included. Use one only if
the people on the call (not your own preview) see the logo backwards: Google
Meet, Zoom and Teams flip only your self-view, so with them the normal image
is right and a mirrored one would reach everyone else backwards. Some webcam
apps and virtual cameras (OBS with a mirror filter, some vendor utilities)
do flip what they send; those need the mirrored copy.

Canvases: Meet's own 16:9 (1280x720 to 3840x2160), 4:3 and 16:10 laptops and
tablets, ultrawides, and phones held upright or sideways (Meet on Android and
iOS fills the whole screen behind you). Pick the one that matches your screen
or camera; Meet crops anything else to fit.

The person sits in the middle of the frame, so the middle stays clear: the
lockup and the line work keep to the upper corners and the edges, and the
bottom-left corner, where Meet prints your name, stays empty. Meet shows the
image unmirrored to everyone else; only your own self-view is flipped.

Built on make_wallpapers.py (same field, mark, lockup, dither and palettes), so
everything about the brand is still read from ../marks and ../fonts.

Pango does not load .woff2, so the brand fonts must be installed as .ttf first,
or the type silently falls back. In a Fedora container, from Branding/:

    podman run --rm -v "$PWD":/b:Z -w /b/wallpapers fedora sh -c '
      dnf -y -q install python3-numpy python3-cairo python3-gobject pango librsvg2 \\
        python3-pillow python3-fonttools python3-brotli &&
      mkdir -p /usr/share/fonts/carino && for f in /b/fonts/RedHatDisplay-900-latin.woff2 \\
        /b/fonts/IBMPlexMono-*-latin.woff2; do python3 -m fontTools.ttLib.woff2 decompress \\
        -o /usr/share/fonts/carino/$(basename $f .woff2).ttf $f; done &&
      fc-cache -f && python3 make_meet.py'
"""
import argparse
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_wallpapers as W    # noqa: E402
from make_wallpapers import Canvas, Text, MONO, GOLD, PALETTES, smoothstep   # noqa: E402

OUT = os.path.join(W.OUT, "meet")
OUT_MIRRORED = os.path.join(W.OUT, "meet-mirrored")

# every canvas the desktop set has, plus what calls, laptops, tablets and phones use
CANVASES = [
    # 16:9: Meet's recommended shape, and most cameras and laptops
    (1280, 720), (1366, 768), (1600, 900), (1920, 1080), (2560, 1440), (3840, 2160),
    # 16:10 and 3:2 laptops, 4:3 tablets and webcams
    (1280, 800), (1920, 1200), (2560, 1600), (2880, 1800), (2256, 1504), (3000, 2000),
    (1024, 768), (1440, 1080), (2048, 1536), (2732, 2048),
    # ultrawide
    (2560, 1080), (3440, 1440), (5120, 1440),
    # phones and tablets upright
    (720, 1280), (1080, 1920), (1080, 2340), (1080, 2400), (1170, 2532), (1179, 2556),
    (1290, 2796), (1440, 3200), (1536, 2048), (2048, 2732), (1080, 1080),
    # phones sideways
    (2340, 1080), (2400, 1080), (2532, 1170), (2796, 1290),
]


def _portrait(cv):
    return cv.H > cv.W


def _margins(cv):
    """Side margin and top margin, in px: room for a phone's status bar and notch upright."""
    if _portrait(cv):
        return 0.075 * cv.W, 0.065 * cv.H
    return 0.055 * cv.W, 0.085 * cv.H


def _field(cv):
    """The collection's field, lit round the head and shoulders."""
    cv.F = (0.5 * cv.W, (0.50 if _portrait(cv) else 0.58) * cv.H)
    W.gold_field(cv, cv.F, sigma=0.70)


def _corner_lockup(cv, side):
    """The lockup in an upper corner with the URL under it. Its height follows
    the short side, and it never takes more than 40 % of the width (58 %
    on a phone held upright, where the top is free)."""
    k = W.lockup_width(1.0)
    if _portrait(cv):            # a phone held upright: the lockup across most of the top
        m = 0.58 * cv.W / k
    else:
        m = min(0.082 * min(cv.H, 0.75 * cv.W), 0.40 * cv.W / k)
    width = k * m
    mx, my = _margins(cv)
    cy = my + W.RO / 100 * m
    x0 = mx if side == "left" else cv.W - mx - width
    W.lockup(cv, x0, cy, m, cv.P["text"])
    url = Text("carino.systems", MONO, 0.20 * m, 500, 0.16)
    base = cy + W.RO / 100 * m + 0.42 * m
    ux, anchor = (x0, "l") if side == "left" else (x0 + width, "r")
    cv.over(cv.mask(lambda cr: (url.path(cr, ux, base, anchor), cr.fill())), cv.P["muted"])


def _edge_dots(cv, side):
    """The site's dot grid on the far side from the lockup, gone well before the person."""
    edge = cv.x if side == "left" else cv.W - cv.x          # distance from the dots' edge
    reach = 0.18 if _portrait(cv) else 0.30
    fade = 1 - smoothstep(0.3 * reach * cv.W, reach * cv.W, edge)
    fade = fade * smoothstep(0.0, 0.25 * cv.H, cv.y) * (1 - smoothstep(0.80 * cv.H, cv.H, cv.y))
    cv.dots((0, 0), 36 * cv.u, 1.3 * cv.u, fade)


def m_lockup_left(cv):
    _field(cv)
    _edge_dots(cv, "right")
    _corner_lockup(cv, "left")


def m_lockup_right(cv):
    _field(cv)
    _edge_dots(cv, "left")
    _corner_lockup(cv, "right")


def m_echo(cv):
    """The mark at the right edge with its echo rings; the lockup upper left.
    Upright, the shoulders fill the bottom, so the mark rises beside the head."""
    _field(cv)
    mx, _ = _margins(cv)
    if _portrait(cv):
        m, cyf = 0.30 * cv.W, 0.36
    else:
        m, cyf = 0.36 * min(cv.H, 0.75 * cv.W), 0.60
    C = (cv.W - mx - (W.INK[1] - W.CX) / 100 * m, cyf * cv.H)   # tips on the margin
    # rings only where they stay off the person: fade them out toward the middle
    lo = C[0] - 1.1 * W.RO / 100 * m
    keep = smoothstep(lo - 0.18 * cv.W, lo, cv.x) * np.ones_like(cv.y)
    W.echo(cv, C, m, cv.ink, strength=0.9 if cv.pal == "dark" else 0.75,
           sheen=cv.pal == "dark", fade=keep)
    cov, _ = W.mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(cov, GOLD)
    _corner_lockup(cv, "left")


def m_mark(cv):
    """Quietest: the mark alone, upper right, and the URL under it."""
    _field(cv)
    _edge_dots(cv, "left")
    mx, my = _margins(cv)
    m = (0.20 * cv.W) if _portrait(cv) else 0.15 * min(cv.H, 0.75 * cv.W)
    x, y = cv.W - mx - m / 2, my - 0.07 * m + m / 2
    cov, _ = W.mark_cov(cv, x, y, m)
    cv.solid(cov, GOLD)
    url = Text("carino.systems", MONO, 0.11 * m, 500, 0.16)
    right = x + (W.INK[1] / 100 - 0.5) * m
    cv.over(cv.mask(lambda cr: (url.path(cr, right, y + 0.62 * m, "r"), cr.fill())), cv.P["muted"])


DESIGNS = [("01-lockup-left", m_lockup_left), ("02-lockup-right", m_lockup_right),
           ("03-echo", m_echo), ("04-mark", m_mark)]


def render(fn, pal, w, h, seed):
    cv = Canvas(w, h, PALETTES[pal]["field"], pal)
    fn(cv)
    v = W.l2s(cv.img) * 255.0
    rng = np.random.default_rng(W.zlib.crc32(seed.encode()))
    t = rng.random((h, w), dtype=np.float32) + rng.random((h, w), dtype=np.float32) - 1.0
    t *= (cv.exact < 0.999)
    return np.clip(np.floor(v + 0.5 + t[..., None]), 0, 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", action="append", default=[], help="WxH; repeatable (default: every canvas)")
    ap.add_argument("--mirrored", action="store_true", help="only the mirrored copies")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--out-mirrored", default=OUT_MIRRORED)
    args = ap.parse_args()
    sizes = [tuple(int(v) for v in s.lower().split("x")) for s in args.size] or CANVASES
    for w, h in sizes:
        for pal in ("dark", "blue", "white"):
            for name, fn in DESIGNS:
                stem = f"carino-meet-{name}" if pal == "dark" else f"carino-meet-{pal}-{name}"
                img = render(fn, pal, w, h, f"{stem}:{w}x{h}")
                outs = [] if args.mirrored else [(os.path.join(args.out, f"{w}x{h}", stem + ".png"), img)]
                outs.append((os.path.join(args.out_mirrored, f"{w}x{h}", stem + "-mirrored.png"),
                             np.ascontiguousarray(img[:, ::-1])))
                for path, a in outs:
                    W.save(a, path)
                    print(path, flush=True)


if __name__ == "__main__":
    main()
