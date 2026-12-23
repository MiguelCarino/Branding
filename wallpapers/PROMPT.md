# Carino Systems wallpapers: generation prompt

Give this whole file to whoever renders the set: a coding agent, or a person
writing the generator. It is self-contained. `make_wallpapers.py` in this
folder is the implementation of it, and the two must agree: change the prompt
first, then the code.

---

## 1. Task

Produce the Carino Systems desktop wallpapers: **sixty-one designs in four
collections (dark, white, blue and pink, section 3.5), each rendered natively
at every canvas in section 4**, as deterministic procedural images.

Write code that draws them. Do not use an image-generation model, stock art or
photographs: the mark's geometry, the hex values and the type cannot survive a
diffusion model, and everything below is specified to the unit so that it does
not have to be guessed.

The set must look like it came from the same hand as carino.systems: flat
Sharp Gold on near-black, hairlines, monospaced labels, and a great deal of
empty space. It is technical drawing, not illustration. If a design needs an
effect to look finished (bevel, lens flare, 3D, texture overlay), the design is
wrong; simplify it.

## 2. Where the images are seen

These are the facts the constraints in section 6 come from.

- They are desktop backgrounds, so they sit **behind** windows, most of them
  translucent and blurred. Blur spreads any large bright area across every
  window above it.
- A 36 px bar runs along the top of each screen, with a notch pill at its
  centre. Other systems put a taskbar at the bottom and icons down the left.
- The primary panel is HDR. SDR content is mapped into its range, so a large
  saturated or near-white field comes out glaring.
- The image reaches the panel as 8 bits per channel. Slow gradients between
  near-black values band visibly unless they are dithered.
- There are four screens of four shapes, one of them rotated to portrait, and
  they change picture together. Each design must hold on all of them.

## 3. Brand constants

Read these from their source at render time. Do not retype or approximate.

| What | Source |
|------|--------|
| The mark | `Branding/marks/carino.svg` (rasterise this file) |
| Its geometry, as numbers | `BARE_C`, `CX`, `CY` in `Branding/marks/marks.py` |
| The product pictograms | `P`, `MARKS` and `glyph_svg` in `Branding/marks/marks.py` |
| Colour tokens | `:root` in `Branding/carino-ui.css`, `Branding/carino-theme.css` |
| Fonts | `Branding/fonts/*.woff2` |

### 3.1 The mark

The path is `M 81.07 25.82 A 34.81 34.81 0 1 0 81.07 74.18`, stroke 16.38,
butt caps, no fill, in a 100 x 100 box. Everything else follows from it:

| Quantity | Value (box units) |
|----------|-------------------|
| Centre of the ring | (56.03, 50.00) |
| Centreline radius | 34.81 |
| Outer radius | 43.00 |
| Bowl radius (the clear disc inside) | 26.62 |
| Mouth | opens to the right, half-angle 44.00 degrees, so 88.00 degrees wide |
| Outer tips | (86.96, 20.13) and (86.96, 79.87) |
| Ink box | x 13.03 to 86.96, y 7.00 to 93.00: 73.93 wide, 86.00 tall |
| Ink area | 27.07 % of the box |

The ink box is centred in the 100 box horizontally to within 0.01, so the box
centre is the optical centre. Call the box's side in pixels **m**.

### 3.2 Colour

Gold theme (the default):

| Token | Value | Use here |
|-------|-------|----------|
| `--accent` Sharp Gold | `#eab308` | the mark, and nothing larger than it at full strength |
| `--bg` | `#050505` | the field |
| `--bg-elev` | `#0d0d0d` | the lifted centre of the field |
| `--border` | `#262626` | dot grids, hairline frames |
| `--text` | `#ffffff` | the word "Systems", blueprint ink |
| document body | `#e5e5e5` | dimension values, the title block |
| `--text-sec` | `#a3a3a3` | pictograms |
| `--text-muted` | `#8a8a8a` | labels, dimension lines |
| document rule | `#525252` | construction lines |

Colourful theme, dark: field `#0e1420`. Its three identity hues are blue
`#8ab4f8`, purple `#c58af9` and pink `#ff8bcb`, each mixed 60:40 with its base
(`#1a73e8`, `#8430ce`, `#c2185b`), always in that order: blue, purple, pink.
The mark stays gold.

Colourful theme, light: field `#eef3fc`, card `#ffffff`, border `#d2dcec`,
rule `#7b8aa3`, blue haze `rgb(66,133,244)`.

Pink Moe theme (the pink collection): paper `#fbe9ef`, line ink `#d68aa8`,
dots and rulings `#e9b7c9`, text `#4a3640`, `#6b525e` and `#735a66`. Its
mark is rose `#d6457f`, the ring of the `<stem>-moe.svg` marks: gold on this
paper is 1.64:1 and would not show, rose is 3.59:1.

