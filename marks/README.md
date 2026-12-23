# The Carino marks

Every site in the fleet wears the hub's gold `C`. The hub keeps its bowl empty —
that is what makes it the parent — and every tool's bowl holds one pictogram of
the job it does: a key for Password, an eye for Retina, a clock for Time. 49 in
all: 48 tools plus the hub.

`marks.py` draws all of them. Run it and it rewrites, for every site:

| file | what it is |
|---|---|
| `<stem>.svg` | the **mark**: ring + pictogram, 100 x 100, gold on transparency |
| `<stem>.webp` | the mark at 50x50, lossless — the favicon every page links |
| `<stem>-glyph.svg` | the **glyph**: the pictogram alone, 24 grid, stroke 2, `currentColor` |
| `<stem>-color.svg` | the **colour mark**: gold ring, each part of the pictogram in the next `PALETTE` colour. For the Colourful theme and playful pages; never the favicon |
| `<stem>-moe.svg` | the **Pink Moe mark**: rose ring `#d6457f`, pictogram in `MOE_PALETTE`, one gold sparkle top right. All 49 stems, the hub included; never the favicon |

plus `sheet.html` (every mark at 128/64/32/16, the colour and moe marks at
64/32, and every glyph at 24/16, on dark and light) and `dicom-options/`.

    python3 marks.py        # needs rsvg-convert and magick for the webp;
                            # without them it writes the SVGs and leaves the webp alone
    python3 deploy.py       # run from anywhere; paths are under ~/Github
    python3 verify.py

`deploy.py` copies each mark to every path its site actually looks for one at,
plus the hub's vendored `Carino-Systems/assets/marks/` and the profile site's
`MiguelCarino/assets/`, and re-renders Fiscal's 180px `apple-touch-icon.png`.
`verify.py` follows each site's own `<link rel=icon>` and asserts the bytes at
the end of it are that site's mark, all distinct.

## The Pink Moe marks

The ring is gold in Gold & Black and Colourful. In Pink Moe
(`<html data-carino-theme="moe">`) it is rose, `#d6457f`, because gold is
1.80:1 on the moe page (`#fdf6f8`) and rose is 3.93:1. The geometry is the
same path; only the colour changes. The `<stem>-moe.svg` files are shown only
by the theme switch and moe artwork. The favicon, app icons, `logo.svg`, the
default share card and `404.html` stay gold: they are cached or scriptless and
cannot know the theme.

* **Pictogram:** painted like the colour mark, with the same per-stem starting
  offset, in `MOE_PALETTE`: wisteria `#8a5cc2`, sky `#3f86c9`, leaf `#3f9440`,
  peach `#d4663a`. None is pink, so the pictogram always separates from the
  ring. Every colour is 3.13:1 or better on the light grounds and 3.57:1 or
  better on the dark ones.
* **Sparkle:** one gold four-point glint, 9 units across, centred (89, 13),
  clear of the ring. At 28px it is a 2.5px glint; that is accepted.
* **Hub:** `carino-moe.svg` is the rose ring and the sparkle, bowl empty.
* **Not generated:** no `-moe.webp` and no moe glyph. `<stem>-glyph.svg` is
  `currentColor` and already follows the theme.
* **Deployed beside the colour mark:** `deploy.py` copies each one to its site
  as `logo-moe.svg`, next to `logo-color.svg`, to the hub's `assets/marks/` and
  to `Branding/logo-moe.svg`. The file changes nothing by itself: a site shows it
  only once it offers the theme (`data-mark-moe`). `verify.py` is unchanged; it
  checks favicons, and those stay gold.
* **Never hand-edited:** change `MOE_RING`, `MOE_PALETTE` or `MOE_DECO` in
  `marks.py` and run it again.

## The geometry

| | |
|---|---|
| ring | centre (56.03, 50), r 34.81, stroke 16.38 — the hub's, unchanged |
| bowl | clear disc of radius 26.62 |
| pictogram | drawn on a 24 grid, scaled to 40 units, centred on the ring |
| stroke | 3 grid units in the mark, 2 in the glyph |

`carino.svg` comes out byte-identical to the first file that shipped. A
pictogram stays within 2..22 of its grid, so its farthest point is 23.6 from
the centre; with half a stroke (2.5) it clears the ring by ~0.5. The mark's
stroke is heavier than the glyph's because beside a 16.38 ring a 3.3 line
reads as a hairline.

## Drawing rules

* **As few parts as the idea allows** — most are two or three.
* **At least one solid shape in each.** Lines alone dissolve at 16px; a solid
  shape keeps a silhouette. Hash, DICOM, Offline and Report are the line-only
  exceptions, because a fingerprint, a pulse, a crossed-out cloud and a check have
  no solid form. Report's check is drawn at stroke 4.2 instead of 3 to hold at 16px.
* **Drawn here from primitives**, not copied from an icon set.
* **The mark is for a dock, a hero or a share card; the glyph for anything
  text-sized.** Under about 32px the pictogram inside the ring gets small and
  the ring carries the brand alone — the glyph is what reads in a list.

## Why it replaced the first set

The first marks set one blocky character beside a smaller C (on a 6 x 10 grid
of 3.88 modules). At 16px the character was 1.24 device px per module, so a
wall of forty marks read as forty copies of one logo, and a letter said nothing
about what the tool does. Those letters are in this folder's git history.

## Pictograms worth not re-deriving

* **dicom is a pulse; ping is a beacon.** On 2026-11-06 the pulse moved from
  Ping to DICOM — a PACS's heartbeat, and the motif under its hero already —
  and Ping became a solid dot with signal arcs going out both ways, `((•))`.
  Before that DICOM was the Editor's chest film with a second behind it
  (`stacked-films`). Every candidate tried for DICOM —
  stack with a cross, CT scanner, bone, head slices, workstation, slice series,
  skull — is in `dicom-options/` with its own sheet. The CT scanner read as a
  goblet face-on and a `£` from the side; head slices read as a `0`; a skull
  says poison.
* **currency is a `$`.** A banknote and a coin stack were tried; the coin stack
  reads as a database cylinder.
* **cybercity has a spire.** Plain towers read as Stocks' bar chart.
* **teleprompter is lines with an `A`**, not an up arrow.

## Desktop apps

Carino-DICOM, DICOM-editor and Retina each have a `desktop/assets/make_icon.py`.
They no longer draw the mark: `deploy.py` puts the mark there as `logo.svg`,
and the script rasterises it (with `rsvg-convert`) into the window, tray and
`.icns`/`.ico`/Linux packaging icons. Rerun it in each repo after a deploy.
