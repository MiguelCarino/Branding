# Carino test cards

Wallpapers that are also measuring instruments. `make_testcards.py` draws them;
the images are in `out/testcards/`.

Every card is drawn at each screen's own size. **Show it 1:1** (wallpaper set to
"center" or "fill" at the screen's native resolution, image viewer at 100 %,
no scaling in the OS): the 1-pixel patterns are exact only then. Nothing is
dithered, so every patch is exactly the 8-bit value written on it. The files
are sRGB, tagged as such.

## The cards

| File | What it shows | What to look for |
|------|---------------|------------------|
| `carino-test-01-calibration` | 100 % and 75 % colour bars, 11 grey steps, near-black (1–16) and near-white (239–254) patches, 1 and 2 px checkers and lines, centre grid, the circle, RGB ramps | the circle is round (aspect); the crosshair is in the middle; you can see patch 2 or 3 on black and 253 on white (brightness and contrast set right); the checkers are crisp, not grey or moiré (scaling off) |
| `carino-test-02-ramps` | smooth grey and RGB ramps (each code the same width), 64/32/16 steps, near black 0–31, near white 224–255, and 16–235 | smooth ramps without visible steps (bit depth, dithering); in video, the 0–31 band keeps its steps (no crushed blacks) |
| `carino-test-03-radiology-qc` | 18 grey levels (0–255 in steps of 15), each with a ±3 target; 0 %/5 % and 100 %/95 % squares; line pairs at full and at low contrast (124/132); numerals 32 to 1 code values off the background; ramps | in the manner of the AAPM TG18-QC pattern: every ±3 target visible, both 5 % and 95 % squares visible, line pairs resolved, and how many numerals you can read (1 or 2 on a good diagnostic display) |
| `carino-test-04-sharpness` | a zone plate reaching 0.5 cycles/px at its edge, a sine Siemens star, a 5° slanted edge, multiburst gratings 0.05–0.5 cycles/px | the zone plate shows one set of rings, no phantom circles (scaling or aliasing); the 0.5 burst is still black/white lines; the slanted edge is clean (sharpening halos) |
| `carino-test-05-chroma` | coloured text on coloured grounds, 1 px colour stripes and checkers, coloured 1 px lines, hue ramps, saturated edges | text stays sharp and its colour doesn't bleed; red/blue stripes stay stripes (they turn purple under 4:2:0 chroma subsampling, in video and on some TV inputs) |
| `carino-test-06-color` | the classic 24-patch colour chart (published sRGB approximations), primaries and secondaries at 255/191/128/64, gamma squares | from a few steps back, the square that disappears into its stripes gives your display's gamma (sRGB: 188; 2.2: 186) |
| `carino-test-07-motion` | fences, blinds, checkers, rings, text, hatching, noise, the mark, bricks, a star | a texture made to fail motion estimation; it is the source of the interpolation video below |
| `carino-test-08-uniformity-*` | full black, white, 50/20/10 % grey, red, green, blue (no logo, no frame) | dead or stuck pixels, backlight bleed, uniformity, banding |

Every card except the uniformity fields has an overscan frame: its outermost
pixel is white, with ticks every 1 % of the side (longer at 5 % and 10 %). If a
TV or projector shows the frame cut off, the ticks say by how much.

## Ways to use them

**Desktop wallpaper.** Pick your screen's size from `out/testcards/<W>x<H>/`.
They carry the Carino header, and a test is always one glance away.

**Monitor and TV setup.** Calibration and ramps for brightness, contrast and
sharpness; colour for gamma and saturation; uniformity for panels.

**Radiology displays and DICOM viewers.** `out/testcards/dicom/` holds the cards
as DICOM Secondary Capture: radiology QC and sharpness as 12-bit MONOCHROME2
(window 2048/4096), calibration, ramps, chroma and colour as 8-bit RGB. They
come at 1024×1024, 1536×2048 (3 MP portrait) and 2048×2560 (5 MP). The same files
are in `dicom-rle/` compressed with RLE Lossless, to test a viewer's or PACS's
decoder and transcoder: the pixels are identical. Open the radiology card
at 1:1 (one image pixel per screen pixel). These are visual checks in the manner of
TG18, not a substitute for the AAPM patterns and a photometer for acceptance
testing.

**Transcoding.** `make_testvideos.sh transcode` encodes each card with every
encoder your ffmpeg has (H.264, HEVC, AV1, VP9), decodes it and scores it
against the PNG (PSNR, SSIM). The decoded frames are saved next to the videos for
a look by eye. The chroma, ramps and near-black patches show what scores
miss: colour bleed, banding and crushed blacks.

**Frame interpolation.** `make_testvideos.sh interpolate` makes a 60 fps pan
over the motion card (the ground truth), keeps every other frame (30 fps), and
interpolates it back with ffmpeg's `minterpolate` as a baseline. Run your own
interpolator (RIFE, SVP, a TV's motion smoothing captured) on
`input-30fps.mkv` and score it: `make_testvideos.sh compare yours.mkv truth-60fps.mkv`.

**Scaling.** `make_testvideos.sh scale` resizes the sharpness card with each
ffmpeg scaler (nearest, bilinear, bicubic, lanczos, spline), down 3× and up
2×. Aliasing shows in the zone plate, blur in the multiburst.

## Making them

```bash
make_testcards.py                  # every card at every size -> out/testcards/<W>x<H>/
make_testcards.py --size 2560x1440 # one size
make_testcards.py --dicom          # the DICOM versions
make_testvideos.sh all             # the videos -> out/testcards/video/ (not committed)
```

The fonts must be installed as `.ttf` (Pango does not read `.woff2`): see the
container command at the top of `make_meet.py`, and add `python3-pydicom` for
`--dicom`.
