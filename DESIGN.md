# Carino design

The rules behind the Carino look, for people and agents building a Carino site or app.
The values live in code, and when this file and the code disagree, the code wins:

| What | Source of truth |
|---|---|
| Tokens, base, every production component | [`carino-ui.css`](carino-ui.css) |
| Behaviour for the drawer, `#module` router, Export menu, modals | [`carino-ui.js`](carino-ui.js) |
| Colourful and Pink Moe themes and the theme switch | [`carino-theme.css`](carino-theme.css), [`carino-theme.js`](carino-theme.js) |
| Section animations | [`carino-anim.css`](carino-anim.css) |
| The C and every product mark | [`marks/`](marks/README.md) |
| Page types, with live examples of every component | [branding.carino.systems](https://branding.carino.systems/) (`index.html`) |
| Use of the name and marks | [`TRADEMARK.md`](TRADEMARK.md) |

When the style changes, edit `carino-ui.css` first, then update the reference page and this file.

## Principles

- **Gold on black, one accent.** Sharp Gold (`--accent`, `#eab308`) is the only accent colour, used for
  interaction, focus, the active state and the brand. Green, red and blue appear only to show status.
  A theme changes which colour the accent is (blue in Colourful, rose in Pink Moe), never how many there are.
- **A single page with a declared type.** Every site is a single page of one of eight types (below), and the
  type decides which blocks the page has.
- **Tokens, never raw values.** Colours, font sizes, fonts, radius and the navbar height come from tokens.
  A site may add new tokens (`--kind-*`, `--cat-*`) but never redefines one that `carino-ui.css` declares.
- **Local and self-contained.** Fonts, scripts and stylesheets are local copies, with no CDN and no
  dependency on another site. Pages run in the browser.
- **Every engine.** Chromium, Firefox and Safari are equal targets (README, "Cross-browser conventions").

## Adopting it

Link `carino-ui.css` **before** the site's own stylesheet, then delete the site's local `:root` and
look-alike classes in the same change. `Carino-Systems/propagate.sh` copies the canonical files into every
site byte for byte. Fix the canonical copy here, never a site's copy.

```html
<link rel="stylesheet" href="carino-ui.css">
<link rel="stylesheet" href="site.css">
<link rel="stylesheet" href="carino-theme.css">   <!-- optional: Colourful and Pink Moe -->
<script src="carino-navbar.js" data-app="Name" defer></script>
```

## Colour

Gold & Black is the default theme. The tokens it declares:

| Token | Value | Use |
|---|---|---|
| `--bg` | `#050505` | page |
| `--bg-card` | `#0b0b0b` | cards, panels, rails, modals |
| `--bg-elev` | `#0d0d0d` | wells: inputs, code, dropzones |
| `--border` | `#262626` | hairlines |
| `--accent` / `--border-hv` | `#eab308` | the accent; border on hover and focus |
| `--accent-faint` / `-glow` / `-dim` | gold at 5% / 15% / 30% | hover fills / glows / quiet gold borders |
| `--text` / `--text-sec` / `--text-muted` | `#ffffff` / `#a3a3a3` / `#8a8a8a` | primary / secondary / labels |
| `--ok` / `--warn` / `--err` / `--info` | `#22c55e` / `#eab308` / `#ef4444` / `#38bdf8` | status only |
| `--gold-text` | gradient `#fef08a → #eab308 → #b45309` | the wordmark |
| `--stage-grad` | gold radial over a dark linear | hero backgrounds |

- Text on a filled gold surface is `#050505`. A filled gold control's hover state is `#fbbf24`.
- In data, gains are `--ok` and losses are `--err`. Gold stays the interactive colour, not a data series.
- A landing or short hero's second headline line is solid gold, never a gradient. Colourful replaces it with
  the theme's colour sweep; a page never sets one itself.
- **Colourful** (`<html data-carino-theme="color">`) is a light theme with a blue accent (`#0b57d0`) and a dark
  variant that follows `prefers-color-scheme`. It remaps the same tokens and adds `--ct-*` tokens of its own.
  Without the attribute the page is Gold & Black, so a page with no JS still looks right.
  Full spec: `SoftwareCatalog/docs/THEMES.md`.
- **Pink Moe** (`<html data-carino-theme="moe">`) is a soft light theme: a blush page under white cards, plum
  ink and one deep rose accent, with a plum-black dark variant that follows `prefers-color-scheme` the same
  way (`<html data-theme="light">` opts out). It remaps the same tokens, keeps its own values in `--moe-*`
  and points every `--ct-*` name at them, so a rule written for Colourful's tokens serves both themes.
- The marks' ring is gold in Gold & Black and Colourful; it is rose `#d6457f` in Pink Moe marks
  (`<stem>-moe.svg`), which are shown only by the theme switch and moe artwork.

Pink Moe's tokens, light / dark:

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg` | `#fdf6f8` | `#1a1217` | page |
| `--bg-card` | `#ffffff` | `#231920` | cards, panels, rails, modals |
| `--bg-elev` | `#f8eaef` | `#2d2029` | wells |
| `--border` | `#f0d5de` | `#54404b` | hairlines for cards and dividers, never a control's edge |
| `--moe-line-strong` | `#ad6f87` | `#96768a` | the edge of an input, select, textarea or off switch (3:1 or better) |
| `--accent` / `--border-hv` | `#b02a62` | `#f5a6c3` | the accent; border on hover and focus |
| `--text` / `--text-sec` / `--text-muted` | `#2b1d23` / `#584650` / `#735a66` | `#f9eef2` / `#d0bcc5` / `#b09aa4` | primary / secondary / labels |
| `--ok` / `--warn` / `--err` / `--info` | `#186a2c` / `#945e00` / `#962706` / `#1c5c9e` | `#7fd4a0` / `#f5cf6a` / `#ff8563` / `#93c0f7` | status only |
| `--moe-on-accent` | `#ffffff` | `#43102a` | text on a filled accent |
| `--moe-accent-strong` | `#8c1d4b` | `#f9c2d6` | a filled accent under the pointer |
| `--moe-tonal` / `--moe-on-tonal` | `#fbdbe6` / `#5c0f31` | `#4f1f37` / `#ffd9e6` | the active item's fill and the text on it |
| `--gold-text` | rose sweep `#b83f72 → #b02a62 → #8c1d4b` | `#fbd3e1 → #f5a6c3 → #e07fa6` | the wordmark |
| `--moe-ring` | `#d6457f` | `#d6457f` | the moe marks' ring |
| `--moe-gold` | `#eab308` | `#eab308` | the sparkle, decoration only |

- Every text pair is WCAG AA or better in both variants; the lowest is `--warn` on a well, 4.66:1
  (`tests/moe.test.mjs` computes them from `carino-theme.css`).
- Text on `--moe-tonal` is always `--moe-on-tonal`: never the accent, a status colour or, on light,
  `--text-muted`.
- Status always carries its glyph (check, !, x, i) or a word; no ornament replaces it and `err` is never a
  bare coloured dot: the freshness stamp (`.fresh`) shows `!` when stale and `×` on an error, and keeps its
  dot only when fresh or paused. The strawberry category colour (`--moe-red`) is never used for status.
- Selected text takes the tonal pair.
- Gold stays as a jewel: the four-point sparkle is always `#eab308`, never text and never on a control.
- **Ornaments** (Pink Moe only): heart, sparkle, notched petal and blossom, a polka-dot ground and the
  dotted "petal rule" (`2px dotted var(--moe-petal)`). All are decorative and hidden from assistive
  technology. At most three in a viewport (the polka ground and the petal rule do not count), never behind
  body text, never inside a control, and corner ornaments are hidden at 640px and below. The polka ground
  goes only on surfaces that hold art, not prose. The theme draws none on a site's landing or short hero;
  only the reference page's hero carries them.
- **The switch.** `carino-theme.js` puts one mark-button left of the navbar's "Carino". With two themes it is a
  `role="switch"`. A site offers Pink Moe by adding `data-mark-moe="<its moe mark>"` to the script tag (and
  `'moe'` to its head snippet): the button then cycles Gold & Black, Colourful, Pink Moe and is named
  "Theme: X. Switch to Y". Three is the most a cycle carries; a fourth theme turns it into a radiogroup
  menu. Without `data-mark-moe` a stored `moe` is ignored and the site stays as it was.
- **`theme-color`** follows the theme's page colour, the same in the head snippet and in `carino-theme.js`:
  `#050505` for Gold & Black, `#eef3fc` / `#0e1420` for Colourful, `#fdf6f8` / `#1a1217` for Pink Moe.
- The favicon, app icon, `logo.svg`, the default share card and `404.html` stay gold in every theme: they
  are cached or scriptless and cannot know the theme. `og/branding-moe.svg` is a Pink Moe share card kept
  as an alternate that no page links.

## Type

| Role | Font | Treatment |
|---|---|---|
| Display: headings, wordmark, panel titles | Red Hat Display (`--display`) | 900, uppercase |
| Body | IBM Plex Sans (`--sans`) | 15px base, line height 1.6 |
| UI: buttons, tabs, labels, data, code | IBM Plex Mono (`--mono`) | labels uppercase and letter-spaced |

The fonts are self-hosted in `fonts/` under the SIL OFL. Text sizes come from the thirteen steps of the scale and
nothing in between:

`--fs-micro` 9.6 · `--fs-label` 10.4 · `--fs-btn` 11.2 · `--fs-sm` 12.8 · `--fs-mono` 13.6 · `--fs-sec` 14.4 ·
`--fs-body` 16 · `--fs-lg` 16.8 · `--fs-h3` 19.2 · `--fs-h2` 24 · `--fs-h1` 30.4 · `--fs-display` 38.4 ·
`--fs-hero` fluid 41.6–73.6 (px at a 16px root)

- The inherited base is 15px (`body`), the one size that is not a step. Any text a component sizes itself takes
  a `--fs-*` token.
- `--fs-micro` is the legibility floor: no UI text goes below it. Decorative glyphs (watermark numerals, emoji,
  SVG canvas labels) may use any size.
- Every figure uses `.num` (tabular numerals).

## Shape, space and layout

- **Radius:** `--radius` 10px for general use. By component: 6px for buttons and inputs, 4px for toggles,
  chips and badges, 8px for alerts and dropdowns, 12px for cards, 14px for modals, 999px for pills, switches and
  thin bars, 50% for circles. Nothing in between (`tests/design.test.mjs` checks `carino-ui.css`).
  Pink Moe sets `--radius` to 12px and makes buttons and chips pills (999px); every other component keeps
  its radius.
- **Borders:** a 1px `--border` hairline that turns gold on hover or focus.
- **Focus:** one ring for every control, 2px of `--accent` set 2px off it (`:focus-visible`). An input shows its
  gold border and a 3px `--accent-glow` ring instead, and a slice draws its ring inside itself. A component
  never removes the ring without drawing its own. In Pink Moe a field takes the ring as well, because its
  resting edge is already a mid rose; a switch draws the ring on its track, a store category tile draws it
  in the accent (its fill is a pastel), the theme switch draws it inside the button and the navbar's product
  name is underlined.
- **Native controls** (checkboxes, radios, ranges) take the accent through `accent-color` on `:root`.
- **Elevation:** dark surfaces get deeper black shadows, and interactive gold gets `--accent-glow`. A card lifts
  4px on hover. An entry card (Reference) never lifts. In Pink Moe elevation replaces glow: cards rest on
  the hairline with a soft plum shadow, and a filled button rests on a 2px edge that it presses into.
- **Navbar:** `--nav-h` 60px. It stays on screen, so sticky elements sit at `top: var(--nav-h)`. The navbar comes
  from `carino-navbar.js` (no page builds its own) and has two links: the gold wordmark goes to the hub, the app
  chip goes to `./`. A page's controls move into it through `[data-carino-actions]` and use `.cs-btn` (32px).
- **Breakpoints, only two:** at **900px** and below, a workspace rail becomes a drawer; at **640px** and below is
  the phone layout. Media queries can't read tokens, so these numbers are the rule.
- **Gutter:** 16px on a phone.
- **Touch targets** on a phone (640px and below) are at least 44px tall. Buttons, tabs and fields grow to it;
  small chips, switches and icon buttons keep their size and get the rest as an invisible area around them.
- **No footer.** A page ends where its content ends. Footer content goes in `[data-carino-about]`, which the
  navbar moves into its About & legal panel.

## Components

All of them are in `carino-ui.css` and shown with markup on the reference page: buttons and toggles, tabs, form
controls and switches, alerts, chips, pills and status dots, cards and panels, the diagnostics dropdown, data
tables, code and command blocks, the spinner, progress bar and EKG, toasts, the navbar action portal and Export menu,
dropzone, modal, report preview, key caps, the data viz set (stat tile, delta, sparkline, range bar, rule row,
freshness), currency cards, the landing hero, short hero, workspace shell, slice menu, filter chips,
entry card and source line, lab and step player, and the play stage.

Rules that keep them consistent:

- **One primary per view.** `.btn-primary`, or `.cs-btn.primary` in the navbar, marks the main action. Every
  other button is outlined or ghost.
- **Status uses its own colour, never only gold:** `.alert`, `.toast` and `.pill` each take `ok`, `warn`, `err`
  and `info`. Live data never fails silently: `.live-chip` has one look per freshness state (`live`, `delayed`,
  `stale`, `paused`, `err`, `sample`).
- **Reports** open in the report preview (`.rpv`) before anything is saved or printed, and offer PDF or HTML.
- **Modals** sit above the navbar. The report preview sits below it.
- **The `hidden` attribute always wins** over a component's `display`.

## Page types

The type fixes the blocks a page **must** have (in order), **may** add and **never** has. A site declares it in
`Carino-Systems/baseline/sites.json` as `"type"` (plus an optional `"also"`). A new type is added here first.
Section 35 of the reference page (`#pagetypes`) is the full definition.

| Type | What it is | Must have |
|---|---|---|
| `hub` | the fleet's front door; exactly one | hero, spotlight, plate wall, safety cards |
| `tool` | input in, result out | workspace, short hero as the empty state |
| `suite` | several tools under one name | short hero, slice menu, modules in the Tool layout |
| `live` | outside data that keeps changing | source badge and Updated in the navbar, refresh controls, dashboard |
| `reference` | curated facts, one JSON per entry | hero with reviewed date, filter chips, entry cards, source and checked date |
| `learn` | teaches by doing | hero with progress, module grid, lab first, stages with done ticks |
| `play` | games and ambient pieces | stage, optional dock, help and pause in a modal |
| `product` | software you install; the page explains it, doesn't run it | hero, systems/version/licence, copyable install commands, dialogs |

A few of the "never" rules: a search box is never a page's first control, a module always has a `#hash` link,
old data is never shown as current, nothing is sent to a server without saying so, and every install step can
be copied. Standalone products (`"standalone": true`) follow the Product layout but keep their own icon and skip
the Carino navbar.

## Motion

- Transitions are short (0.15–0.25s) and only signal state changes.
- Section animations (`carino-anim.css`) are ambient. They're gold strokes on black, one per category, looping
  seamlessly over 1.5–4s, and animate only `stroke-dashoffset`, `transform` and `opacity`. Colourful and
  Pink Moe recolour the strokes in `carino-theme.css` (one category colour each) and change nothing else;
  `carino-anim.css` is the same file in every theme.
- Pink Moe's ornaments are still. The one exception is the reference hero's largest sparkle, which twinkles
  (opacity and scale) and rests under reduced motion.
- Everything honours `prefers-reduced-motion`. Animations stop and hold a legible still frame instead of
  disappearing. On play pages, sound starts muted and any motion over 5s has a pause.

## Marks and name

- The hub's **gold C** has an empty bowl. Each product's mark puts one pictogram of its job in the bowl. Use
  the **mark** (`<stem>.svg`) for a dock, hero or share card, and the **glyph** (`<stem>-glyph.svg`,
  `currentColor`) at text size and under about 32px. `marks/marks.py` draws all of them, so don't hand-edit them.
- The **colour mark** (`<stem>-color.svg`) keeps the gold ring and paints the pictogram in four colours;
  Colourful shows it. The **Pink Moe mark** (`<stem>-moe.svg`, the hub's included) has the same ring in rose
  `#d6457f` (gold is 1.80:1 on the moe page, rose 3.93:1), a pictogram in wisteria, sky, leaf and peach, and one
  gold sparkle in the top-right corner. It is shown only by the theme switch and moe artwork, is never a
  favicon, and has no `.webp` or glyph of its own: the glyph is `currentColor` and already follows the theme.
- The reference page's fleet grids show the gold and colour marks as files, on the theme's well. On a light
  theme the gold ring is faint there (1.64:1 on Pink Moe's well); it is not meant to be read at that
  contrast, which is why Pink Moe has marks of its own.
- Pictograms are drawn from primitives (never copied from an icon set), use as few parts as possible, and
  include at least one solid shape so they survive at 16px.
- Products are named **"Carino <Name>"**. The name and marks are trademarks: a fork drops them but keeps the
  copyright notices ([`TRADEMARK.md`](TRADEMARK.md)).

## Print

`documents/` holds the letter-size letterhead and document template in four themes (`negro`, `blanco`, `azul`,
`rosa`, set by `data-theme`: `black`, `white`, `blue`, `pink`). This `data-theme` is the documents' own and
has nothing to do with a web page's `<html data-theme="light">`. `rosa` is Pink Moe on paper: a rose C,
heart bullets, dotted signature lines and a gold sparkle pair on the first page. It prints a full-page tint,
so `blanco` stays the ink-saving choice. To make a PDF, print from a Chromium browser with no margins and
background graphics on.