Blueprint (Topo's `map-blue` ink): paper `#1b4f8c`, ink `#ffffff`, line ink
white at 85 %, muted ink white at 70 %, ruling white at 8 % every 20 map units
and at 20 % every 100. Zone inks, in the order of the zones in 7.8: `#f9a8d4`,
`#6ee7b7`, `#67e8f9`, `#fca5a5`, `#fcd34d`, `#fdba74`, `#bef264`, `#c4b5fd`.
Fibre `#06b6d4`, VPN tunnel `#14b8a6`.

### 3.3 Type

Red Hat Display (variable, `wght` 300 to 900) for the wordmark; IBM Plex Mono
for every label; IBM Plex Sans for device names in 7.8. Load them from
`Branding/fonts`, never substituted. Set all text as vector outlines with
hinting off.

### 3.4 The lockup

As measured off the approved banners (`carino-systems_banner_*.png`):

- the mark, box side **m**;
- then `Carino Systems` on one line in Red Hat Display 900, letter-spacing
  -0.01 em, font size **0.585 m**, "Carino" in `#eab308` and "Systems" in
  `#ffffff`, separated by one ordinary space;
- the ink of the "C" of "Carino" starts **0.363 m** to the right of the mark's
  ink;
- the cap height (0.70 em) is centred on the mark's centre line.

Its ink is 5.48 m wide.

### 3.5 Collections

A design that is line work is drawn four times, once per collection. The
geometry never changes; only what it is drawn with does. The mark is
`#eab308` in the dark, white and blue collections and rose `#d6457f` in the
pink one.

| | Dark | White | Blue | Pink |
|---|---|---|---|---|
| Field | `#050505` lifted to `#0d0d0d` (section 7) | `#eef3fc` lifted to `#ffffff` by a Gaussian of sigma `0.50 s` on the design's centre | paper `#1b4f8c`, darkened to 80 % toward the corners | `#fbe9ef` lifted to `#ffffff` by a Gaussian of sigma `0.50 s` on the design's centre |
| Mark | `#eab308` | `#eab308` | `#eab308` | `#d6457f` (3.59:1 on the field) |
| Ink (lines) | `#eab308` | `#7b8aa3` | `#ffffff` | `#d68aa8` |
| Dots and rulings | `#262626` | `#d2dcec` | `#ffffff` at 20 % | `#e9b7c9` at 90 % |
| "Systems" | `#ffffff` | `#1f1f1f` | `#ffffff` | `#4a3640` (9.51:1) |
| Pictograms | `#a3a3a3` | `#444746` | `#ffffff` | `#6b525e` (6.01:1) |
| Small text | `#8a8a8a` | `#5f6368` | `#ffffff` | `#735a66` (5.32:1) |
| Glow | gold light, added | none: paper cannot be lit | white light, three times the stated amount | none: paper cannot be lit |
| An opacity `a` in section 7 | CSS opacity of gold over black | `min(1, 1.9 a)` of the ink | `min(0.90, 1.5 a)` of the ink | `min(1, 1.9 a)` of the ink |

Every percentage in section 7 is stated for the dark collection, and the
last row turns it into the others. Grey ink on white, white ink on blue and
rose ink on pink need more coverage than gold on black to carry the same
weight.

The pink collection is the white collection's rules with its own colours:
wherever section 7 says "the white collection", "white paper" or "on
paper", the pink one does the same. Its ink is decorative line work, 2.23:1
on the field by intent; text never uses it.

Wherever section 7 or 3.4 paints the mark gold (the solid mark, "Carino" in
the lockup, the printed C of 7.7), the pink collection paints it
`#d6457f`. Gold as the dark collection's ink is another thing and is not
touched.

Two things are not ink. The echo's sheen (7.3) is only in the dark
collection, and its rings are at 85 % in the others. The printed C of
7.7 is the mark, so its dots keep the mark's colour: on paper they are
solid, radius `3.4 u`, over a tone of the mark's colour of 12 % on white
and pink and none on blue.

The designs that are their own colour have no versions: 7.6, 7.8, 7.9,
7.10, 7.15, 7.16 and 7.51. That leaves fifty-four designs in each of the
white, blue and pink collections and all sixty-one in the dark one.

The pink collection has no designs of its own yet. A seeded sparkle field,
a petal drift and a heart lattice may be added later, as new 7.x sections.

## 4. Canvases and layout system

| Canvas | Shape | Why |
|--------|-------|-----|
| 3440 x 1440 | ultrawide | primary screen |
| 2560 x 1080 | ultrawide | second screen |
| 1600 x 900 | wide | third screen |
| 1080 x 1920 | portrait | the rotated screen, as it is seen |
| 3840 x 2160 | wide | 4K UHD |
| 2560 x 1440 | wide | QHD |
| 1920 x 1080 | wide | Full HD, the most common screen |
| 1366 x 768 | wide | older laptops; the smallest canvas |
| 2560 x 1600 | wide, 16:10 | laptops |
| 1920 x 1200 | wide, 16:10 | laptops and office screens |
| 5120 x 1440 | super ultrawide, 32:9 | the widest canvas |

The first four are the owner's screens; the rest are the common sizes
elsewhere. A screen with none of these sizes gets its own render
(`--size WxH`), not the nearest one scaled.

Render each canvas natively. Never scale, stretch or crop one canvas into
another: a 1.5 px hairline must be 1.5 px on every screen.

- **Unit.** `s = min(W, H)` and `u = s / 1440`. Every length below is in `u`
  or in fractions of `s`, `W` or `H`, so a shape is the same shape on every
  screen and a wider screen simply sees more field. A stroke is never thinner
  than 0.9 px.
- **Shape class.** ultrawide: `W/H >= 2.1`. wide: `1.2 <= W/H < 2.1`.
  portrait: `W/H < 1`.
- **Focal point F.** `(0.50 W, 0.50 H)`, and `(0.50 W, 0.42 H)` in portrait,
  unless a design says otherwise. A mark "on F" has its box centre on F. Where
  a design draws rings round the mark it says "ring centre on F", and then the
  point (56.03, 50) goes there instead.
- **Top band.** Everything decorative is multiplied by
  `smoothstep(0.03 H, 0.12 H, y)`, so it fades out toward the top edge and the
  strip the bar covers holds only field.
- **Margins.** Nothing that carries meaning comes closer than `0.06 s` to an
  edge. Decoration may run off the canvas.

## 5. Render pipeline

1. **Linear light.** Composite in 32-bit float linear RGB. Convert tokens
   with the exact sRGB transfer function, piecewise, not a 2.2 power.
2. **Coverage, not supersampling.** Vector shapes are analytic coverage masks
   (cairo, best antialiasing) composited "over" in linear light. Fields,
   isolines, rings and dots are evaluated per pixel from their equations, with
   the distance to the pixel centre turned into coverage:
   `clamp(0.5 + w/2 - d, 0, 1)` for a line of width `w` px at distance `d`.
3. **The mark is rasterised from `carino.svg`**, used only as a coverage
   mask, and coloured by the pipeline. It is never redrawn from a letter.
4. **Noise is a function of design-space position**, seeded, so the same
   design shows the same field on every canvas.
5. **Percentages are CSS opacities**: what `rgba()` would give over black on
   the site. The pipeline converts each to the linear coverage that produces
   the same value, so "gold at 22 %" here looks like gold at 22 % there.
6. **Glow is light, so it is added**, not painted over, and it is stated by
   the sRGB value it produces on the field.
7. **Dot grids snap to whole pixels** (pitch and origin), so every dot is the
   same dot. The blueprint's scale is rounded down until 20 map units are a
   whole number of pixels, for the same reason.
8. **Encode once.** Linear to sRGB, then triangular-PDF dither of +/-1 LSB,
   the same value on R, G and B, added before rounding to 8 bits. No dither
   where a brand solid fully covers the pixel, so those pixels are exact.
9. **Deterministic.** The same design and canvas give the same bytes.

## 6. Rules that apply to every design

Must:

- One solid mark at most, and it is exactly the collection's mark colour
  (3.5: `#eab308`, or `#d6457f` in the pink collection) in every pixel it
  fully covers.
- Clear space: the bowl stays empty, and nothing but the field's own glow
  comes within `0.10 m` of the mark's ink. The exceptions are named: the
  drawing in 7.6, and the blueprint's ruling, which runs under the lockup as
  it does in the banners.
- Leave most of the canvas as quiet field. Only 7.8 fills its frame.
- Brightness budget, as mean relative luminance of the finished image: Gold
  designs at most 0.030, Aurora, Prism and Gamut at most 0.060, Blueprint and the
  whole blue collection at most 0.110 (the paper alone is 0.077). Daylight,
  Graph and the whole white and pink collections are light and are at least
  0.80 (the pink paper alone is 0.850).
- Text only where a design names it, and only real strings: `Carino Systems`,
  `carino.systems`, the mark's own numbers, the showcase network's own labels.

Never:

- rotate, mirror, skew, outline, bevel, shade or gradient-fill the mark, or
  redraw it as the letter C of a font;
- use the web wordmark gradient (`#fef08a` to `#b45309`) on the mark;
- use red or green as an identity colour, a photograph, a texture overlay, a
  drop shadow, a third-party logo, a slogan, or placeholder text;
- put anything pure white on a dark canvas other than the word "Systems" and
  blueprint ink.

## 7. The designs

File stem `carino-NN-name`. "The field" means `#050505` lifted to `#0d0d0d` by
a Gaussian of sigma `0.62 s` centred on F, unless stated.

### 7.1 `carino-01-sharp-gold`: the mark alone

The default. The bare C, `m = 0.34 s`, on F, on the field. Behind it a gold
haze, a Gaussian of sigma `0.30 s` centred on F that peaks at `#1c160d`.
Under everything a dot grid: `#262626` dots of radius `1.25 u` every `40 u`,
registered to F, at full strength within `0.45 s` of F and gone by `1.25 s`,
absent within `0.62 m` of F and full again by `0.90 m`. Nothing else.

### 7.2 `carino-02-lockup`: mark and wordmark

For lock screens, projectors and client machines. The lockup of 3.4, centred
on F as one object, `m = min(0.150 s, 0.78 W / 5.48)`. Under it, centred,
`carino.systems` in IBM Plex Mono 500 at `0.105 m`, letter-spacing 0.16 em,
`#8a8a8a`, its baseline `0.62 m` below the mark's centre line. Field and haze
as 7.1, the haze widened by 0.55 of the lockup's half-width. Dot grid as 7.1,
kept `0.12 m` clear of the lockup's box and full by `0.40 m`.

### 7.3 `carino-03-echo`: the C repeated outward

The mark, `m = 0.21 s`, ring centre on F (ultrawide: F at `0.42 W`). Around
it, concentric arcs with the mark's centre and the mark's own 88 degree mouth,
so their butt ends line up on two straight rays and leave a clean dark wedge
to the right.

- Radii: the first centreline is `0.115 m` outside the outer radius, and each
  gap is 1.085 times the last, until the far corner is passed.
- Width `1.5 u`, gold. Strength falls with ring number `k` as
  `0.70 exp(-k/7) + 0.05`.
- Sheen: each ring is brightest toward the upper left and dimmest opposite,
  `0.30 + 0.70 max(0, cos(phi - 225 deg))^1.5`, as a turned metal face would
  be under one light.
- In the wedge, light leaves the mouth: gold, Gaussian in angle with sigma
  12 degrees, falling with distance as `1 / (1 + (r / 0.80 s)^2)`. It is
  `#20190d` just outside the mouth and `#1b150b` half a screen height away.

### 7.4 `carino-04-contour`: the mark on a summit

A contour map in gold line. The height field is a Gaussian hill (height 1.15,
sigma `0.30 s`) under the mark plus four octaves of gradient noise (amplitude
0.90, base wavelength `0.70 s`, lacunarity 2, gain 0.42, seed 7, each octave
turned 37 degrees), so the lines are rings round the mark that loosen into
terrain further out.

- One line every 0.055 of height. Every fifth is an index line: `1.9 u` at
  70 % gold; the rest `1.2 u` at 32 %.
- Lines fade from full strength at `0.30 s` from F to 30 % at `1.3 s`. They
  are absent inside `0.52 m` of the mark's centre and full by `0.74 m`, and
  absent where the land is flatter than one level per `220 u`.
- The high ground glows gold in proportion to the hill squared, to `#1a150d`
  at the summit.
- The mark, `m = 0.17 s`, ring centre on F.

### 7.5 `carino-05-fleet`: the hub and its tools

The hub is the parent of every tool, so it sits at the centre with every
product pictogram around it. The mark, `m = 0.20 s`, ring centre `0.06 s` to
the right of F (the figure opens to the right, and this centres it). Three
orbits at `0.190 s`, `0.282 s` and `0.374 s`, each drawn as a C: a hairline
arc (`1.2 u`, gold at 22 %) with the mark's mouth. The whole figure reads as
one large C made of the fleet.

- Every stem in `MARKS` that has a pictogram in `P`, in that order, is placed
  once. They are split over the orbits in proportion to radius (42 gives 9,
  14 and 19), evenly spaced along each arc, starting at the upper tip and
  running counter-clockwise, inner orbit first.
- Each is the glyph variant (24 grid, stroke 2, round caps and joins, solid
  parts filled), `0.038 s` across, upright, in `#a3a3a3`, and the orbit line
  stops `0.031 s` short of each one's centre.

### 7.6 `carino-06-construction`: how the mark is drawn

A dimensioned drawing of the mark, `m = 0.50 s`, box centred at
`(0.40 W, 0.50 H)` on an ultrawide, `(0.44 W, 0.48 H)` on a wide and
`(0.52 W, 0.38 H)` on a portrait canvas. The mark is solid gold on top; the
construction is under it. Lines are `1.2 u`. Labels are IBM Plex Mono 500 at
`max(10 px, 13.5 u)`.

- Under the mark: the 100 x 100 box in `#262626` with 4-unit corner ticks in
  `#525252`; the horizontal and vertical centre lines through (56.03, 50),
  dash-dot, `#525252`, running 8 units past the box; the outer, centreline
  and bowl circles completed as dashes across the mouth; the two rays of the
  mouth from the centre out to radius 58; the arc between them at radius 52,
  `#8a8a8a`, with a head at each end.
- Dimensions, values in `#e5e5e5`, lines and heads in `#8a8a8a`, witness
  lines in `#525252` standing 2 units off the mark: `R 34.81` along the axis,
  through the mouth, to the centreline; `16.38` across the stroke, above the
  box; `Ø 86.00` up the left of the box, its text turned; `Ø 53.24` under the
  box; `88.0°` beside the arc; `(56.03, 50.00)` by the centre and
  `100 × 100` over the box's upper right corner, both in `#8a8a8a`.
- A title block at the lower right (centred on a portrait canvas), `#262626`
  rules, three rows: `CARINO SYSTEMS` in Red Hat Display 900 beside
  `DRAWING / THE MARK`; `PATH` and the path string in full; then `STROKE
  16.38 · BUTT`, `COLOUR #EAB308` and `1 UNIT n PX`.
- Dot grid every 10 box units, registered to the box's corner, radius
  `1.1 u`, full within `0.40 s` and gone by `1.05 s`.

### 7.7 `carino-07-macro`: the C larger than the screen

One C, `m = 1.44 H` (ultrawide) or `1.30 H` (wide), box centred at
`(0.54 W, 0.50 H)` and cropped by the canvas above and below. On a portrait
canvas `m = 1.22 W` at `(0.50 W, 0.46 H)`, so both tips stay in frame and it
still reads as a C. It is printed, not filled:

- one lattice of dots every `24 u`, registered to the ring's centre;
- a dot whose centre is inside the C is gold at 80 %, radius `2.5 u`;
- a dot outside it is `#262626`, radius `1.25 u`, fading from `0.50 s` to
  `1.60 s` from the box centre;
- under the C a flat gold tone at 5 %, which reads `#15110c`.

The field's lift has sigma `0.80 s`. There is no solid mark.

### 7.8 `carino-08-blueprint`: the network, drawn

The company banner as a wallpaper: Topo's blueprint map of the showcase
network, with the lockup.

- Paper `#1b4f8c`, darkened to 80 % toward the corners. Ruling every 20 and
  100 map units, registered to the drawing.
- The network: a core switch; a firewall and a VPN gateway; Internet and
  Remote clinic beyond them; eight zones of two devices each. Zones, in ink
  order: Medical imaging (VLAN 20: Carino DICOM gateway, PACS archive), Linux
  infrastructure (10: Fedora appliance, RHEL virtualization), Telephony (40:
  Asterisk PBX, Cisco / Avaya), Self-hosted AI (50: Cerberus LLM runtime, GPU
  inference node), End-user support (30: Linux desktop, Windows / Mac),
  Containers and web (80: OCI image, nginx 1.31.9), Security and monitoring
  (60: Topo (network docs), CVE tracking), Business systems (70: ERP /
  accounting, Databases and backup). Zone N is `10.94.N.0/24`, hosts .11 and
  .12.
- Drawn as Topo draws it. A device is a 48-unit square, radius 10, paper
  fill, white 2-unit outline (dashed for containers), Topo's own 24-grid icon
  inside, its name below in IBM Plex Sans 600 (12.5 units) and its address
  under that in IBM Plex Mono at 70 % (9.8 units), each on a paper halo. A
  zone is a dashed rounded rectangle in its ink with a 9 % wash and a name
  tab `Name · 10.94.N.0/24 · VLAN N` (11.5 units). Internet to firewall and
  firewall to core are fibre; VPN gateway to Remote clinic is the dashed
  tunnel. Labels smaller than 8 px are left out rather than drawn illegibly.
- Landscape: the authored layout, four zones above the core and four below,
  firewall and VPN gateway between the upper zones. Every device links to
  the core with a quadratic curve that leaves the device steeply and arrives
  flat at the core's side, the arrivals 4.6 units apart.
- Portrait: the zones re-laid as two columns of four, with Internet,
  firewall and core down the middle. A link leaves its device flat and turns
  into the centre column. The core's label goes beside it, and a right-hand
  zone's tab is flush with its right edge.
- Ultrawide: lockup at the left (`m = min(0.118 s, 0.30 W / 5.48)`, ink
  starting at `0.065 W`, centre line `0.50 H`), drawing fitted into x
  `0.375 W` to `0.975 W`, y `0.10 H` to `0.94 H`. Wide: lockup centred at
  `0.17 H` (`m = min(0.105 s, 0.74 W / 5.48)`), drawing fitted into x
  `0.06 W` to `0.94 W`, y `0.30 H` to `0.95 H`. Portrait: lockup at
  `0.12 H`, drawing fitted into x `0.05 W` to `0.95 W`, y `0.235 H` to
  `0.955 H`.

### 7.9 `carino-09-aurora`: the Colourful theme

Field `#0e1420`. Two curtains of light cross it, each with a firm lower edge
that rises from left to right and a long tail upward.

- The main one: its edge runs from `0.80 H` at the left to `0.40 H` at the
  right along a smoothstep, displaced by two octaves of noise (`0.085 s`).
  Above the edge the light decays as `exp(-d / 0.26 s)`; below it, as a
  Gaussian of `0.040 s`.
- The second: from `0.52 H` to `0.18 H`, 38 % as strong, tail `0.17 s`.
- Soft folds: both are multiplied by `0.84 + 0.40 n`, where `n` is noise
  `0.17 s` wide across the curtain and `1.6 s` long along it.
- Hue runs across the width: blue at 5 %, purple at 50 %, pink at 95 %.
- The light is dimmed to 35 % in a disc of sigma `0.30 s` round the mark, and
  99 % of the canvas is no brighter than `#63436a`.
- The mark, `m = 0.26 s`, gold, on F.

### 7.10 `carino-10-daylight`: the light one

For a light desktop. Field `#eef3fc`, lifted to `#ffffff` by a Gaussian of
sigma `0.50 s` on F, with the theme's blue haze at 20 % from beyond the upper
left corner. The echo of 7.3 in `#7b8aa3` at 85 %, without the sheen or the
light, and the dot grid of 7.1 in `#d2dcec`. The mark, `m = 0.26 s`, gold,
ring centre on F.

The first ten are the original set. 7.11 to 7.16 are the second set: four
more Gold designs, one more Colourful and one more light. 7.17 to 7.25 are
the third: three general ones, three medical (7.20 to 7.22) and three
telecom (7.23 to 7.25). 7.26 to 7.61 are the fourth, three to a subject:
medical (7.26 to 7.28), security (7.29 to 7.31), geography (7.32 to 7.34),
space (7.35 to 7.37), geology (7.38 to 7.40), chemistry (7.41 to 7.43),
mathematics (7.44 to 7.46), logic (7.47 to 7.49), colour (7.50 to 7.52),
gaming (7.53 to 7.55) and industry (7.56 to 7.61: energy, manufacturing,
finance, logistics, agriculture, aviation). The same rules hold for all of them.

### 7.11 `carino-11-flow`: the field parts round the mark

Streamlines of a steady flow from left to right past a cylinder, the textbook
figure, with the mark where the cylinder is. The mark, `m = 0.20 s`, ring
centre on F. Field and haze as 7.1.

- The cylinder's radius `a` is the mark's outer radius plus `0.16 m`. The
  stream function is `psi = y (1 - a^2 / r^2)`, `y` and `r` measured from F.
- One line every `22 u` of `psi`, offset by half a step so that no line lies
  on the axis or on the cylinder. Width `1.2 u`, gold at 34 %.
- Lines are absent inside `a` and full by `a + 0.03 m`, absent at the two
  still points on the axis (where the field is flatter than one level per
  `220 u`), and fade from full strength at `0.35 s` from F to 30 % at `1.3 s`.

### 7.12 `carino-12-ridge`: a range in line

Stacked profiles of one piece of terrain, front ones hiding the ones behind.
The mark, `m = 0.15 s`, ring centre at `(0.50 W, 0.25 H)`, `0.22 H` in
portrait. The field's lift is centred on the mark.

- Profiles run the full width, their base lines `18 u` apart from `0.50 H`
  down to `0.96 H`. Call a profile's place in that span `t`, 0 at the back.
- A profile rises above its base line by `0.16 s` times a Gaussian across the
  width (sigma `0.42 s`, centred) times `clamp(0.5 + 1.1 n, 0, 1)`, where `n`
  is three octaves of noise (seed 11) `0.30 s` wide, sampled at `6 t` along
  its other axis.
- Width `1.3 u`, gold, from 20 % at the back to 65 % at the front. Drawn back
  to front: each profile clears everything below it before it is drawn.
- All of it fades to 35 % beyond `1.4 s` either side of centre, from `0.5 s`.

### 7.13 `carino-13-wake`: two waves from the two ends

Each end of the C is a source, and their circles cross in front of the mouth
as two wave trains do. The mark, `m = 0.21 s`, ring centre at `0.36 W`
(`0.38 W` on a wide canvas) on F's height.

- Sources: the two ends of the mark's centreline, at radius 34.81 and the
  mouth's half-angle either side of the axis.
- Round each, circles every `20 u`, width `1.1 u`, gold at 46 %.
- They are seen only in front of the mouth: a Gaussian in angle about the
  axis, sigma 27 degrees, falling with distance as `1 / (1 + (r / 0.95 s)^2)`,
  and absent until `0.10 m` right of the mark's ink, full `0.45 m` further on.

### 7.14 `carino-14-horizon`: the mark over a floor

A floor of square tiles in one-point perspective, and the mark standing over
its horizon. The horizon is `0.14 s` below F. The mark, `m = 0.20 s`, ring
centre `0.60 m` above the horizon, on F's vertical. The field's lift is
centred on the mark.

- With `t` the distance below the horizon and `x` the distance from F's
  vertical: one set of lines where `x / (0.40 t)` is a whole number, the
  other where `2.25 s / t` is, so the tiles are square on the floor.
- Width `1.2 u`, gold at 36 %. A line is left out where its neighbours are
  closer than about 4 px. The floor fades in over the first `0.10 s` below
  the horizon and to 25 % beyond `1.5 s` either side, from `0.5 s`.
- The horizon itself: one line, `1.2 u`, gold at 55 %, Gaussian across the
  width with sigma `0.70 s`.
- Light on the horizon: gold, a Gaussian `0.50 s` wide and `0.09 s` tall,
  centred under the mark, peaking near `#20190d`.

### 7.15 `carino-15-prism`: the Colourful theme, as light

Field `#0e1420`. Three beams leave the mouth, one per identity hue, blue
uppermost, then purple, then pink. The mark, `m = 0.24 s`, gold, ring centre
on F (`0.40 W` on an ultrawide, `0.36 W` in portrait).

- Each beam is a Gaussian in angle, sigma 8.5 degrees, at -20, 0 and +20
  degrees from the axis, so neighbours blend into one fan inside the mouth's
  88 degrees.
- It begins `0.10 m` from the ring's centre, is full by `0.46 m`, and falls
  with distance as `1 / (1 + (r / 0.60 s)^2)`.
- It is light, so it is added: 24 % of each hue at its brightest.

### 7.16 `carino-16-graph`: the mark on graph paper

The second light design. Field `#eef3fc`, lifted to `#ffffff` by a Gaussian
of sigma `0.50 s` on F. The mark, `m = 0.26 s`, gold, on F.

- Ruling registered to F and snapped to whole pixels: a line every `20 u` in
  `#d2dcec` at 60 %, and every fifth in `#7b8aa3` at 40 %. Width `1.0 u`.
- Absent within `0.62 m` of F and full by `0.90 m`; full strength to `0.55 s`
  from F and 35 % by `1.30 s`.

### 7.17 `carino-17-dial`: the mark in a bezel

Three graduated rings round the mark, as on a measuring dial, each open at
the mark's own mouth. The mark, `m = 0.20 s`, ring centre on F. Field and
haze as 7.1.

- Rings at `0.21 s`, `0.31 s` and `0.43 s`, at strengths 1, 0.70 and 0.45.
- Each is a circle, `1.2 u`, at 22 %, with ticks standing outward from it: one
  every 2 degrees, `0.012 s` long, at 34 %, and one every 10 degrees,
  `0.028 s` long, at 70 %.
- Nothing is drawn inside the mouth's 88 degrees.

### 7.18 `carino-18-lattice`: isometric paper

Three families of parallel lines, 60 degrees apart, one of them vertical:
the grid an isometric drawing is made on. The mark, `m = 0.26 s`, on F.

- Lines `46 u` apart, registered to F, `1.1 u`, at 22 %.
- Absent within `0.62 m` of F and full by `0.90 m`; full strength to
  `0.40 s` and 20 % by `1.30 s`.

### 7.19 `carino-19-meridian`: the mark over a globe

The top of a sphere rising from the bottom edge, drawn as its meridians and
parallels. The sphere's radius is `1.10 s`, its top is at `0.66 H` (`0.62 H`
in portrait) and it is centred across the width. The mark, `m = 0.17 s`,
ring centre `0.30 s` above the top of the sphere.

- Orthographic. The pole leans 58 degrees from upright toward the eye, so it
  is seen a little under the limb, with the meridians meeting at it.
- A meridian and a parallel every 10 degrees, `1.2 u`, at 30 %. A line is
  left out where its neighbours are closer than about 4 px.
- The limb: one circle, `1.4 u`, at 60 %.
- All of it fades to 30 % beyond `1.5 s` either side of centre, from `0.5 s`.
- Light on the limb: a Gaussian `0.45 s` wide and `0.07 s` tall at its top.

### 7.20 `carino-20-pulse`: medical, one lead

An electrocardiogram on its chart paper, and the mark in the rest between
two beats. The mark, `m = 0.20 s`, ring centre on F.

- The trace runs the full width on the mark's axis. It stops `0.14 m` short
  of the mark's ink on the left and starts again `0.14 m` beyond it on the
  right. Width `1.8 u`, at 85 %, fading to 40 % beyond `1.6 s` from F.
- One beat every `0.62 s`. With `p` the place in a beat from 0 to 1, the
  height is a sum of Gaussians: P `+0.10` at 0.20 (sigma 0.030), Q `-0.10`
  at 0.335 (0.010), R `+1.00` at 0.36 (0.012), S `-0.20` at 0.385 (0.012),
  T `+0.24` at 0.56 (0.045). Full scale is `0.16 s`. The mark's centre is at
  `p = 0.90`.
- The paper: a ruling every `10 u` at half strength and every fifth at full,
  in the collection's dot colour, `1 u` wide, snapped to whole pixels. It is
  a band about the axis (Gaussian, sigma `0.17 s`) and absent near the mark
  as the dot grid of 7.1 is.

### 7.21 `carino-21-helix`: medical, the double helix

A double helix lying across the lower part of the canvas, its axis at
`0.70 H` (`0.72 H` in portrait). The mark, `m = 0.17 s`, ring centre at
`(0.50 W, 0.33 H)`, `0.30 H` in portrait. The field's lift is centred on the
mark.

