# Carino Systems wallpapers: generation prompt

Give this whole file to whoever renders the set: a coding agent, or a person
writing the generator. It is self-contained. `make_wallpapers.py` in this
folder is the implementation of it, and the two must agree: change the prompt
first, then the code.

---

## 1. Task

Produce the Carino Systems desktop wallpaper collection: **ten designs, each
rendered natively at every canvas in section 4**, as deterministic procedural
images.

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

- One solid mark at most, and it is exactly `#eab308` in every pixel it fully
  covers.
- Clear space: the bowl stays empty, and nothing but the field's own glow
  comes within `0.10 m` of the mark's ink. The exceptions are named: the
  drawing in 7.6, and the blueprint's ruling, which runs under the lockup as
  it does in the banners.
- Leave most of the canvas as quiet field. Only 7.8 fills its frame.
- Brightness budget, as mean relative luminance of the finished image: Gold
  designs at most 0.030, Aurora at most 0.060, Blueprint at most 0.110 (its
  paper alone is 0.077). Daylight is the one light design and is at least
  0.80.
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

## 7. The ten designs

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

## 8. Files

- `out/<W>x<H>/carino-NN-name.png`: 8-bit RGB PNG, no alpha, an `sRGB` chunk,
  no text metadata.
- `out/manifest.json`: for each file its size, SHA-256, mean luminance and
  where its mark is.
- `out/preview.jpg` and `out/preview-portrait.jpg`: numbered contact sheets.

## 9. Acceptance checks

`make_wallpapers.py --check` runs them on every file. Report the counts as
they are.

1. The size is the canvas's, the mode is 8-bit RGB, and there is no alpha.
2. Where the design has a solid mark, every pixel the mark fully covers is
   exactly `#eab308`.
3. The mark's ink box, measured from those pixels, is within 2 px of the box
   predicted from section 3.1.
4. The mean relative luminance is inside the budget of section 6.
5. In the top 4 % of the height, where the bar is, nothing is more than 40
   levels brighter than the design's field.
6. Away from the mark, at least one horizontally adjacent pixel pair in five
   differs, which shows the dither is present.
7. Rendering the file again gives the same pixels, and the file on disk still
   has the SHA-256 the manifest recorded.
