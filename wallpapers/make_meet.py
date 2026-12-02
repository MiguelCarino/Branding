#!/usr/bin/env python3
"""Carino Systems video-call backgrounds (Google Meet, and any app that takes a 16:9 image).

    make_meet.py                 every background -> out/meet/
    make_meet.py --size 1280x720 another canvas (repeatable; default 1920x1080)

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


def _field(cv):
    """The collection's field, lit round the head and shoulders."""
    cv.F = (0.5 * cv.W, 0.58 * cv.H)
    W.gold_field(cv, cv.F, sigma=0.70)


def _corner_lockup(cv, side):
    """The lockup in an upper corner with the URL under it, on a 5.5 % margin."""
    m = 0.082 * cv.H
    width = W.lockup_width(m)
    mx, cy = 0.055 * cv.W, 0.085 * cv.H + W.RO / 100 * m
    x0 = mx if side == "left" else cv.W - mx - width
    W.lockup(cv, x0, cy, m, cv.P["text"])
    url = Text("carino.systems", MONO, 0.20 * m, 500, 0.16)
    base = cy + W.RO / 100 * m + 0.42 * m
    ux, anchor = (x0, "l") if side == "left" else (x0 + width, "r")
    cv.over(cv.mask(lambda cr: (url.path(cr, ux, base, anchor), cr.fill())), cv.P["muted"])
    return x0, width


def _edge_dots(cv, side):
    """The site's dot grid on the far side from the lockup, gone well before the person."""
    edge = cv.x if side == "left" else cv.W - cv.x          # distance from the dots' edge
    fade = 1 - smoothstep(0.08 * cv.W, 0.30 * cv.W, edge)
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
    """The mark at the right edge with its echo rings; the lockup upper left."""
    _field(cv)
    m = 0.36 * cv.H
    C = (cv.W - 0.055 * cv.W - (W.INK[1] - W.CX) / 100 * m, 0.60 * cv.H)   # tips on the margin
    # rings only where they stay off the person: fade them out toward the middle
    keep = smoothstep(0.62 * cv.W, 0.80 * cv.W, cv.x) * np.ones_like(cv.y)
    W.echo(cv, C, m, cv.ink, strength=0.9 if cv.pal == "dark" else 0.75,
           sheen=cv.pal == "dark", fade=keep)
    cov, _ = W.mark_cov(cv, C[0], C[1], m, "ring")
    cv.solid(cov, GOLD)
    _corner_lockup(cv, "left")


def m_mark(cv):
    """Quietest: the mark alone, upper right, and the URL under it."""
    _field(cv)
    _edge_dots(cv, "left")
    m = 0.15 * cv.H
    x, y = cv.W - 0.055 * cv.W - m / 2, 0.075 * cv.H + m / 2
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
    ap.add_argument("--size", action="append", default=[], help="WxH; repeatable (default 1920x1080)")
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()
    sizes = [tuple(int(v) for v in s.lower().split("x")) for s in args.size] or [(1920, 1080)]
    for w, h in sizes:
        for pal in ("dark", "blue", "white"):
            for name, fn in DESIGNS:
                stem = f"carino-meet-{name}" if pal == "dark" else f"carino-meet-{pal}-{name}"
                path = os.path.join(args.out, f"{w}x{h}", stem + ".png")
                W.save(render(fn, pal, w, h, f"{stem}:{w}x{h}"), path)
                print(path)


if __name__ == "__main__":
    main()