- Two strands, `y = +/- 0.085 s sin(2 pi x / 0.42 s)`, `1.8 u`. Each runs
  from 30 % where it is behind to 85 % where it is toward the eye.
- Ten rungs to the turn, `1.1 u`, at 26 %, each stopping `3 u` short of the
  strands.
- All of it fades to 35 % beyond `1.5 s` either side of centre, from `0.5 s`.

### 7.22 `carino-22-series`: medical, an image series

A stack of images, as a study is shown, and the mark as the image on top.
Nine square frames of side `0.30 s`, corner radius `0.014 s`, `1.3 u`. The
front one is centred `0.16 s` left of F and `0.11 s` below it; each one
behind is `0.040 s` further right and `0.028 s` higher.

- The front frame is at 75 % and the last at 15 %, evenly between.
- Drawn back to front: a frame hides whatever is behind it.
- The mark, `m = 0.15 s`, centred in the front frame. The field's lift is
  centred there too.

### 7.23 `carino-23-carrier`: telecom, three ways to carry a signal

Three traces across the lower part of the canvas, at `0.56 H`, `0.70 H` and
`0.84 H`, each `0.045 s` in amplitude. The mark, `m = 0.15 s`, ring centre at
`(0.50 W, 0.27 H)`, `0.24 H` in portrait.

- Amplitude modulation: a carrier of wavelength `0.045 s` whose height is
  `0.55 + 0.45 sin` of a wave `0.60 s` long.
- Frequency modulation: the same carrier with its phase pushed by
  `5 sin` of the same long wave.
- Digital: one bit every `0.09 s`, taken from the noise (seed 5), high or
  low, with a vertical step wherever two neighbours differ.
- Width `1.4 u`, at 55 %. All of it fades to 35 % beyond `1.5 s` either side
  of centre, from `0.5 s`.

### 7.24 `carino-24-cells`: telecom, the cellular grid

Hexagonal cells, flat side up, circumradius `0.105 s`, with the mark in the
cell at F. The mark, `m = 0.17 s`, ring centre on F.

- Cell edges `1.2 u`, at 30 %.
- In every cell but the mark's: a tower, a dot of radius `2.4 u` at 80 %, and
  round it one circle of radius 0.45 of the cell's, at 14 %.
- A cell is at full strength when its centre is within `0.30 s` of F and at
  20 % by `1.30 s`.

### 7.25 `carino-25-constellation`: telecom, 256-QAM

The constellation diagram of a 256-QAM signal: sixteen by sixteen ideal
points `0.050 s` apart, centred on F, and what a receiver sees round each.
The mark, `m = 0.20 s`, ring centre on F.

- Round every ideal point, six received symbols: dots of radius `1.5 u` at
  75 %, each displaced by up to `0.012 s` in a direction and by an amount
  taken from the noise (seeds 31 to 36).
- Points nearer than `0.80 m` to F are left out.
- The two axes through F, `1.1 u`, at 22 %, as long as the diagram, absent
  near the mark as the dot grid of 7.1 is.

### 7.26 `carino-26-sonogram`: medical, an ultrasound sector scan

A convex probe's B-mode image, the fan hanging from the mark as from the
probe. The mark, `m = 0.15 s`, is the probe: the sector's apex is its ring
centre, on F's vertical, placed so that the figure, from the mark's top to the
deepest arc, is centred on F's height (on `0.45 H` in portrait). The field's
lift is centred `0.45 R1` below the apex, `R1` the deepest arc's radius.

- The sector: straight down, 34 degrees either side of the vertical. The
  image starts at the probe's face, `0.16 m` outside the mark's outer radius,
  and ends `0.66 s` from the apex (`0.72 s` in portrait). Its two edges and
  the deepest arc `1.3 u`, at 55 %; the face `2.4 u`, at 80 %.
- Echoes: speckle, short streaks across the beams. Rows `0.0075 s` deep from
  the face, each cut along its arc into cells `0.010 s` wide; one streak per
  cell, `1.3 u`, at 24 %, its place and its length (0.35 to 0.90 of the cell,
  times `1 - 0.15 d`, with `d` the depth, 0 at the face and 1 at the deepest
  arc) taken from the noise (seeds 261 to 264), and present with a chance of
  `1.3 e (1 - 0.45 d)`, at most 1, `e` the tissue's echo there: the beam
  weakens with depth, so the near field is the busiest.
- The tissue's echo: `0.22 + 0.42 (n + 0.25)`, `n` three octaves of noise
  `0.09 s` wide (seed 26). Two layers of fascia, with `x` measured from the
  apex's vertical: one `0.10 s` below the face plus
  `0.016 s sin(x / 0.13 s + 0.7)`, the other `0.40 s` below it minus
  `0.035 s cos(x / 0.20 s)`; the echo is 0.35 and 0.25 higher within
  `0.03 s` of them.
- A cyst: an ellipse of semi-axes `0.085 s` and `0.058 s`, centred `0.055 s`
  right of the axis and `0.255 s` below the face. No echoes inside it. Along
  the beams behind it the echo is multiplied by `1 + 1.1 exp(-r / 0.25 s)`,
  `r` the distance past its centre: the posterior enhancement. In a narrow
  shadow under each of its sides it is cut by 85 %.
- Specular reflectors: the two fascia as broken lines, `1.5 u`, at 55 %
  (the deep fascia at 70 % of that), each broken along its own length into
  pieces of its own: `0.006 s` to `0.022 s` long, each drawn from its start
  over 20 to 100 % of it, at 0.6 to 1.0 strength (seeds 265 and 266). Left
  out over the cyst, and cut by 85 % in its shadows.
- The cyst's wall, `1.5 u`, at 70 %, only where it faces the probe, above
  and below; it fades out at its sides (where the sine of the angle round the
  ellipse falls from 0.75 to 0.35). Broken the same way along its length but
  near whole: the anterior wall drawn over 75 to 100 % of each piece, at 70 %
  of the posterior's strength (seed 267); the posterior over 85 to 100 %
  (seed 268).
- Depth: sixteen centimetres over the image. A dot every centimetre on
  radial lines `4.25` degrees apart (every eighth of the probe's 128 beams),
  one of them the axis, radius `1.6 u`, at 40 %; at 5, 10 and 15 cm an arc
  across, `1.0 u`, at 16 %. Neither inside the cyst.
- The depth scale: a line `0.016 s` outside the right edge and parallel to
  it, from 1 cm to the deepest arc, `1.2 u`, at 55 %, with a tick standing
  outward at every centimetre from 1 to 16, `0.010 s` long and `0.020 s` at
  5, 10 and 15. The focal zone: a solid triangle
  `0.010 s` long between the edge and the scale at 7 cm, pointing at the
  edge, at 70 %.

### 7.27 `carino-27-tomograph`: medical, computed tomography

A CT gantry seen down its bore, taking one view of the mark, and beside it
the sinogram the views build up. The mark, `m = 0.16 s`, ring centre on the
gantry's isocentre G. The field's lift is centred on G.

- Layout. Landscape: room of `0.05 s` for the turning arrow, the gantry
  (`0.72 s` across), a gap of `0.16 s`, then the sinogram, `Pw` wide and
  `0.44 s` tall, with `Pw = min(1.10 s, max(0.40 s, W - 0.20 s - 0.93 s))`;
  the whole centred across the width, G on F's height and the panel centred
  on it. Portrait: G at `(0.50 W, 0.35 H)`, the panel `0.80 s` by `0.44 s`
  centred across, its top `0.15 s` below the housing.
- The gantry: the housing a circle of radius `0.36 s`, `1.4 u`, at 50 %;
  the bore `0.24 s`, `1.2 u`, at 34 %; the scan field `0.15 s`, `1.0 u`, at
  22 %, dashed every `0.012 s`.
- What it stands on, `1.2 u`, at 30 %: two legs straight down from the
  housing, 32 degrees either side of its lowest point, to a floor line
  `0.03 s` below the housing and `0.60 s` long, centred under G; and the
  patient table end on in the bore, a rectangle `0.30 s` wide and `0.014 s`
  deep, its top `0.165 s` below G.
- The source at radius `0.32 s`, at 195 degrees (to the left, a little up):
  its focal spot a dot of radius `3.0 u` at 90 %, the tube a rectangle
  `0.056 s` along the tangent by `0.026 s`, mostly outward of the spot,
  `1.3 u`, at 65 %.
- The fan: just wide enough for the scan field, half-angle
  `1.04 asin(0.15 / 0.32)`, 33 rays evenly across it. Its two edge rays run
  from the spot, `1.2 u`, at 40 %; the 31 between, `1.0 u`, at 16 %, start
  `0.02 s` from the spot and come in from nothing over `0.02 s` to `0.12 s`
  (a smoothstep), so they don't merge into a wedge there. The rays are absent
  within `0.14 m` of the mark's outer radius.
- The detector: an arc centred on the spot, radius `0.58 s`, `0.018 s` deep,
  1.06 times the fan's width, divided into 48 cells, `1.1 u`, at 55 %.
- The way it turns: an arc `0.035 s` outside the housing from 167 to 191
  degrees, with a solid head `0.012 s` long at its upper end, `1.2 u`, at
  50 %.
- A test phantom: four pins, dots of radius `3.2 u` at 80 %, at
  `(0.112 s, 40)`, `(0.128 s, 150)`, `(0.106 s, 245)` and `(0.138 s, 305)`
  (radius, degrees, y downward).
- The sinogram: projection angle `theta` from 0 to 360 degrees across, the
  detector offset `s` up the side, the scan field's radius at 0.92 of the
  half-height. The mark's own, as a sinogram is shown, a tone: its exact
  Radon transform `p` (the length of each line through the annulus between
  the bowl and the outer radius, less the part inside the mouth's 88
  degrees), over its longest chord (the one tangent to the bowl), squared, at
  20 %: brightest along the tangents to the bowl, with the mouth's shadow
  swinging through it. Over it each pin traces its sinusoid
  `s = x cos theta + y sin theta`, `1.2 u`, at 45 %.
- The frame `1.1 u`, at 30 %, with a tick below every 30 degrees (`0.010 s`,
  `0.020 s` every 90) and one beside every quarter of the scan field's radius
  (`0.020 s` at the ends and the middle). The view being taken, the column at
  `theta = 195 + 90 = 285` degrees, `1.0 u`, at 30 %, marked above the frame
  by a solid triangle `0.012 s` tall at 70 %.

### 7.28 `carino-28-neuron`: medical, the nerve cell

A multipolar neuron, the mark its cell body: the bowl is the nucleus,
dendrites branch out all round it, and the axon leaves through the mouth,
myelinated, to end in synapses. The mark, `m = 0.17 s`. The field's lift is
centred on the mark.

- Layout. Landscape: the axon runs `L = min(1.15 s, W - 0.85 s)` to the
  right of the ring centre, which is on F's height and placed so that the
  whole, from the tree's left reach to `0.21 s` past the axon's end (the
  terminal's reach), is centred across. Portrait: ring centre at
  `(0.50 W, 0.33 H)`; the axon leaves to the right, turns down `0.36 s` right
  of the centre and comes in to end at `(0.62 W, 0.80 H)`.
- The tree's size: where it would reach past `0.13 H` from the top, or
  `0.07 s` from the bottom or (portrait) the left edge, every point is drawn
  nearer its root by a factor `k`, so that it just fits: the roots stay where
  they are and each subtree shrinks toward its own root.
- The dendrites: seven roots at `0.55 m + 0.004 s` from the ring centre,
  outside the `0.53 m` clear space, at 68, 112, 150, 186, 222, 258 and 296
  degrees (y downward, each turned by up to 7), so none leaves through the
  mouth. Each grows `0.070 s` to `0.088 s` in six steps, turning at random
  (sigma 0.10 radians a step) and a tenth of the way back to pointing away
  from the soma, then forks in two, 0.40 to 0.62 radians apart, each child
  0.80 to 0.92 times as long; to four forkings, and from the second forking
  on a branch stops with chance 0.18. Grown breadth first, so each order
  shares out the room: a step that would cross another branch, or end within
  `0.012 s` of one (other than its parent, and its sibling, which may only
  not cross it), is tried again at a wider turn (sigma 0.30), and after five
  tries the branch ends there, without children. Seeded (seed 28), so every
  canvas grows the same tree; no two branches cross.
- Width and strength by order, from the soma out: `2.0 u` at 70 %, `2.0 u`
  at 60 %, `1.6 u` at 50 %, `1.3 u` at 42 %, `1.1 u` at 36 %. Each trunk
  tapers from `3.2 u` at its root, round, to `2.0 u` over its first step, so
  the roots read as leaving a body. Round caps and joins; each order drawn
  whole before it is laid on, so overlaps don't double.
- Spines on the two outermost orders (`1.3 u`, `1.1 u`): stubs from the
  branch's edge, `3 u` to `6 u` long, slanted up to 35 degrees off square,
  `1.0 u`, at 30 %, at two places on each step with chance 0.175, on either
  side (seed 281). None where `5.5 u` is under 4 px.
- The axon: from `0.32 m` right of the ring centre, inside the mouth, along
  cubic curves (landscape, one S-bend: through `(0.36 L, -0.10 s)` and
  `(0.64 L, 0.10 s)` to `(L, 0.02 s)`), `1.6 u`, at 62 %. After an initial
  segment of `0.075 s`, myelin: sheaths `0.024 s` across, outlined `1.2 u` at
  50 %, with round ends, one every `0.084 s` along the axon, each with its
  round ends `0.068 s` long, and between each two a node of Ranvier, `0.016 s`
  of bare axon; ending `0.06 s` short of the axon's end.
- The terminal: five branches at -60, -30, 0, 30 and 60 degrees to the
  axon's last direction (each turned by up to 6), `0.10 s` to `0.13 s`
  long; the middle one forks in two, each other forks once outward, 16 to 24
  degrees, `0.05 s` to `0.08 s` (seed 282); `1.3 u`, at 50 %. Each ends in
  a bouton, a dot of radius `9.5 u` at 70 %, and beyond it the postsynaptic
  membrane, an arc `7.0 u` off the bouton spanning 115 degrees, `1.8 u`, at
  45 %.

### 7.29 `carino-29-cipher`: security, one round of a block cipher

Round 1 of AES-128 on the worked example of FIPS-197 Appendix B, drawn as
the standard draws it: the state is four by four bytes, filled column by
column, and the round runs left to right. The mark, `m = 0.15 s`, ring centre
at `0.29 H`, half way across from the centre to the round key's column (below),
so the mark and the key share a band and the figure reads as one T; in
portrait it is centred, at `(0.50 W, 0.34 H)`. The field's lift is centred on
the mark.

- A byte's cell is `c = min(0.030 s, (W - 0.16 s) / 36.6)` square, so the
  round is `36.6 c` wide and centred across the width; the state's centre line
  is at `0.67 H` (`0.56 H` in portrait). Lines `1.1 u`.
- Five states, `3.4 c` apart (`6.4 c` before the third): the round's input
  (`19 3d e3 be ...`), after SubBytes, after ShiftRows, after MixColumns, and
  the round's output (`a4 9c 7f f2 ...`). Every value is computed, with the
  S-box built from its definition, and checked against the standard.
- A cell's square is at 42 %. Its byte is eight dots, four across and two
  down, `0.19 c` and `0.25 c` apart, most significant bit first: a 1 is a dot
  of radius `0.072 c`, never under `0.75 px`, at 80 %, a 0 one of 0.6 that
  at 13 % (18 % where `c` is under 30 px, as in portrait).
- The four rows run on as lanes, at 30 % between the states and 24 % out to
  both edges, as the rounds before and after.
- SubBytes: on each lane, half way, a lookup table: a square `0.64 c` across
  at 55 %, with a four by four lattice inside it, `0.16 c` apart, `1.0 u`, at
  30 %.
- ShiftRows: row `r` moves `r` places left. The `r` bytes that leave its
  front are drawn where they would be, left of the state, as dashed cells
  (`3 u` on, `3 u` off) at 30 % with their dots at 45 % strength, and the
  row's lane stops at them, so the rows end in a stair.
- MixColumns: every row of a column feeds every row of it, sixteen straight
  lines from the third state's right side to the fourth's left, at 22 % (the
  four level ones at 30 %).
- AddRoundKey: the round key (`a0 fa fe 17 ...`) as a fifth grid, its bottom
  `2.2 c` above the states (`1.6 c` in portrait), centred over the last gap,
  with a line at 40 % down from it through one XOR per lane, a circle of
  radius `0.26 c` at 60 %.
- All of it fades to 30 % beyond `1.5 s` either side of centre, from `0.5 s`.

### 7.30 `carino-30-avalanche`: security, one bit in, half the bits out

The avalanche of a hash, drawn as a comparison. The input is
`carino.systems`, and the same string with its last bit flipped
(`carino.systemr`); their SHA-256 digests differ in 146 of their 256 bits.
Each is drawn as a pair of rows, the first string's bits above and the
second's below, with a tick joining every pair that differs: the inputs have
one, the digests 146. The mark, `m = 0.15 s`, ring centre at
`(0.50 W, 0.29 H)`, `0.30 H` in portrait. The field's lift is centred on the
mark.

- Bits are laid out in words of 32, four words to a line (two in portrait),
  every line centred across the width, most significant first. The bit pitch
  is `p = min(0.010 s, 0.84 W / 146.6)` (`/ 71.8` in portrait): a word is
  `34.4 p` wide, with `0.8 p` more between its bytes, and words are `3 p` apart.
- A pair's two rows are `3 p` apart, its lines `6.5 p` apart. The input,
  14 bytes, takes one line (two in portrait, the second one and a half words);
  the digest, 8 words, takes two lines below it (four in portrait), `10 p`
  from the input's last row to the digest's first. The whole is centred on
  `0.66 H` (`0.62 H` in portrait).
- A 1 is a dot of radius `0.26 p`, never under `0.75 px`, at 75 %; a 0 is a
  dot of 0.6 that at 20 %. Where the two rows of a pair differ, a tick
  `1.0 u` at 60 % joins them, from `0.45 p` below the upper dot to `0.45 p`
  above the lower.
- The flipped bit, the input's last, is ringed with a capsule round its pair,
  `1.0 u` at 45 %, its ends half circles of radius `0.95 p` on the two dots.
  From the capsule a stem at 30 % drops to a bracket half way down the gap:
  a line at 22 % over the full width of the digest, with a drop at each end to
  `0.9 p` above its first row. The one bit feeds the whole digest.

### 7.31 `carino-31-perimeter`: security, defence in depth

Nested trust zones round the mark, each wall stopping what the one outside
it let through, and none open into the last. The mark, `m = 0.15 s`, on F.

- The innermost zone is a rounded rectangle on F, half `0.12 s +
  0.07 (W - H)` wide and `0.11 s` tall (in portrait `0.12 s` wide and
  `0.11 s + 0.07 (H - W)` tall), corner radius `0.030 s`. The other three
  are its parallel curves, `0.065 s` apart, so their corners stay concentric.
- Walls `1.2 u`, at 55 %, 44 %, 36 % and 30 % from the inside out.
- Gates, at angles from F, measured from the axis with downward positive: the
  outer wall at -150, -35, 35 and 150 degrees, `0.048 s` wide; the next at
  -105 and 95 degrees, `0.038 s`; the next at -165 degrees, `0.028 s`; the
  innermost has none. No two in line. Each gate has a post across the wall at
  either side, `18 u` long, `1.6 u`, 20 points stronger than its wall.
- Packets: a square `5.2 u` across (never under `3.2 px`) at 85 % (95 % on
  white), stopped `6 u` short of the wall that closes its way, and behind it
  the ones before it every `11 u`, 0.55 of its size, from 40 % fading to
  nothing.
- 18 come from outside as an attack front, all from the left, the untrusted
  side (seed 71): each starts between `0.06 s` from the left edge and `0.04 s`
  short of the outer wall's left face, within 0.85 of the outer zone's
  half-height of F's level, heading right within 10 degrees of level. At most
  `49.5 u` of their path is drawn, so at most four go before them. One that
  meets a gate goes through it and is stopped at the next wall.
- And through every gate (seed 91), three at each outer gate and two at each
  inner one, from the zone outside it, along the wall's inward normal give or
  take 7 degrees, so they pass the gate and are stopped at the next wall in.
  At the outer gates they start `0.09 s` to `0.13 s` out; at the inner ones
  `0.55` to `0.80` of a zone's width out. The last ones in stop at the
  innermost wall.

### 7.32 `carino-32-graticule`: geography, the world on an equal-area map

The Mollweide projection, the equal-area map of the whole world, with
Tissot's indicatrices on it: the subject is how the map bends shapes while
it keeps their areas. The graticule is only the quiet frame they sit on. The
map is centred on F, and the mark's ring centre is on F too, where the
equator crosses the central meridian, in place of the indicatrix there. The
mark is `m = 0.72 R`, so it is the same size against the map on every
canvas: `0.178 s` on 3440 x 1440 and 1920 x 1080, `0.163 s` on
1920 x 1200 and `0.112 s` in portrait. The field's lift is centred on F.

- The map's radius `R` is `min(0.70 H / 2√2, 0.80 W / 4√2)`, so the
  ellipse is `0.70 H` tall unless `0.80 W` wide is smaller. In portrait it
  is `0.88 W / 4√2`, the widest the `0.06 s` margins allow. With `x`, `y`
  measured from F in `R` (y up): `theta = asin(y / √2)`, latitude
  `phi = asin((2 theta + sin 2 theta) / pi)`, longitude
  `lambda = pi x / (2√2 cos theta)`.
- A meridian every 30 degrees to ±150, and the parallels at 0, ±30 and ±60
  degrees, `1.1 u`, at 18 %. A line is left out where its neighbours are
  closer than about 7 px, and is full where they are 12.5 px apart or
  more, so the meridians stop short of the poles. Every line stays `1.4 u`
  inside the outline.
- The tropics (±23.4367 degrees) and the polar circles (±66.5633 degrees),
  dashed `5 u` on, `4 u` off, `1.1 u`, at 26 %.
- Tissot's indicatrices: round every point at latitudes 0, ±30 and ±60 and
  longitudes 0 to ±150 every 30 degrees, the circle on the sphere of
  angular radius 4.5 degrees, drawn where it falls on the map, `1.2 u` at
  55 %, not filled. Each is drawn whole or not at all: it is kept only if
  all of it, half its stroke included, lies more than `0.54 m` from the
  ring centre. Since `m` follows `R`, that leaves out only the one at
  (0, 0), on every canvas, and the mark takes its place. All are the same
  area. On the equator they stand 1.23 times taller than wide (the scales
  there are `2√2 / pi = 0.900` across and `pi / 2√2 = 1.111` up). On the
  central meridian they are round only at ±40.7 degrees and flatten above
  it. Toward the limbs they shear into tilted ellipses.
- The outline, `x² / 8 + y² / 2 = 1`, `1.4 u`, at 60 %.
- The meridians, parallels, tropics and polar circles are absent within
  `0.56 m` of the ring centre and full by `0.62 m`, so they end cleanly
  short of the mark.
- All of it is multiplied by `1 - 0.6 smoothstep(0.35 s, 1.2 s, r)`, `r`
  measured from F, so it fades to 40 % toward the edges of the map.

### 7.33 `carino-33-watershed`: geography, two basins and their divide

A river network drawn by stream order, with the mark on the divide between
two basins, where both rivers rise. The mark, `m = 0.17 s`, ring centre on
F.

- The terrain is computed on a grid of `0.012 s` in design space, from
  `-1.90 s` to `1.90 s` across and `-0.82 s` to `1.12 s` down from F
  (portrait: `-0.72 s` to `0.72 s` across), so every canvas of one
  orientation shows the same rivers. Its height is
  `-0.45 a + 0.60 |c| + 0.12 n + 0.036 w`. Here `a` is the distance along
  the valley and `c` the distance across it. `n` is four octaves of noise
  (seed 31) `0.50 s` wide. `w` is one uniform random value per cell
  (seed 36): the random slope of Scheidegger's model, which makes the
  streams join into trees. Landscape: `a = |x|`, and the valley line runs
  `0.12 s` below F, wandering by 0.20 times two octaves of noise (seed 32,
  `0.70 s` long), so about ±0.10 s. One river runs out to each side.
  Portrait: `a = max(y, -0.3 y)`, so the land also falls slowly above F,
  and the valley line runs down through F, wandering as above. The main
  river runs to the bottom and a smaller one to the top.
- Pits drain over their lowest rims, as lakes do. A flood rises from the
  grid's edge, taking the lowest cell next (filled to its spill height),
  and breaks ties between cells of one height with a second uniform random
  value per cell (seed 37), not by the order it reached them. Each cell then
  drains to the neighbour, among its eight, down which the land falls most
  steeply. Only neighbours the flood took before it count, which always
  includes the one it came from. Across a filled pit that is the neighbour
  up which the land rises least, so the stream follows the drowned valley
  floor, and no water runs in a loop.
- A cell that drains at least 110 cells is a stream. Streams are ordered
  as Strahler orders them: a head is 1, and two streams of the same order
  make the next.
- Each stream point is its cell's centre, jittered by up to 0.3 of a cell
  (seed 23), then eased ten times toward its neighbours along the stream.
  Each stream, a run of cells of one order from its head (or the
  confluence that made it) to where it ends, is drawn as one curve through
  its points, rounded by three passes of Chaikin's corner cutting with its
  ends kept. A stream that runs into a larger one ends on the nearest point
  of that one's curve.
- Widths and strengths by order: 1 `0.8 u` (never under 0.9 px) at 22 %,
  2 `1.1 u` at 34 %, 3 `1.7 u` at 52 %, 4 `2.6 u` at 70 %, 5 `3.4 u` at
  82 %, and 6 and over `4.0 u` at 88 %, round caps and joins.
- The divide: the line between the two largest basins. Every cell is
  labelled by the edge cell it drains to, the labels are smoothed over one
  cell, and the line is rounded by the same corner cutting. Dash-dot
  `14 u`, `6 u`, `2.5 u`, `6 u`, `1.1 u`, at 50 %. It runs from top to
  bottom through the mark (across, in portrait).
- All of it fades from full strength at `0.45 s` from F to 45 % at
  `1.60 s`, and is absent within `0.60 m` of F and full by `0.95 m`.

### 7.34 `carino-34-soundings`: geography, a survey sheet

A hydrographer's sheet of a coast: the shoreline, the depth contours, the
shallows tinted, and the soundings taken along the survey's lines, each a
dot where the lead went down. The mark is in open water. The mark,
`m = 0.17 s`, ring centre on F. There is no text: the depths are drawn by
the contours, not written.

- The seabed, in `s` from F (y down, positive is land), is
  `y - c + 0.17 n + the features + f`. `n` is four octaves of noise
  (seed 41, gain 0.56) `0.42 s` wide. `c` is the coast's mean distance
  below F: `0.33 s`, or `0.74 s` in portrait, where the land takes the
  bottom 16 %. The features are Gaussian rises (centre, height, sigma, all
  in `s`), each height multiplied by `1 + 0.5 r`, where `r` is three
  octaves of noise (seed 43) `0.12 s` wide, so no feature is a smooth
  dome. In landscape they are a cape (-0.62, 0.30; 0.16; 0.16), a shelf
  (-0.52, -0.10; 0.22; 0.13), an island of two lobes on the shelf
  (-0.57, -0.12; 0.40; 0.040 and -0.465, -0.075; 0.30; 0.030, the coast
  pinched between them) and a bank (0.56, -0.22; 0.42; 0.090), least depth
  17 m. In portrait they are a cape (-0.30, 0.70; 0.16; 0.16) and a bank
  (0.22, -0.42; 1.07; 0.10), least depth 8 m. `f` is `0.036` times two
  octaves of finer noise (seed 44) `0.06 s` wide, in the shallows only:
  full where the rest of the seabed is above -0.08 and gone below -0.30,
  so the deep contours stay calm.
- The depth in metres, with `t` the seabed's depth below sea level over `c`:
  `70 ((t + 0.08)^0.7 - 0.08^0.7) / (1.08^0.7 - 0.08^0.7)`, so 70 m at the
  coast's own distance out, steep at the shore and flattening offshore. The
  mark sits between the 50 and the 100 m lines (75 m at F; 72 m in
  portrait).
- The coast, `1.6 u`, at 75 %. Isobaths at 5, 10, 20, 30, 50 and 100 m,
  `1.0 u`, at 30 %. An isobath is left out where it comes within 4 px of
  the next shallower one (the coast, for 5 m) and is full again 6 px away,
  so steep shores do not bunch into a band.
- Tints: the land 4 % along the shore, fading from `0.05 s` inland to
  nothing by `0.25 s`. The water inside 5 m is 5 %, and from 5 to 20 m
  2.2 %. On paper they are 0.6 (white, pink) and 0.2 (blue) of that, as a tone
  shows more on paper than on black.
- The soundings, worked out once in design space so that every canvas
  shows the same survey. Lines of soundings run straight up from the
  coast, across the contours, as a survey runs them: one every `0.040 s`,
  a sounding every `0.010 s` along it, both registered to F. A sounding is
  kept where the water is at least 1 m and at most 40 m deep and joins the
  land through such water, along a line or across to the next. Every
  eighth sounding along a line is a fix, the count started at a random
  place on each line (seed 81). Over the bank, which no line from the
  shore reaches, a star of three lines through its least depth, at 15, 75
  and 135 degrees, soundings every `0.008 s` from `0.016 s` to `0.088 s`
  out on each side, and a fix at the least depth itself. The bank is found
  as the shallowest point within `0.10 s` of its centre. The star is left
  out if that point is deeper than 40 m or a survey sounding comes within
  `0.10 s` of it.
- A sounding is a dot of radius `max(0.75 px, 1.5 u)` at 55 %. A fix is
  also a circle round its dot, radius `3.6 u`, `1.0 u`, at 45 %. None is
  drawn within `0.70 m` of the mark's ring centre, within `0.06 s` of an
  edge, or above `0.13 H`. About 1000 are drawn on 3440 x 1440, 1500 on
  5120 x 1440, 700 on 1366 x 768 and 800 in portrait.
- All of it fades to 45 % from `0.50 s` to `1.60 s` either side of F. The
  lines and tints are also absent within `0.60 m` of F and full by
  `0.95 m`.

### 7.35 `carino-35-orbit`: space, Kepler's laws

One planet's orbit round the Sun, with the mark as the Sun at the near focus,
and the second law drawn on it. The mark, `m = 0.16 s`, ring centre on the
near focus. The field's lift is centred halfway between the mark and the
ellipse's centre.

- The ellipse: semi-major axis `a = 0.48 s`, eccentricity 0.60, so
  `b = 0.384 s`, the foci `0.288 s` either side of the centre, perihelion
  `0.192 s` from the Sun and aphelion `0.768 s`. Its centre is the canvas's
  centre and its major axis is horizontal, the empty focus to the right of
  the Sun (the way the mark opens). In portrait the whole figure is turned a
  quarter: major axis upright, perihelion above the Sun.
- The orbit: `1.4 u`, at 66 %. The major axis, running `0.05 s` past both
  apses, and the minor axis, `0.05 s` past both ends, dash-dot
  (`16, 5, 2.5, 5 u`), `1.0 u`, at 24 %. The empty focus: a cross of arms
  `0.016 s`, `1.1 u`, at 55 %; the centre: a dot of radius `2.2 u` at 55 %.
- Time: the planet's place at 24 equal steps of the period, solved from
  Kepler's equation `E - e sin E = M` at `M = 2 pi j / 24`, each a dot of
  radius `2.6 u` at 80 %. Step 0 is perihelion, on the major axis, and the
  planet runs from there down and round (left, bottom, right, top; in
  portrait up, left, down, right). The dots crowd toward aphelion. The planet
  itself is a dot of radius `6.5 u` at 90 %, at step 5.5.
- An inner planet: an orbit with Mercury's eccentricity, `a = 0.155 s`,
  `e = 0.206`, sharing the focus, so perihelion `0.123 s` (`0.77 m`) from the
  Sun and aphelion `0.187 s`, its perihelion turned 140 degrees from the main
  one's, `1.1 u`, at 34 %. Its planet, radius `4.5 u` at 90 %, lies 35
  degrees round from the main perihelion's direction (lower left of the Sun,
  upper left in portrait).
- Equal areas: two sectors from the Sun, each swept in three steps, so each
  is an eighth of the ellipse: one from step 1 to step 4 just past
  perihelion, short and wide, and one from step 15 to step 18, an eighth of a
  period after aphelion, long and thin, which lies 14.5 to 32.3 degrees off
  the major axis as seen from the Sun (above it in landscape), not along it.
  Each is bounded by its two radii from the Sun, `1.0 u`, at 40 %, and
  hatched between the inner planet's orbit and the ellipse: hairlines at 45
  degrees, falling to the right, every `10 u` measured across them, the
  first through the Sun, `1.0 u`, at 22 %. No tone; the hatching is the same
  in every collection.
- Everything stops at a clean disc of radius `0.62 m` round the ring centre,
  `0.19 m` clear of the mark's ink; only the two pairs of radii reach it. No
  glow.

### 7.36 `carino-36-transit`: space, a planet crosses its star

An exoplanet transit as it is taught: the star with the planet's path across
it, and under it the light curve the transit makes, the two on one time axis.
The mark, `m = 0.14 s`, ring centre on the star's centre. The field's lift is
centred there too.

- The star: radius `0.21 s` at `(0.50 W, 0.40 H)`; in portrait `0.27 s` at
  `(0.50 W, 0.30 H)`. Its limb, `1.4 u`, at 36 %. Its disc is light, added,
  limb-darkened by the quadratic law `I = 1 - 0.40 (1 - mu) - 0.26 (1 -
  mu)^2`, peaking at 0.0115 of gold (on the blue paper 0.0045, so the disc
  stays a disc), and the planet at mid-transit takes its own disc out of it.
  This light is the field's own glow: it runs under the mark and through its
  bowl as the high ground does in 7.4, and nothing else enters the clear
  space.
- The planet: radius 0.15 of the star's, crossing with impact parameter 0.70,
  so its path runs `0.70` of the star's radius below the centre and the
  planet's top at mid-transit is `0.40 m` below the mark's ink (`0.63 m` in
  portrait). It is drawn at mid-transit, `1.3 u`, at 75 %, and at the four
  contacts (outer and inner tangency on each side, `0.912` and `0.482` of
  the star's radius either side of centre), `1.1 u`, at 36 %. The white paper
  cannot be lit, so there the planet at mid-transit is also filled with ink
  at 18 %; in the dark and blue collections the hole in the star's light is
  its body. The planets fade only with the top band.
- The path: `1.0 u`, at 30 %, broken `2.5 u` round each planet, running
  `0.30 s` past the star's limb each side (never nearer the edge than
  `0.07 s`), with a filled head, `11 u` long and `6.8 u` wide, at 45 % at its
  right end: the planet moves left to right.
- The light curve: the exact flux of the limb-darkened star with the planet
  in front of it, evaluated at each column's place on the path, so its four
  corners stand under the four contacts. Out of transit it lies at `0.81 H`
  (`0.68 H` in portrait); flux is drawn at `3.0 s` per unit, so the 2.34 %
  deep, round-bottomed dip is `0.070 s`. Width `1.5 u`, at 80 %. It is an
  observation, not a horizon: it runs `0.90 s` either side of the centre
  (never nearer the edge than `0.07 s`) and each end is closed by a tick
  `12 u` tall across the out-of-transit level, `1.0 u`, at 45 %.
- Measurements: one every `9 u` along the curve's span (none within `4 u` of
  its ends), the curve plus Gaussian scatter of 0.0022 in flux (seed 51),
  dots of radius `1.6 u`, never under 1 px, at 42 %.
- The construction: each contact dropped from `0.03 s` under its planet to
  `0.10 s` under the curve's level, dashed `5, 5 u`, `1.0 u`, at 22 %; the
  out-of-transit level and the floor of the dip carried between the outer
  contacts, dotted `2, 4 u`, `1.0 u`, at 22 %; and the depth as a dimension
  `0.05 s` right of the last contact, `1.0 u`, at 45 %, a head (`9 u` long,
  `5.4 u` wide) at each end.
- The path, the construction, the light curve and the measurements fade
  toward 35 % at `1.5 s` either side of centre, from `0.5 s`; at the curve's
  ends that is about 77 %. The star and the planets do not.

### 7.37 `carino-37-spiral`: space, a spiral galaxy

A two-armed grand-design spiral seen at a slant, drawn in stars, with the mark
as its bulge. The mark, `m = 0.15 s`, ring centre on F. Field as 7.1.

- The disc is inclined 52 degrees from face-on, its major axis turned -16
  degrees from the horizontal (-72 degrees in portrait, so it stands along
  the screen). Positions below are in the disc's own plane, radius `R` and
  angle `theta` from the centre, `theta` measured from the major axis.
- The arms: two logarithmic spirals of pitch 20 degrees (M51's),
  `R = 0.16 s exp((theta - theta0) tan 20 deg)`, pi apart, starting at
  `0.16 s`. `theta0` is 90 degrees on landscape canvases and 0 in portrait,
  so the arms leave the bulge across the slant and their tails open away
  from each other instead of closing into a ring. A point's nearness to an
  arm is a Gaussian in its distance across the nearer arm, `R sin 20 deg`
  times its angle from it, with sigma `0.014 s + 0.042 R`, times
  `sqrt(1 - smoothstep(0.27 s, 0.59 s, R))`, so each arm thins as it winds
  out.
- The stars: one candidate in every cell of a square lattice of `6 u` on F,
  placed within the middle 60 % of its cell by the noise (seeds 71 and 72)
  and kept where the noise (seed 73) is under the density
  `1.6 (arm + 0.035) exp(-R / 0.26 s)`, which runs out between `0.43 s` and
  `0.78 s` and in toward the bulge between `0.24 s` and `0.12 s`, so the
  bulge itself holds no stars. By the noise (seed 74), 70 % are radius
  `1.0 u` at 45 %, 23 % radius `1.45 u` at 62 % and 7 % radius `2.1 u` at
  85 %; none below 0.8 px. Each is a whole disc, drawn round its own centre.
- The spiral itself: each arm's centreline, the spiral above exactly, from
  `0.16 s` out to `0.62 s`, `1.0 u`, at 22 %, fading out from `0.35 s` to
  `0.62 s` with the disc.
- Light: the bulge, a Gaussian of sigma `0.075 s` in the disc's plane peaking
  at 0.0140 of gold (on the blue paper 0.0035); and the arms, lit at 0.0032
  times their nearness times `exp(-R / 0.55 s)`, times the same fades as the
  stars' density out (`0.43 s` to `0.78 s`) and in (`0.12 s` to `0.24 s`).
  The bulge's light is the field's own glow: it runs under the mark and
  through its bowl as the high ground does in 7.4, and nothing else enters
  the clear space.
- Stars and lines are absent within `0.80 m` of F and full by `1.20 m`.

### 7.38 `carino-38-strata`: geology, folded beds in section

A geological cross-section: layered rock folded into an anticline, the crest
worn down by erosion, and a normal fault cutting the beds. The mark,
`m = 0.15 s`, ring centre at `(0.50 W, 0.28 H)`, `0.24 H` in portrait, above
the ground. The field's lift is centred on the mark.

- The ground: a line at `0.58 H` (`0.52 H` in portrait), displaced by about
  `0.01 s` by three octaves of noise (seed 17) `0.45 s` wide. Width `1.4 u`,
  at 62 %. Nothing is drawn above it.
- The beds: twelve, repeated four times down the pile, `64, 36, 72, 48, 58,
  30, 84, 40, 66, 54, 46, 32 u` thick: plain, sandstone, plain, limestone,
  plain, shale, plain, sandstone, plain, limestone, plain, shale. Unfolded,
  the top of the pile is `0.14 s` above the ground. Folding lifts every
  boundary alike (a similar fold) by
  `0.22 s exp(-x^2 / 2 (0.28 s)^2) - 0.05 s exp(-x^2 / 2 (0.80 s)^2)`, `x`
  from the centre, so one anticline stands under the mark with a shallow
  syncline either side, and the ground cuts through its crest. Bed
  boundaries `1.1 u`, at 36 %.
- The rock, `1.0 u` at 20 %, kept `2.5 u` to `4.5 u` clear of the
  boundaries: shale as dashes along the bedding, `10 u` long every `18 u`,
  in rows `8 u` apart, each row shifted `9 u`; sandstone as a stipple, one
  dot of radius `1.0 u` (never under `0.75 px`) in 55 % of the cells of an
  `11 u` grid that follows the bedding, placed by the noise (seed 38);
  limestone as brick, courses about `22 u` high and joints square to the
  bedding every `0.028 s` measured along the bed, each course shifted half a
  joint.
- The fault: normal, dipping 60 degrees to the right, meeting the ground
  `0.42 s` right of centre (`0.18 s` in portrait). The hanging wall has
  dropped down the dip by a throw of `0.07 s` (`0.081 s` along the fault).
  `1.6 u`, at 62 %; the beds stop at it. Either side of it, `0.24 s` below
  the ground (`0.16 s` in portrait) and `17 u` off it, a half-arrow `0.060 s`
  long, a `1.4 u` shaft ending in a filled half head `12 u` long and `4.5 u`
  wide on its outer side, at 62 %: up the dip on the footwall, down it on the
  hanging wall.
- The anticline's axial trace: a vertical dash-dot line (`16, 5, 2.5, 5 u`)
  through the crest, from `0.03 s` below the ground to the bottom edge,
  `1.0 u`, at 24 %.
- All of it fades to 35 % beyond `1.5 s` either side of centre, from
  `0.5 s`, and to 30 % from `0.10 s` to `0.60 s` below the ground (to 25 %
  from `0.10 s` to `0.40 s` in portrait).

### 7.39 `carino-39-seismogram`: geology, an earthquake on the drum

A helicorder record, the drum seismograph of an observatory: one long trace
wound line under line, quiet but for the microseisms and the minute marks,
until an earthquake writes its P, S and surface waves across it. The mark,
`m = 0.15 s`, ring centre on F, sits in a clearing of the record. The
field's lift is centred on F.

- Lines `0.034 s` apart, the first at `0.18 H`, as many as fit above
  `0.92 H`. Each line is one turn of the drum: the whole number of minutes
  nearest the canvas's width, a minute being `0.125 s` of record, stretched
  to the width. So every line takes up where the last left off, and the
  minute marks stand in columns.
- Round the mark the record breaks off: wherever the pen passes within
  `0.57 m` of the ring centre (`0.14 m` beyond the ring's outer edge), and a
  piece left between two breaks shorter than `0.03 s` is dropped.
- Between events: microseisms, `0.0026 s` times three octaves of noise
  (seed 9) `0.022 s` of record wide; at the start of every minute the pen
  steps up `0.006 s` for `0.0043 s` of record.
- The earthquake. Its P wave arrives on the first line at least `0.05 s`
  below the clearing, `min(0.40 s, 0.50 W - 0.22 s)` left of centre; times
  after it in s of record. P: `0.010 s`, periods `0.016` and `0.011`, dying
  away with time constant `0.10`. S at `0.26`: `0.024 s`, periods `0.026`
  and `0.017`, time constant `0.16`. Surface waves at `0.50`: `0.042 s`,
  rising over `0.12` and dying away over `0.42`, their period falling from
  `0.080` to `0.030` across `0.90` as dispersion has sorted them, then
  steady. After S, a coda of noise (seed 23) `0.012` wide, `0.010 s`, dying
  away over `0.85`. It runs on into the next line where the canvas is
  narrower than the event.
- Width `1.1 u`, one stroke per line. A quiet line is at
  `9 % + 13 % exp(-d^2 / 2 (0.25 s)^2)`, `d` its distance from the line the
  P wave arrives on, so 22 % there and fainter away from it. A line the
  earthquake moves is darker: from its quiet strength toward 55 % as its
  largest swing from the earthquake goes from `0.002 s` to `0.015 s`
  (smoothstep). The lines may overlap where the surface waves are largest,
  as they do on the drum. All of it fades to 35 % beyond `1.5 s` either
  side of centre, from `0.5 s`.

### 7.40 `carino-40-crystal`: geology, a quartz crystal

A doubly terminated quartz crystal as a mineralogy text draws it: every edge
of the solid, the hidden ones dashed. The mark, `m = 0.17 s`, ring centre at
`(0.50 W - 0.25 s, 0.50 H)`, and the crystal centred at
`(0.50 W + 0.25 s, 0.50 H)`; in portrait the mark at `(0.50 W, 0.22 H)` and
the crystal at `(0.50 W, 0.62 H)`. The field's lift is centred midway
between them.

- The solid: quartz, class 32, `c/a = 1.1001`. The hexagonal prism
  m{10-10}, the two rhombohedra r{10-11} and z{01-11}, the trigonal
  dipyramid s{11-21} and the trapezohedron x{51-61}, each face generated
  from its form by the three-fold axis along c and the two-fold axes along
  a. Central distances in the prism's apothem: m 1.00, r 1.00, z 1.10, s
  1.12, x 1.07, the two terminations moved apart along c by 1.30 each. So
  each end has three large r faces and three small z faces, and small s and
  x faces on alternate corners. The crystal is the intersection of their
  half-spaces, its edges where two faces meet.
- Seen orthographically from 9.46 degrees above (`tan^-1 1/6`), with a1
  turned 48.43 degrees about c away from the eye from the screen's right
  (`tan^-1 1/3`, the clinographic turn, plus 30 degrees; the plain 18.43
  would leave an r face and an x face almost edge on). No face is then
  within 6 degrees of edge on. `0.60 s` from apex to apex.
- An edge is visible when either of its faces turns toward the eye: `1.4 u`,
  at 65 %. Hidden edges are dashed `7 u` on, `5 u` off, `1.0 u`, at 30 %.
- The c axis, dash-dot (`16, 5, 2.5, 5 u`), `1.0 u`, at 22 %, from apex to
  apex and `0.04 s` beyond each.

### 7.41 `carino-41-ring`: chemistry, kekulene

Kekulene, C48H24, in skeletal formula: twelve benzene rings fused in a closed
ring round an empty cavity, and the mark in the cavity. The mark,
`m = 0.18 s`, ring centre on F. Field as 7.1, and a gold haze, a Gaussian of
sigma `0.30 s` on F that peaks at `#1a150d`.

- Bond length `b = 0.068 s`. The rings are regular hexagons with a vertex up,
  and their centres are the twelve points at hex distance 2 from F on the
  lattice of ring centres, `1.732 b` apart: six angular rings at `3.464 b`
  from F at 0, 60, 120, 180, 240 and 300 degrees (one each side of the mark),
  and six linear rings at `3.000 b` at 30, 90, 150 degrees and so on (one
  above, one below). 48 vertices, 60 bonds. The cavity's nearest carbons are
  `2 b` (`0.136 s`) from F; the mark's clear space reaches `0.095 s`. The
  outermost carbons, the outer corners of the angular rings, are `4.36 b`
  (`0.296 s`) from F; the linear rings reach `4.00 b`.
- The Clar structure, the one the molecule is known to take: an aromatic
  sextet, drawn as a circle of radius `0.56 b`, in each of the six linear
  rings; in each of the six angular rings one double bond, on its outermost
  edge, the second line `0.18 b` inside it (its ends moved 0.208 of the way
  toward the ring's centre). No hydrogens, no atom labels.
- Bonds and the second lines of the double bonds `1.6 u`, round caps, at 58 %;
  circles `1.3 u`, at 38 %.

### 7.42 `carino-42-orbital`: chemistry, s, p and d

The hydrogen atom's orbitals as a textbook draws them: each the outline of one
isosurface, seen in the same oblique view, in one row. The mark,
`m = 0.17 s`, ring centre at `(0.50 W, 0.31 H)`, `0.30 H` in portrait. The
field's lift is centred on the mark.

- Nine orbitals, real forms, unnormalised: `1s` = `e^-r`; `2p_x`, `2p_y`,
  `2p_z` = `x`, `y`, `z` times `e^-r/2`; `3d_xy`, `3d_xz`, `3d_yz`,
  `3d_x2-y2`, `3d_z2` = `xy`, `xz`, `yz`, `x^2 - y^2`,
  `(3 z^2 - r^2) / sqrt 3` times `e^-r/3`, `r` in Bohr radii. Each surface is
  where `|psi|` is 0.30 of its largest value, scaled so that its farthest
  point is `R` from the nucleus (the s sphere `0.78 R`).
- Seen orthographically from azimuth 30 degrees, elevation 20: `z` up, `x`
  toward the eye at the lower left, `y` to the right and a little down. Each
  pixel's ray is sampled 128 times through the orbital; a lobe is traced on its
  own (lobes of one phase are told apart by the nodal plane between them), and
  its outline is drawn where no other lobe lies in front of it, so the
  surfaces are opaque.
- Outlines `1.5 u` at 74 %. Where the face seen is the negative phase it is
  hatched at 45 degrees, a line every `6 u` (never closer than 5 px), `1.0 u`,
  at 30 %. The positive phase is left clear.
- Through each nucleus its three axes, `1.30 R` either way, `1.0 u`, at 22 %,
  depth-tested against the surfaces: a point of an axis is hidden where the
  nearest surface along its ray lies in front of it, so the near half of `x`
  shows where it leaves a surface toward the eye.
- Landscape: one row at `0.68 H`, pitch `P = min(0.190 s, (W - 0.20 s) / 10)`,
  `R = 0.40 P`, s, then the three p, then the five d, with half a pitch more
  between the shells, the row centred across the width. Portrait:
  `P = min(0.180 s, 0.86 W / 5)`, s and the three p in a row at `0.56 H`, the
  five d in a row `1.25 P` below.

### 7.43 `carino-43-spectrum`: chemistry, the Balmer series

Hydrogen's visible emission lines at their true wavelengths, as on a
spectrograph plate, and the mark in the wide gap between H-beta and H-alpha.
The mark, `m = 0.20 s`, its box centre at 571.2 nm (midway between the two)
on F's height. The field's lift is centred on the mark.

- The wavelength axis is linear, the series limit at `0.10 W` and H-alpha at
  `0.84 W`. In portrait it runs up the canvas, the limit at `0.88 H` and
  H-alpha at `0.20 H`, the lines lying across it, the mark on `0.50 W` (so
  near `0.40 H`).
- Lines at `lambda_n = 364.60 nm n^2 / (n^2 - 4)` in air, from `n = 3`:
  656.28, 486.13, 434.05, 410.18, 397.01, 388.91 nm and on toward the limit.
  A line is left out once the next is closer than 4 px (11 lines on
  1366 x 768, 16 on 3440 x 1440, 18 on 5120 x 1440).
- Their strengths are hydrogen's recombination decrement (case B, H-beta = 1):
  2.86, 1.00, 0.468, 0.259, 0.159, 0.105, 0.0731, 0.0530, then falling as
  `n^-3`. A line is at `16 + 70 (I / I_alpha)^0.4` % and `1.2 + 1.6
  sqrt(I / I_alpha)` u wide, so H-alpha is `2.8 u` at 86 %.
- Every line runs the full height of the plate, `0.20 s` either side of the
  axis, with crisp ends. The plate runs from 350 to 680 nm; its two edges are
  hairlines `1.0 u` at 18 %.
- Light, all of it on the plate: each line glows, gold, a Gaussian of sigma
  `0.006 s` along the axis in proportion to `(I / I_alpha)^0.6`, full to
  `0.08 s` either side of the axis, falling as `exp(-(d / 0.06 s)^2)` beyond
  and faded to nothing over the last `0.02 s` before the plate's edge,
  `#1e180d` at H-alpha over `#0d0d0d`. Beyond the limit the recombination
  continuum, falling as `exp(-d lambda / 18 nm)`, at most `#12100d`, down to
  the plate's end at 350 nm. Nothing glows outside the plate.
- The scale, `0.26 s` below the axis (right of it in portrait), 350 to 680 nm:
  a rule `1.1 u` at 30 %, a tick every 10 nm (350, 360 ... 680) `0.012 s`
  long at 30 % and a long one at 350, 400 ... 650 nm `0.026 s` long at 55 %,
  standing away from the plate. No numerals.

### 7.44 `carino-44-epicycles`: mathematics, a Fourier series drawn by circles

The textbook figure of a square wave built from its Fourier series: a chain
of circles, each turning on the rim of the one before, and the curve its tip
traces. On a canvas narrower than 2:1 the whole figure scales by
`k = W / 2s` (16:10 `0.80`, 16:9 `0.89`); otherwise, and in portrait,
`k = 1`. The mark, `m = 0.19 k s`, ring centre on F's height at
`0.5 W - 0.58 k s`, but never left of `0.20 W`; the chain's origin O is
`0.42 k s` right of it. In portrait the figure turns a quarter clockwise:
the mark's ring centre at `(0.50 W, 0.22 H)`, O `0.42 s` below it, and time
runs down the screen. The field's lift is centred halfway between the mark
and O.

- The series: a square wave of height `A = 0.13 k s` and period
  `P = 0.56 k s`, its first six terms, `(4A / pi) sin(n th) / n` for
  n = 1, 3, 5, 7, 9, 11. Drawn at the instant `th = 0.30`.
- The chain: one circle per term, radius `4A / (pi n)`, each centred where
  the last one's arm ends, `1.1 u` at 40 %. The arms, `1.4 u` at 80 % with
  round ends, and a dot of radius `2.0 u` at 80 % on each joint.
- The wave begins `0.08 k s` beyond the chain's furthest circle and runs off
  the canvas, time running away from the chain: the six-term sum, `1.7 u`
  at 60 %; under it the earlier partial sums (n up to 1, up to 3, up to 5),
  `1.0 u` at 12 %, so the convergence shows; and the square wave it
  converges to, `1.0 u` at 26 %, so the overshoot at each jump (Gibbs)
  shows.
- The tip and the start of the wave are dots of radius `3.2 u` at 90 %,
  joined by a dashed line (`6 u` on, `5 u` off), `1.0 u` at 40 %.
- The time axis, `1.0 u` at 22 %, to the end of the canvas. In landscape it
  begins `0.62 m` from the mark's ring centre and leaves through its mouth;
  in portrait it begins `0.20 s` above O, just beyond the first circle, so
  `0.73 m` of bare field lies between it and the C. A tick `0.010 s`
  either side of it at each zero crossing of the square wave (every half
  period, from `0.048 P` after the wave begins), `1.1 u` at 40 %.
- The axis, the ticks, the square wave and the partial sums fade to 25 %
  from `0.70 k s` to `1.60 k s` beyond O, so the far side of an ultrawide
  canvas goes quiet. The chain, the tip and the dashed line do not fade.

### 7.45 `carino-45-escape`: mathematics, the Mandelbrot set's escape-time lines

The Mandelbrot set drawn as its escape-time isolines, and the mark inside
the main cardioid with its mouth to the cusp. The mark, `m = 0.20 s`, ring
centre at `c = -0.20`, `0.08 s` right of F (`0.60 W` in portrait, where the
set would otherwise reach the left edge). One unit of `c` is `0.261 s`, so
the mark's outer radius is 0.33 of a unit. The field, its lift centred on
the mark.

- With `z_1 = c` and `z_(k+1) = z_k^2 + c`, the lemniscates `|z_k(c)| = 2`
  for k = 1 to 12, the boundaries between escape times. Each pixel's
  distance to the two either side of it is taken to first order,
  `(|z_k| - 2) / |dz_k / dc|`. Width `1.1 u`, at 32 %; where the two lines
  either side of a pixel are closer than 2 px apart they are left out, and
  they are full by `16 px` apart.
- The set's own edge, `1.2 u` at 60 %, lying just outside it: where the
  distance estimate `0.5 |z| ln|z| / |dz/dc|` (escape at 1000, 200
  iterations) is 0 to `1.2 u`, a pixel whose centre never escapes counting
  as 0. Where the boundary crosses a pixel (one next to a pixel of the
  other kind), the line covers only the share of it that is outside the
  set, found on a 4 x 4 grid of samples, so the inner side is smooth. It is
  kept only within `1.2 u + 2 px` of a pixel that never escapes, so the
  cardioid and the bulbs are outlined and the filaments between them are
  not. Points inside the main cardioid,
  `q (q + x - 1/4) <= y^2 / 4` with `q = (x - 1/4)^2 + y^2`, and inside the
  period-2 bulb, `(x + 1)^2 + y^2 <= 1/16`, are known to be in the set and
  are not iterated.
- Everything fades from full strength at `0.40 s` from the mark to 30 % at
  `1.30 s`. Nothing is drawn inside the set, so the cardioid holds the mark
  in an empty field; the nearest line is `0.29 m` from its ink.

### 7.46 `carino-46-voronoi`: mathematics, Fortune's sweep building a Voronoi diagram

Fortune's algorithm caught mid-run: a sweep line crossing a field of sites,
the Voronoi diagram finished behind it, the beach line of parabolic arcs
that traces it, and the sites still ahead. The mark, `m = 0.20 s`, ring
centre on F, is one of the sites, and its own arc wraps its mouth. The
field. Positions are in design units about the mark (`s = 1`), along the
sweep (a) and across it (b): in landscape the sweep moves right and b runs
down; in portrait it moves up the screen and b runs right.

- Sites: the mark's centre, then candidates on a `0.025` jittered grid
  (noise seed 835) taken in noise order (seed 836) and kept when at least
  `0.10 + 0.09 r` from every site kept so far, with r from `0.25` to `0.60`
  behind the sweep line and to `0.80` ahead of it; none at `0 < a < 0.34`
  with `|b| < 0.24`, so the mark's arc reaches the beach line. 43 sites, 25
  of them swept; the nearest to the mark is `0.26` away.
- The sweep line at `a = 0.30`, `1.0 u` at 35 %, across the whole canvas,
  fading to 30 % of that from `0.30 s` to `1.00 s` either side of the mark.
- The beach line: at each b the furthest of the swept sites' parabolas,
  `a = (0.30 + a_i) / 2 - (b - b_i)^2 / (2 (0.30 - a_i))`, each the points
  as far from its site as from the sweep line, `1.4 u` at 60 %. The mark's
  arc has its vertex `0.15 s` (`0.75 m`) ahead of the ring centre; the site
  swept `0.001` before the line shows as a needle-thin arc.
- The diagram so far: each Voronoi edge between two swept sites (the
  Delaunay triangulation by Bowyer-Watson, exact; edges on the hull are
  rays), drawn only as far as the beach line has traced it, the points
  nearer their two sites than the sweep line, `1.2 u` at 40 %.
- A circle event still to come: the empty circle through three swept sites
  whose far side lies at least `0.03` ahead of the sweep line, radius
  `0.07` to `0.20`, at least `0.16` from the mark's centre, with
  `|b| + r <= 0.42`: centre `(0.238, 0.240)`, radius `0.137`. The circle
  dotted (`2.5 u` on, `4 u` off), `1.0 u` at 45 %; its centre, the Voronoi
  vertex the three arcs will meet at, a ring of radius `4.0 u`, `1.2 u` at
  70 %; the event point, its far side, a dot of radius `2.6 u` at 80 %.
- Swept sites are dots of radius `2.2 u` at 75 %; sites ahead of the sweep
  are rings of radius `3.0 u`, `1.1 u` at 55 %.
- The diagram, the beach line, the circle event and the swept sites are
  full to `0.20 s` from F and gone by `0.58 s`; the rings ahead are full to
  `0.40 s` and gone by `0.85 s`. The nearest line is `0.22 m` from the
  mark's ink.

### 7.47 `carino-47-gates`: logic, a full adder

The schematic of a one-bit full adder, the circuit every adder is made of,
drawn in the distinctive gate shapes and caught evaluating `1 + 0 + 1`. The
mark, `m = 0.15 s`, ring centre at `(0.50 W, 0.28 H)`, `0.32 H` in portrait.
The field's lift is centred on the mark.

- A grid `q = 0.019 s`, and `0.86 W / 38` in portrait. The schematic spans
  x -18 to 15 and y -8 to 11 in `q`; its origin is at `0.50 W - 1.2 q`
  across, so the gates (x -12.6 to 15) are centred under the mark, and
  `0.65 H - 1.5 q` down (`0.62 H - 1.5 q` in portrait), so the span's middle
  is at `0.65 H` (`0.62 H`).
- Gates, each `4 q` tall and `5 q` long, back edge and centre line given: XOR
  at (-12, -6) and (0, -4); AND at (0, 3) and (0, 9); OR at (10, 6). AND: a
  flat back, `3 q` straight, a half circle of radius `2 q`. OR: two cubics to
  the tip, (0, -2) (2.5, -2) (4.2, -1.2) (5, 0) and its mirror, over a
  concave back, the quadratic (0, 2) (1.2, 0) (0, -2). XOR: the OR with a
  second back `0.6 q` behind it. `1.6 u`, at 70 %.
- Nets, with A = 1, B = 0, Cin = 1: A at y -7 and B at y -5 into the first
  XOR, each tapped (A at x -16, B at x -18) down to the lower AND; Cin at
  y 0, branching at x -4 to the second XOR and the upper AND; P = A xor B
  from the first XOR, branching at x -2 to the same two; P.Cin and A.B into
  the OR; S out of the second XOR at y -4, Cout out of the OR at y 6. The
  inputs run in from the left edge and the outputs out to the right edge.
  The wires right angled, crossings without a dot, a dot of radius
  `0.20 q` (at least 2.5 px) at each of the four branch points.
- A net at 1 (A, Cin, P, P.Cin, Cout) is `1.5 u` at 80 %; a net at 0 (B,
  A.B, S) is `1.2 u` at 34 %, so the sum reads S = 0, Cout = 1.
- All of it fades to 35 % beyond `1.5 s` either side of centre, from `0.5 s`.

### 7.48 `carino-48-karnaugh`: logic, a Karnaugh map

The four-variable Karnaugh map of `F = B'D' + AD + CD`, its minimal cover
(the three essential prime implicants) looped, and the mark as the value of
one of its empty cells.

- Sixteen square cells of side `c = 0.165 s`, columns AB and rows CD in Gray
  code order (00, 01, 11, 10). The map is centred at `(0.50 W, 0.53 H)`,
  `0.42 H` in portrait.
- The mark, `m = 0.13 s`, box centred in the cell AB = 01, CD = 01 (second
  column, second row), which is 0. The field's lift is centred on it.
- Inner rulings `1.1 u` at 22 %, fading out within `1.00 m` of the mark's
  centre, from `0.64 m`, so the four round its cell open in their middles;
  the border `1.5 u` at 55 %.
- No letters: the variables are marked by Karnaugh's own bars, `0.28 c`
  outside the border, each inset `0.06 c` from the cell edges at both ends,
  with `0.10 c` end ticks toward the map, `1.3 u` at 55 %: A over the last
  two columns, B under the middle two, C left of the last two rows, D right
  of the middle two.
- A dot of radius `5 u` at 85 % in each of the ten cells that are 1.
- The loops: rounded rectangles, corner radius `0.26 c`, `1.6 u` at 65 %. CD
  is the whole third row, inset `0.12 c`; AD the 2 x 2 block of the last two
  columns and the middle two rows, inset `0.22 c`, so it sits inside the CD
  loop where the two overlap; B'D' the four corners, drawn as one loop
  wrapping round both edges: four rounded quarters, inset `0.12 c`, cut by
  the border.

### 7.49 `carino-49-automaton`: logic, Rule 30

The elementary cellular automaton Rule 30 grown from one live cell, the
figure Wolfram made famous, turned so that time runs out of the mark's mouth
to the right. The mark, `m = 0.17 s`, ring centre on F's height at `0.36 W`,
`0.30 W` in portrait, and on an ultrawide at `0.50 W - 0.30 s`, so the mark
and the figure together sit about the middle. The field's lift is centred on
the mark.

- Each generation is a column, computed from the one to its left by Rule 30:
  a cell's next state is bit `4l + 2c + r` of the number 30. The figure is
  turned a quarter turn, not mirrored, so a cell's left neighbour `l` is the
  one below it: the regular flank is the lower one, the random flank the
  upper.
- Cell pitch `p = 8 u`, rounded to whole pixels (at least 4). Each live cell
  is a square of side `p` less a gap of `round(0.22 p)` px (at least 1),
  on whole pixels, so every cell is the same cell and every gap is dark.
  Dead cells are not drawn.
- The seed sits on the mark's axis, its left edge `0.12 m` right of the
  mark's ink, and the figure opens from it at 45 degrees either side.
- Live cells at 36 %, fading by their distance from the seed, from `0.45 R`
  to nothing at `R`, so the figure ends on an arc. `R` is the largest that
  keeps the figure inside the margins: `sqrt(2)` times the distance from the
  axis to the `0.06 s` margin above and below, and no more than the distance
  from the seed to the right margin. In portrait the screen is too narrow for
  that, so the figure runs off the right edge, fading, with `R` at most
  `1.15` times the distance from the seed to the edge. That is 107 to 120
  generations on the landscape canvases, 130 at 1080 x 1920.

### 7.50 `carino-50-locus`: colour, the chromaticity diagram

The CIE 1931 (x, y) chromaticity diagram as it is printed in every colour
book, and the mark in the empty corner past the spectral locus, where the
imaginary colours are. The mark, `m = 0.19 s`, ring centre at (0.600, 0.700)
in the diagram's own units. The field's lift is centred on the mark.

- Scale: one unit of x and y is `k = min(0.74 H, 0.85 W)` px, or
  `min(0.84 W / 0.86, 0.60 H / 0.94)` in portrait. The figure, x -0.04 to
  0.80 and y -0.04 to 0.90, is centred across the width, and y 0.43 is at
  `0.53 H` (`0.46 H` in portrait).
- Axes: x from 0 to 0.8 along the bottom and y from 0 to 0.9 up the left,
  `1.2 u` at 40 %. Ticks stand outward, `1.1 u`: every 0.02, `6 u` at 30 %;
  every 0.1, `12 u` at 50 %.
- A registration cross at every 0.1 of x and y inside the axes: arms `5 u`,
  `1.0 u`, in the collection's dot colour, absent within `0.62 m` of the
  ring centre and full by `0.90 m`.
- The spectral locus, from the CIE's chromaticity coordinates every 5 nm,
  380 to 700 nm (10 nm past 670), through a Catmull-Rom spline: `1.7 u` at
  80 %. The line of purples closes it, dashed `10 u` on `6 u` off, `1.3 u` at
  45 %. A tick every 10 nm from 460 to 630, normal to the locus (the chord
  from 5 nm before to 5 nm after) and standing outward, away from D65, from
  `3 u` to `11 u` off it, `1.1 u` at 50 %; every 50 nm from `3 u` to `22 u`,
  `1.2 u` at 70 %. A tick that would reach x < 0.004, across the y axis,
  stands inward instead (500 nm everywhere, and 510 nm on landscape
  canvases), so the axis is never crossed.
- Two gamuts by their primaries: Display P3 (0.680, 0.320), (0.265, 0.690),
  (0.150, 0.060) dashed `12 u` on `7 u` off, `1.1 u` at 36 %; sRGB
  (0.640, 0.330), (0.300, 0.600), (0.150, 0.060) solid, `1.2 u` at 50 %, with
  a dot of radius `3 u` at 60 % on each primary. (Rec. 2020 is left out: its
  primaries sit on the locus, and its red-green side would run along it.)
- The Planckian locus from 1667 K to 25000 K by Kim et al.'s cubic fits,
  `1.3 u` at 55 %. Its isotherms at 2000, 2500, 3000, 4000, 5000 and
  10000 K, each the line normal to the locus in CIE 1960 (u, v) and 0.012
  either side of it there, `1.1 u` at 45 %. None at 6500 K: D65 marks it.
- The white point D65, (0.3127, 0.3290): a circle of radius `max(5 u, 4 px)`,
  `1.2 u`, round a dot of radius `max(1.6 u, 1.3 px)`, at 70 %. The
  Planckian locus is cut away for `3 u` round the circle, so the marker
  stands in its own gap.

### 7.51 `carino-51-gamut`: colour, every colour there is, as light

The CIE 1976 UCS (u', v') diagram filled with its own colours, the gamut of
human vision on the chart that spaces colours more nearly as the eye does,
and the mark on the white point, where every hue runs out. Field `#050505`
lifted to `#0d0d0d` as in 7.1, on the mark. The mark, `m = 0.15 s`, ring
centre on D65, (u', v') = (0.1978, 0.4683), from (x, y) (0.3127, 0.3290).

- Scale: `k = 1.20 s` px per unit of u' and v'. The figure, u' 0 to 0.623
  and v' 0.016 to 0.587, is centred across the width (u' 0.3117 on `0.50 W`)
  and v' 0.3013 is at `0.52 H` (`0.46 H` in portrait), which puts the mark
  at about `0.32 H` (`0.35 H` in portrait).
- The boundary: the spectral locus of 7.50 taken point by point into u'v'
  (`u' = 4x / (-2x + 12y + 3)`, `v' = 9y / (-2x + 12y + 3)`), closed by the
  straight line of purples.
- Inside it, each pixel is the colour of its own chromaticity: (u', v') back
  to (x, y) (`x = 9u' / (6u' - 16v' + 12)`, `y = 4v' / (6u' - 16v' + 12)`),
  to XYZ at Y = 1, to linear sRGB by the IEC 61966-2-1 matrix, scaled to unit
  length, and a soft minimum of the three channels and 0 (log-sum-exp, `tau`
  0.10) taken off, so that no channel is negative and the gamut's edges
  leave no creases. Then it is scaled so that its OKLab lightness is
  `1 + 0.25 w`, where `w = (a cos 110° + b sin 110°) / (sqrt(a² + b²) + 0.02 L)`
  is how far its hue leans toward yellow (OKLab hue 110°). Lightness is so a
  smooth function of hue alone: brightest at yellow, darkest at blue, and
  with no dip toward any primary, so no spokes.
- It is light, so it is added: 7.2 % times `0.45 + 0.55 p^1.6`, where `p` is
  the excitation purity in u'v', the distance from D65 over the distance from
  D65 to the boundary on the same ray. So the colours deepen toward the locus
  and the neutral centre keeps a dim grey floor.
- The spectral locus itself, `1.6 u`, adds a further 7.2 % of the same
  colours.
- A tick every 10 nm from 460 to 630, normal to the locus in u'v' (the chord
  from 5 nm before to 5 nm after) and standing outward from `4 u` to `16 u`
  off it (`24 u` every 50 nm), `1.4 u`, each one a single colour: its own
  tabulated (x, y) through the rule above, brightest channel 1, at 40 %.
- The light stops in a clean cut, one pixel wide, `0.58 m` from the ring
  centre. Budget 0.060; the mean is 0.006 to 0.011 by canvas, and 99 % of
  pixels are no brighter than 124 of 255 in any channel.

### 7.52 `carino-52-observer`: colour, the standard observer

The CIE 1931 2-degree colour-matching functions, x̄, ȳ and z̄, on one
chart, 380 to 780 nm across and 0 to 2.0 up, and the mark in the empty
quarter over the red end, where all three have died away. The mark,
`m = 0.17 s`, ring centre at (715 nm, 1.15). The field's lift is centred on
the mark.

- The chart is `min(1.15 s, 0.66 W)` wide and `0.56 s` tall, centred across
  the width, its baseline at `0.78 H`. In portrait it is `0.84 W` wide and
  `0.70 W` tall, its baseline at `0.68 H`.
- Axes: along the bottom and up the left, `1.2 u` at 40 %. Ticks stand
  outward, `1.1 u`: every 10 nm and every 0.1, `6 u` at 30 %; every 50 nm
  and every 0.5, `12 u` at 50 %.
- A registration cross at every 50 nm from 400 to 750 and every 0.5 from 0.5
  to 2.0: arms `5 u`, `1.0 u`, in the collection's dot colour, absent within
  `0.62 m` of the ring centre and full by `0.90 m`.
- The curves are Wyman, Sloan and Shirley's (2013) multi-lobe fit, sums of
  piecewise Gaussians `g(λ; μ, σ1, σ2) = exp(-(λ - μ)² / 2σ²)`, `σ = σ1`
  below `μ` and `σ2` above, sampled every 0.5 nm:
  - x̄ = 1.056 g(599.8, 37.9, 31.0) + 0.362 g(442.0, 16.0, 26.7)
    − 0.065 g(501.1, 20.4, 26.2), the double hump: `1.8 u` at 85 %;
  - ȳ = 0.821 g(568.8, 46.9, 40.5) + 0.286 g(530.9, 16.3, 31.1), the
    eye's sensitivity to brightness: `1.5 u` at 62 %;
  - z̄ = 1.217 g(437.0, 11.8, 36.0) + 0.681 g(459.0, 26.0, 13.8), the tall
    spike at 1.78 near 448 nm: dashed `12 u` on `7 u` off, `1.5 u` at 55 %.

### 7.53 `carino-53-board`: gaming, a game of go

A go board seen from above with a game in its opening, and the mark beside
it. The mark, `m = 0.18 s`, box centre `0.40 s` left of F (portrait:
`(0.50 W, 0.235 H)`). The board's centre is `0.21 s` right of F and
`0.01 s` below it (portrait: `(0.50 W, 0.615 H)`). The field's lift is
centred on the mark.

- The grid: nineteen lines each way, its height `0.68 s` (`0.80 s` in
  portrait). As on a real board the lines are 22.0 mm apart across and
  23.7 mm along, so each square is a little taller than wide; a millimetre
  is one 22nd of the spacing across. Lines `1.1 u`, square caps, at 34 %;
  the edge of the grid `1.8 u`, at 40 % (firmer in the white collection,
  below).
- The wood round it: 424 by 455 mm, centred on the grid, corners rounded
  6 mm, `1.2 u` at 20 %.
- The nine star points, where no stone covers them: dots of radius 2.0 mm
  at 70 %.
- The stones, radius 0.475 of the spacing across (20.9 mm). In the white
  collection as a game record prints them: black ones a tone at 30 % with
  an outline `1.4 u` at 80 %, white ones the outline alone, `1.4 u` at
  62 %. On the dark and the blue fields the ink is the light, so the
  colours swap what they are drawn with (3.5): white stones take the tone
  at 30 % with the `1.4 u` outline at 62 %, and black stones keep the
  field's dark inside a heavier outline, `2.2 u` at 80 %. The grid stops
  `1.5 u` short of every stone. The last move carries a ring of half the
  stone's radius (0.48), `1.2 u` at 62 %.
- In the white collection the board's edges are drawn firmer, so it reads
  as a board before a grid: the wood `1.6 u` at 30 % and the grid's edge
  `2.4 u` at 48 %.
- The position, column and row from the upper left, 0 to 18. Black:
  (15,3) (16,3) (14,2) (13,1) (5,2) (8,2) (3,15) (2,13) (14,16) (13,16)
  (12,16) (15,9) (6,14) (10,16) (9,9) (16,7) (6,11). White: (16,2) (15,2)
  (14,1) (15,1) (3,3) (2,5) (5,16) (8,16) (16,15) (15,16) (14,15) (13,15)
  (11,15) (16,12) (2,9) (10,14) (9,12), the last move. Seventeen each,
  black having moved first. Upper right, the 3-3 invasion under black's
  4-4 point: white R17, black R16, white Q17, black P17, white P18, black
  O18, and white connecting at Q18. Upper left, white's 4-4 point
  approached by black's knight's move at F17, answered by white's knight's
  move from the 4-4 point on the far side at C14, black extending two
  spaces to J17, and white extending from C14 to C10. Lower left the same
  with the colours swapped: black's 4-4, white's approach at F3, black's
  answer at C6, white's extension to J3. Along the bottom black crawls on
  the third line under white's wall on the fourth, and white blocks at Q3.
  Every group has a liberty, and the code asserts it.

### 7.54 `carino-54-polyhedra`: gaming, a set of dice

The six polyhedral dice of a role-playing set as wireframes, orthographic,
with the mark in the middle of the row and larger than any of them. On a
landscape canvas, with `p = min(0.25 s, 0.124 W)`: the mark, `m = p`, box
centre on F; the dice on F's height at `1.15 p`, `2.15 p` and `3.15 p`
either side of F, d4 d6 d8 on the left from the outside in, d10 d12 d20
on the right from the inside out, each fitting a circle `0.62 p` across.
In portrait the mark, `m = 0.19 s`, has its box centre at
`(0.50 W, 0.29 H)`, and the dice stand in two rows of three below it, d4
d6 d8 over d10 d12 d20, at `0.20 W`, `0.50 W` and `0.80 W` across and
`0.525 H` and `0.675 H` down, each `0.20 s` across. The field's lift is
centred on the mark.

- The solids, from their vertices: the tetrahedron, cube, octahedron,
  dodecahedron and icosahedron with their usual coordinates (the last two
  from the golden ratio), and the d10, the pentagonal trapezohedron: two
  apexes at height `h` and a zigzag of ten round the waist at `+/- z`,
  36 degrees apart, with `h = z (1 + cos 36) / (1 - cos 36)` so that every
  kite is flat. Faces and edges are found as the convex hull (4, 6, 8, 10,
  12, 20 faces; 6, 12, 12, 20, 30, 30 edges).
- Each rests on a face as it would on the table (the d4 with a vertex up,
  the d10 on a kite), is turned about the vertical, and is seen from 26
  degrees above the table, the same height for all six. The turns: d4 54
  degrees, d6 299, d8 75 (so its outline is a hexagon round a triangle
  pointing down), d10 242 (its kites fanning from the upper apex), d12 198
  (a pentagon face toward the top front), d20 73. No face is within 13
  degrees of edge-on, where its edges would draw doubled; the code asserts
  the least |n_z| is at least 0.2 (it is 0.23 for the d20, 0.28 for the
  d8, 0.44 for the rest).
- An edge is seen when either face it joins looks toward the eye. Seen
  edges `1.5 u`, round caps, at 72 %; hidden edges dashed as a drawing
  dashes them, `7 u` on and `6 u` off, `1.0 u` at 24 %.

### 7.55 `carino-55-billiards`: gaming, a kick shot

A nine-foot pool table drawn to scale from above, with one shot played on
it, and the mark on the centre spot. Inches, with the cushion noses
enclosing 100 by 50 centred on the table, `x` along it from the head
toward the foot and `y` across, top to bottom. On a landscape canvas the
table is centred on F, head to the left, at `0.70 H / 63` px to the inch
on an ultrawide and `0.60 H / 63` on a wide or 16:10 one (its rail is 63
in across); in portrait it stands on end, head at the bottom, centred at
`(0.50 W, 0.50 H)`, at `0.66 W / 63`. The mark is 15.3 in across at the
table's scale (`m = 0.17 s` on an ultrawide), box centre on the table's
centre. The field's lift is centred there.

- The rail: the outside of the wood, 6.5 in beyond the noses, corners
  rounded 3 in, `1.3 u` at 26 %.
- The cushions: six noses between the pockets, `1.3 u` at 46 %. Corner
  mouths are 4.75 in across, side mouths 5.25 in, and each nose ends in its
  jaws, angled back across the cushion's 2 in. The cushion's back, where it
  meets the wood, `1.0 u` at 18 %.
- The pockets: circles `1.3 u` at 46 %, radius 2.6 in at the corners
  (centres 1.4 in beyond both noses) and 2.7 in at the sides (2.6 in
  beyond).
- The sights: diamonds every 12.5 in, six on each long rail and three on
  each short one, on the middle of the wood between the cushion's back and
  the rail's edge (4.25 in beyond the nose), 1.65 by 1.1 in, at 55 %.
- The head string, 25 in from the head cushion, dashed `10 u` on and `8 u`
  off, `1.0 u` at 20 %; the head and foot spots as crosses 1.8 in across,
  `1.2 u` at 46 %.
- Balls 2.25 in across, drawn as a diagram draws them: the object balls a
  tone at 30 % with an outline `1.4 u` at 80 %, at (34, -2), (-22, 14),
  (-14, -17), (36, -14), (-40, -6) and (14, 19); the cue ball the outline
  alone, in the kitchen at (-40, 20).
- The shot, a one-rail kick: the ball at (34, -2) into the lower corner
  pocket at the foot, leaving at 59 degrees to the long rail, 14 off the
  pocket's bisector. The straight line to it is blocked by the ball at
  (-22, 14). The ghost ball, where the cue ball must be at contact, is one
  ball's width back along the object ball's line, a dashed circle (`5 u`
  on, `4 u` off), `1.1 u` at 36 %. The cue ball reaches it off the top
  cushion by the mirror law on the line one ball radius inside it (the
  ghost ball reflected in that line): it strikes at x 10.1, comes into the
  ghost ball from behind for an 18 degree cut, and passes no nearer than
  11 in to the centre. The code asserts the rules of the table: the cut at
  most 45 degrees, the rail struck clear of the jaws, the object ball's
  line within 15 degrees of the pocket's bisector, every ball at least
  2.75 in from the cue ball's path and the object ball's, and the straight
  line truly blocked. The cue ball's path `1.4 u` at 60 %, with a head 1.6
  in long at the ghost ball; the object ball's path dashed (`8 u` on,
  `6 u` off), `1.3 u` at 50 %, its head 3.4 in short of the pocket's
  corner.
- The cue, behind the cue ball on the line of the shot, an inch off it: 58
  in long, its tip 13 mm across and its butt 30 mm, outlined `1.2 u` at
  46 %, with the ferrule's line half an inch from the tip and the wrap's 30
  in from it. It leaves the table over the rail by the lower head corner
  and runs off the canvas on every shape.
- All the line work is gathered into one coverage, the strongest mark
  winning where two overlap, before it goes on the field.

### 7.56 `carino-56-threephase`: energy, three-phase power

The textbook phasor diagram of a star-connected three-phase supply, the mark
as its neutral point: the three phase voltages 120 degrees apart, the delta
their tips close, and the three line voltages, `sqrt 3` as long and 30 degrees
ahead. The mark, `m = 0.16 s`, ring centre at C: on F on a landscape canvas
(`0.50 W, 0.50 H`), and at `(0.50 W, 0.36 H)` in portrait. The field's lift is
centred on C, with a gold haze of sigma `0.26 s` that peaks at `#19140d`.
Angles below are counter-clockwise from the right, y up.

- The circle of the phase voltages, radius `R = 0.19 s` round C, which is also
  the delta's circumcircle: `1.0 u`, at 22 %.
- The phase voltages V1N at 90 degrees (straight up), V2N at -30 (lagging 120)
  and V3N at 210 (lagging 240). Each runs from `0.59 m` from C (the mark's
  outer radius plus `0.16 m`) to the circle, `1.6 u`, at 85 %, with a filled
  head `0.024 s` long and `0.017 s` wide.
- The delta: the triangle through the three tips, whose sides are the line
  voltages V12 = V1N - V2N, V23, V31; dashed `5 u` / `5 u`, `1.0 u`, at 34 %.
- The line voltages V12 at 120 degrees, V23 at 0 (out through the mouth) and
  V31 at 240, each parallel to its side of the delta: from `0.59 m` to
  `sqrt 3 R`, `1.3 u`, at 58 %, with a head `0.020 s` long and `0.0136 s`
  wide.
- The angles, as dimension arcs round C (`1.0 u`, at 40 %, a head `0.011 s`
  long and `0.0076 s` wide at each end, touching the phasors): 120 degrees
  from V1N to V3N at radius `0.64 R`, and 30 degrees from V2N to V23 at
  `0.74 R`.
- Which way they turn: an arc at `R + 0.040 s` on the open left side, from 145
  to 185 degrees, `1.2 u`, at 45 %, with a head `0.016 s` long and `0.011 s`
  wide pointing counter-clockwise (down on the screen).
- Portrait only, under the figure: one cycle of the three phase voltages,
  `A sin(theta + 2 pi t / L)` with `A = 0.085 s`, `L = 0.64 s` and theta each
  phasor's angle, so each wave starts at its phasor's height. Time runs right
  from `0.32 s` left of C; the time axis lies `1.5 R + 0.11 s + A` below C.
  Waves `1.5 u`, at 70 %: V1N solid, V2N dashed (`14 u` on, `7 u` off), V3N a
  chain line (`16, 5, 2.5, 5 u`). The axes `1.1 u`, at 30 %: time from
  `0.02 s` before the start to `0.04 s` past the cycle, amplitude `1.15 A`
  either side at the start; a tick every 30 degrees of phase, `0.007 s` long,
  at 30 %, and every 120 degrees `0.016 s` long, at 40 %.
- No other line work: on a landscape canvas the diagram stands alone.

### 7.57 `carino-57-gears`: manufacturing, a gear train

A drawing of meshing involute spur gears, the mark as the shaft of the
largest. Pressure angle 20 degrees, addendum one module, dedendum 1.25
modules, and a backlash of 0.14 modules per flank so that every pair of teeth
reads apart. The mark, `m = 0.17 s`, ring centre on the main gear's centre C.
The field's lift is centred on C.

- The train, each gear placed on the line of centres from the one it meshes
  with, at the sum of the two pitch radii, and turned so that its teeth sit
  centred in the other's gaps (directions in degrees, y down). Every pinion
  has 18 teeth, above the 17 at which a 20 degree tooth is undercut.
  - Ultrawide: module `0.0145 s`, C at `(0.50 W - 0.14 s, 0.50 H - 0.02 s)`;
    40 teeth with a tooth straight up; 18 teeth from it at -20 degrees (up
    and to the right); 28 teeth from the 18 at +35 degrees; 22 teeth from the
    40 at 158 degrees.
  - Wide: the same train without the 22 and at a finer module, `0.0125 s`, so
    that it keeps to the middle of the canvas; C at `(0.50 W - 20 modules,
    0.50 H)`, which centres the cluster across the width.
  - Portrait: module `0.0145 s`, C at `(0.50 W, 0.34 H)`; 40 teeth; 18 from it
    at 62 degrees; 28 from the 18 at 118 degrees.
- Each tooth outline is the involute of the base circle from the root (or the
  base circle, whichever is larger) to the tip, the tip and root as arcs, a
  radial flank below the base circle. `1.4 u`, at 70 %.
- The pitch circles and the centre lines as chain lines (`16, 5, 2.5, 5 u`),
  `1.0 u`, at 26 %; the centre lines run `0.035 s` past the tip circle, and
  the main gear's stop `0.02 s` outside its bore.
- The main gear's bore is clear of the mark by `0.10 m + 0.014 s` (radius
  `0.53 m + 0.014 s`), a plain circle: the mark is the shaft. Every other bore
  has radius 0.20 of its pitch radius and a keyway at the top, 0.50 of its
  radius wide and 0.22 deep. `1.3 u`, at 60 %.
- Lightening holes in the 40 (six) and the 28 (five), centred between the
  bore and the root circle, of radius 0.22 of that gap, the first half a
  hole's spacing on from the first tooth, `1.2 u`, at 50 %. The 28 also has a
  hub circle at 0.30 of its pitch radius, `1.0 u`, at 30 %.
- All of it fades to 45 % beyond `1.7 s` from C, from `0.7 s`.

### 7.58 `carino-58-candles`: finance, a candlestick chart

A price chart of daily candles that arrives at the mark: the last close is on
the mark's centre line, the mark stands where the next candle would be, and
the field to its right is the future, empty but for a short last-price
marker. The mark, `m = 0.18 s`, ring centre at M: `0.68 W` (ultrawide),
`0.70 W` (wide and portrait), at `0.42 H` (`0.40 H` in portrait). The field's
lift is centred on M, with a gold haze of sigma `0.26 s` that peaks at `#18130d`.

- One candle every `p = 0.024 s`, the last one's centre `0.57 m + 0.5 p`
  left of M, so it stops short of the mark's clear space; the series runs back
  from there to the left edge. Price is in `s` below M's centre line, scaled
  by 1.6 in portrait (a chart fits its axis to the screen).
- The series, walked back from now (k = 0 at the last candle): a trend
  `0.20 (1 - exp(-k / 38)) + 0.045 sin(k / 9 + 0.6) + 0.025 sin(k / 3.7) +
  0.07 exp(-((k - 13) / 7)^2)`, plus an AR(1) wander `e(k) = 0.86 e(k-1) +
  0.014 n`, shifted so that the last close is 0. Each open is the previous
  session's close plus `0.002 n`; the wicks stand `0.002 + 0.006 |n|` above
  and below the body. `n` is roughly normal, a sum of three uniforms from the
  hash (seeds 61 to 83), so the series is the same on every canvas.
- Candle bodies `0.60 p` wide, `1.2 u` at 75 %: hollow when the session rose,
  filled at 28 % inside that outline when it fell, the monochrome
  convention. Wicks `1.2 u`, at 70 %, stopping at the body.
- A 20-session moving average of the closes under the candles, `1.3 u`, at
  40 %.
- Volume along the bottom, its base line `0.38 s` below M (scaled as the
  price is), `1.0 u` at 30 %, running from the left edge to one session past
  the last candle: one vertical hairline per candle on its centre, `1.2 u`, at
  30 %, `0.018 s + 0.040 s h^2 + 0.25 |close - open|` tall (`h` from the
  hash, seed 79).
- The last price: a short marker on M's centre line beyond the mark, dashed
  (`6 u` / `5 u`, `1.0 u`, at 45 %) from `0.14 m` beyond the mark's ink for
  `0.22 s` (never closer than `0.05 s` to the right edge), ending in a filled
  head `0.014 s` long and `0.011 s` wide that points back at the mark. The
  rest of the right-hand field is empty.
- The price grid: a line every `0.06 s` (scaled as the price is) registered to
  M, from `0.12 s` above to `0.30 s` below (8 lines), in the collection's dot
  colour, `1 u` wide, snapped to whole pixels, absent within `0.12 m` of the
  mark's ink box and full by `0.30 m`. The line on M's centre stops at M, so
  that the last-price marker stands alone beyond the mark.
- All of it fades to 35 % beyond `2.0 s` either side of M, from `0.6 s`.

### 7.59 `carino-59-routes`: logistics, the hub and its lanes

An air-freight route map on a Mercator chart, the mark as the hub. The mark,
`m = 0.18 s`, ring centre at `(0.46 W, 0.50 H)` (on F in portrait), stands
for Mexico City (19.44 N, 99.07 W), and the chart is centred there: one
degree of longitude is `0.0075 s`, and north is `0.0075 s` per degree of
Mercator northing, `ln tan(45 deg + lat / 2)` in degrees. The field's lift
is centred on the mark.

- Hubs, by latitude and longitude: Los Angeles (33.94, -118.41), Miami
  (25.79, -80.29), New York (40.64, -73.78), Bogota (4.70, -74.15), Lima
  (-12.02, -77.11), Sao Paulo (-23.43, -46.47), Santiago (-33.39, -70.79),
  Madrid (40.47, -3.56), Frankfurt (50.03, 8.57), Dubai (25.25, 55.36), Hong
  Kong (22.31, 113.91), Shanghai (31.14, 121.81), Tokyo (35.77, 140.39),
  Honolulu (21.32, -157.92), Papeete (-17.55, -149.61), Sydney (-33.95,
  151.18). Each is a ring of radius `5 u` (never under 3.5 px), `1.3 u`,
  round a dot of radius `1.8 u` (never under 1.2 px), at 80 %, and is left
  out within `0.06 s` of an edge.
- Routes are great circles, drawn as they fall on the chart, so the long ones
  bow toward the pole. From the hub to Los Angeles, Miami, Bogota, Lima, Sao
  Paulo, Santiago, Madrid and Frankfurt: `1.3 u`, at 50 %. Between hubs: Los
  Angeles to Tokyo, to Hong Kong, to Honolulu and to Papeete, Honolulu to
  Sydney, Santiago to Papeete, New York to Frankfurt and to Madrid, Miami to
  Sao Paulo, Bogota to Madrid, Frankfurt to Dubai and to Shanghai, Dubai to
  Hong Kong, Tokyo to Shanghai, Shanghai to Hong Kong: `1.1 u`, at 26 %.
  Routes are absent within `0.62 m` of the mark's centre and full by
  `0.80 m`, and fade out over the last `0.06 s` before every edge. A route
  that ends at a hub left out at the margin is not drawn, so no lane ends
  where no hub is.
- The chart: a cross every 15 degrees of latitude and longitude, to 75
  degrees, arms `5 u`, `1.0 u`, at 24 %; on the equator, instead, a dashed
  line, dashes `10 u` and gaps `8 u`. Absent within `0.80 m` of the mark's
  centre and full by `1.10 m`.
- All of it, hubs included, fades to 30 % beyond `1.3 s` either side of the
  mark, from `0.5 s`, and to nothing from `1.05 s` to the antimeridian of
  the hub, `180` degrees (`1.35 s`) either side; a route that crosses it is
  drawn again from the other side.

### 7.60 `carino-60-pivots`: agriculture, a farm of centre pivots

A patch of farmland on the survey grid as it is seen from the air: square
sections bounded by roads, most of them watered by centre pivots, four to the
section with dry corners between, as on the plains. The mark, `m = 0.17 s`,
ring centre on F, in the middle of its own section, which is left as the
yard. Away from the patch the field is plain.

- Sections are `0.30 s` square, registered so that F is a section's centre.
  A section is farmed when its centre is on the canvas (a section is drawn
  whole or not at all) and within `0.85 s` of F, and a slow noise (fbm, 3
  octaves, seed 88, sampled at the centre's offset from F over `0.9 s`) plus
  `0.20` times (1 minus that distance over `0.85 s`) is above `0.02`. The
  yard counts as farmed.
- A farmed section's strength is 1 within `0.25 s` of F, falling by a
  smoothstep to 0 at `1.0 s`, by its centre's distance; a road's by its
  midpoint's. Every opacity below is multiplied by it.
- A centre pivot of reach R: the watered disc, a flat tone at 4 %; the
  tracks of its five inner towers, circles at R/6 to 5R/6, `1.0 u`, at 14 %;
  its edge, `1.0 u`, at 30 %; the arm, from the pivot to the edge, `1.3 u`,
  with a dot of radius `2.2 u` at each of its six towers (every R/6, the
  last on the edge) and of `3.0 u` at the pivot, at 36 %.
- Each farmed section draws a number (seed 71). Below 0.48, four
  quarter-section pivots of reach `0.225` of the section, centred on the
  quarters; a quarter lies fallow when a second draw (seed 63) is below
  0.22. From 0.48 to 0.64, one pivot of reach `0.47` of the section. The arm
  points at an angle drawn from seed 61; the four quarter arms, taken
  north-west, north-east, south-west, south-east, turn a further `1.9`
  radians each. From 0.64 to 0.84, ploughed: straight furrows every `9 u`,
  `1.0 u`, at 10 %, along or across the section (seed 64), stopping
  `0.022 s` short of the roads. Above 0.84, fallow: the roads alone.
- Roads on every side of every farmed section: `1.2 u`, at 18 %. A side is
  left out when its draw (seed 65) is below 0.14, so a few roads stop at a
  corner.
- All of it fades to nothing in the top band.

### 7.61 `carino-61-approach`: aviation, an ILS approach

An instrument approach as the chart draws it, in plan and in profile, with the
mark as the final approach fix. The mark, `m = 0.15 s`, ring centre at
`(0.50 W + 0.06 s, 0.50 H)`; the field's lift is centred on the mark. One
nautical mile is `0.075 s`; the course runs left to right, north up.
Distances below are along the course from the fix. Everything is absent
within `0.62 m` of the mark's centre and full by `0.80 m`. Arrowheads are
`9 u` long.

- Plan, on the mark's axis: the final approach course from the initial
  approach fix at `-6.4` nm to `0.45` nm short of the threshold, `1.4 u`, at
  60 %. Triangles (`7 u`, `1.3 u`, at 75 %) at the initial fix and at the
  intermediate fix, `-3.4` nm.
- The hold at the initial fix: inbound on the course, left turns of 1 nm
  radius, 3 nm legs, `1.2 u`, at 46 %, an arrowhead on each leg. A feeder,
  3.6 nm long, comes in from the south-west at 35 degrees to the course,
  `1.1 u`, at 30 %, with an arrowhead just short of the fix.
- The localizer feather: from `1.2` nm to `3.7` nm out from the threshold,
  widest (`0.34` nm either side) at `3.25` nm, `1.1 u`, at 55 %; its right
  half (seen inbound) shaded at 10 %. The middle marker: an ellipse across the
  course at `0.55` nm out, `0.34` by `0.13` nm, `1.1 u`, at 60 %.
- The runway, 3000 m from `5.6` to `7.2` nm, drawn `0.09` nm wide: the
  pavement toned at 10 %, its outline `1.3 u` at 80 %, a dashed centreline
  (`6 u`, `5 u`), `1.0 u`, at 55 %, from `0.13` nm in from each end.
  Approach lights for 2400 ft before the threshold, at 70 %: a dot of radius
  `1.5 u` every 200 ft where 200 ft is at least 4 px, else one line,
  `1.0 u`; and a crossbar `0.14` nm across at 1000 ft, `1.2 u`. The
  localizer antenna, a `6` by `14 u` box across the course, `0.16` nm beyond
  the far end; the glide-slope antenna, a circle of radius `3 u`, `0.17` nm
  past the threshold and `0.165` nm right of the centreline; both `1.0 u`,
  at 60 %.
- The missed approach, dashed (`9 u`, `6 u`), `1.2 u`, at 46 %: from `0.1`
  nm past the far end straight on to `0.5` nm, a left turn of `0.8` nm
  radius onto north, north to `3.4` nm from the course and an arrowhead; its
  holding fix, a triangle `3.95` nm north of the course.
- Profile, `0.34 s` under the course, 1000 ft to `0.042 s`, with the plan's
  distances: the ground, from `0.8` nm before the initial fix to `1.6` nm
  past the far end, `1.2 u`, at 40 %; the runway on it, 70 ft high, `1.0 u`,
  at 70 %; the path, `1.5 u`, at 75 %, level at 3000 ft from the initial to
  the intermediate fix (a `6 u` triangle there), down to the glide-slope
  intercept altitude (1830 ft, 318 ft a mile above a 50 ft threshold
  crossing) at `-1.6` nm, level to the fix, and down the 3 degree glide
  slope to the threshold. A lightning arrow onto the path at the fix,
  `1.2 u`, at 75 %, its head `8 u`; the missed approach climbing, dashed,
  from the decision altitude (200 ft) to 2000 ft `1.2` nm past the far end;
  dotted stems (`3 u`, `4 u`), `1.0 u`, at 26 %, from the ground to the path
  at the initial and intermediate fixes, the fix, the middle marker and the
  threshold.
- Portrait: the plan turned 90 degrees clockwise, the course running down,
  one mile `0.060 s`, the mark's ring centre at `(0.50 W, 0.47 H)`. The
  profile is not turned: a strip below the plan, its ground line at
  `0.90 H`, its 16 nm (from `0.8` nm before the initial fix to `1.6` nm past
  the far end) across `0.10 W` to `0.90 W`, heights still 1000 ft to
  `0.042 s`.

## 8. Files

- `out/<W>x<H>/carino-NN-name.png`: 8-bit RGB PNG, no alpha, an `sRGB` chunk,
  no text metadata. That is the dark collection; the others are
  `carino-white-NN-name.png`, `carino-blue-NN-name.png` and
  `carino-pink-NN-name.png`, the number and the name being the design's.
- `out/manifest.json`: for each file its size, SHA-256, mean luminance and
  where its mark is.
- `out/preview.jpg` and `out/preview-portrait.jpg`: numbered contact sheets
  of the dark collection; `preview-white*.jpg`, `preview-blue*.jpg` and
  `preview-pink*.jpg` of the others.

## 9. Acceptance checks

`make_wallpapers.py --check` runs them on every file. Report the counts as
they are.

1. The size is the canvas's, the mode is 8-bit RGB, and there is no alpha.
2. Where the design has a solid mark, every pixel the mark fully covers is
   exactly the collection's mark colour (3.5).
3. The mark's ink box, measured from those pixels, is within 2 px of the box
   predicted from section 3.1.
4. The mean relative luminance is inside the budget of section 6.
5. In the top 4 % of the height, where the bar is, nothing is more than 40
   levels brighter than the design's field.
6. Away from the mark, at least one horizontally adjacent pixel pair in five
   differs, which shows the dither is present.
7. Rendering the file again gives the same pixels, and the file on disk still
   has the SHA-256 the manifest recorded.
