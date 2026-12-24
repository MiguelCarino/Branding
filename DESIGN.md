# Carino design

The rules behind the Carino look, for people and agents building a Carino site or app.
The values live in code, and when this file and the code disagree, the code wins:

| What | Source of truth |
|---|---|
| Tokens, base, every production component | [`carino-ui.css`](carino-ui.css) |
| Behaviour for the drawer, `#module` router, Export menu, modals | [`carino-ui.js`](carino-ui.js) |
| Colourful theme and the theme switch | [`carino-theme.css`](carino-theme.css), [`carino-theme.js`](carino-theme.js) |
| Section animations | [`carino-anim.css`](carino-anim.css) |
| The gold C and every product mark | [`marks/`](marks/README.md) |
| Page types, with live examples of every component | [branding.carino.systems](https://branding.carino.systems/) (`index.html`) |
| Use of the name and marks | [`TRADEMARK.md`](TRADEMARK.md) |

When the style changes, edit `carino-ui.css` first, then update the reference page and this file.

## Principles

- **Gold on black, one accent.** Sharp Gold (`--accent`, `#eab308`) is the only accent colour, used for
  interaction, focus, the active state and the brand. Green, red and blue appear only to show status.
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
<link rel="stylesheet" href="carino-theme.css">   <!-- optional: the Colourful theme -->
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
| `--ok` / `--warn` / `--err` / `--info` | `#6cf489` / `#eab308` / `#ef4444` / `#1399cd` | status only |
| `--gold-text` | gradient `#fef08a → #eab308 → #b45309` | the wordmark |
| `--stage-grad` | gold radial over a dark linear | hero backgrounds |

- Text on a filled gold surface is `#050505`. A filled gold control's hover state is `#fbbf24`.
- In data, gains are `--ok` and losses are `--err`. Gold stays the interactive colour, not a data series.
- A landing or short hero's second headline line is solid gold, never a gradient. Colourful replaces it with
  the theme's colour sweep; a page never sets one itself.
- **Colourful** (`<html data-carino-theme="color">`) is a light theme with a blue accent (`#0b57d0`) and a dark
  variant that follows `prefers-color-scheme`. It remaps the same tokens and adds `--ct-*` tokens of its own.
  Without the attribute the page is Gold & Black, so a page with no JS still looks right. The marks' gold ring
  stays gold in both themes. Full spec: `SoftwareCatalog/docs/THEMES.md`.

### Status colours and colour-blind readers

The four status colours differ in lightness as well as hue, so they stay apart for people who cannot tell
red from green or blue from yellow. `--warn` in Gold & Black is the gold accent itself, on purpose.

| Theme | `--ok` | `--warn` | `--err` | `--info` |
|---|---|---|---|---|
| Gold & Black | `#6cf489` | `#eab308` | `#ef4444` | `#1399cd` |
| Colourful, light | `#176d54` | `#9d4206` | `#7f0a20` | `#0f2385` |
| Colourful, dark | `#23ffbd` | `#ffd450` | `#fe7d61` | `#69a0fc` |

The bar every theme meets, and `tests/design.test.mjs` checks from the tokens:

- **Apart.** Every pair among the four is at least 25 ΔE apart in normal vision and with protanopia,
  deuteranopia and tritanopia. The accent is at least 20 ΔE from `--ok`, `--err` and `--info` in all four.
  Colourful light is the one exception, for tritanopia only: 18 ΔE between pairs and 6 ΔE from the accent
  (see "Colourful light and tritanopia" below).
- **Readable.** Each status colour is 4.5:1 or better as text on the page, a card and a well, plain and on
  its own 10% tint (a pill, a delta, an alert, a toast).
- **Still a colour.** Each status colour keeps a chroma of 25 or more and stays 25 ΔE or more from `--text`,
  and `--ok` never goes under a lightness (L*) of 20, so none of them passes for plain text.
- **How it is measured.** Each colour is turned into what a dichromat sees with the Viénot, Brettel and Mollon
  (1999) matrices, applied in linear RGB; the distance is CIE76 ΔE in Lab. The test holds the same matrices.

The closest pair in each view (ΔE):

| Theme | Normal | Protan | Deutan | Tritan | Accent, closest |
|---|---|---|---|---|---|
| Gold & Black | 71.9 warn/err | 31.5 ok/warn | 27.2 ok/err | 27.0 ok/info | the accent is `--warn` |
| Colourful, light | 32.0 warn/err | 25.2 ok/err | 25.3 warn/err | 18.1 warn/err | 22.8 from info, tritan; 6.3 from ok, tritan |
| Colourful, dark | 57.7 warn/err | 34.4 ok/err | 31.6 warn/err | 25.5 ok/info | 20.5 from info, tritan |

- Colourful's margins are under half a ΔE: change one status colour there and re-measure all of them.
- **Alert and toast text is the status colour itself, in both themes** (`var(--ok)` … in `carino-ui.css`,
  `--ct-*-fg`, which is the same token, in Colourful), so alerts stay as far apart as the tokens. Fills and
  borders are `color-mix()` on the token. Bold text inside an alert keeps the alert's colour.
- Lowest text contrast: `--err` at 5.2:1 on a well in Gold & Black (4.8:1 on its own tint); `--ok` at 5.2:1
  on a well in Colourful light (4.5:1 on its own tint) and `--info` at 5.4:1 in dark (4.5:1 on its own tint).
- **Red is the weak one for protanopia.** Without red cones `--err` in Gold & Black drops to about 3.6:1 on a
  card, and in Colourful light it sits 10 ΔE from `--text`. This is outside the bar above, and it is why
  an error always carries its cross or `✖` and its words.

#### Colourful light and tritanopia

On a light ground a status colour has to be dark to read at 4.5:1, so the four and the blue accent share a
narrow band of lightness. Under tritanopia green, blue and the accent all turn the same teal and can only
differ in lightness. A set that keeps 25 ΔE there exists (`#003d14`, `#895300`, `#af255e`, `#7549a9`), but
its green reads as black and its info is a violet. The owner chose colours that read as green, amber, red
and blue instead:

- In normal vision, protanopia and deuteranopia the full bar holds (closest pair 25.2 ΔE).
- Under tritanopia the closest pairs are `--warn`/`--err` at 18.1 ΔE and `--ok`/`--info` at 18.4 ΔE, and
  `--ok` is 6.3 ΔE from the accent. Tritanopia is far rarer than the red-green deficiencies, and there the
  shape carries the state: a pill and a status dot draw theirs, an alert has its glyph or `.shape`.
- The test holds these lower floors for this theme and this view only. Colourful dark has the room and
  meets the full bar.

- Colourful's eight category colours (`.ct-cat-*`) do not meet this bar and are not status. A category colour
  always comes with its name or icon, and never serves as a chart key or a legend swatch on its own.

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
- **Borders:** a 1px `--border` hairline that turns gold on hover or focus.
- **Focus:** one ring for every control, 2px of `--accent` set 2px off it (`:focus-visible`). An input shows its
  gold border and a 3px `--accent-glow` ring instead, a slice draws its ring inside itself, a toggle draws it on
  its track, and the theme switch draws it just inside its own edge. A component
  never removes the ring without drawing its own.
- **Native controls** (checkboxes, radios, ranges) take the accent through `accent-color` on `:root`.
- **Elevation:** dark surfaces get deeper black shadows, and interactive gold gets `--accent-glow`. A card lifts
  4px on hover. An entry card (Reference) never lifts.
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
- **Status never rests on colour alone.** An alert or toast starts with its glyph (`✔` ok, `⚠` warn, `✖` err,
  `ℹ` info) or takes `.shape` (below); the CSS does not enforce this, so a page that writes an alert with
  neither leaves it to colour. A pill and a live chip say the state in words, and a delta, a `.mv-pct` and
  a `.news-tone` carry an arrow or a sign (`▲`, `▼`, `+`, `−`, `—`). Someone who cannot tell the green from
  the red still reads the state.
- **Status has a shape.** `carino-ui.css` draws one before the label, in the status colour, with no font and
  no image: a disc for ok, a triangle for warn, a cross for err, a ring for info.
  - **Pills:** `.pill.ok`, `.warn`, `.err` and `.info` get the shape by themselves, and never wrap, so the
    shape stays with its label. To opt out, add `.plain` (`class="pill ok plain"`). A pill whose first child
    is its own mark (`svg`, `img`, `.ico`, `.dot`, `.sdot` or anything `aria-hidden="true"`) gets none; one
    that starts with a typed glyph needs `.plain`, or it shows two marks. An empty pill gets none, so it is
    not a status.
  - **Alerts and toasts:** opt in with `.shape` (`class="alert ok shape"`) and leave the typed glyph out.
    It is opt-in because the fleet's alerts already start with a glyph.
  - **Dots:** `.dot` alone stays the gold dot. `.dot.ok`, `.warn`, `.err` and `.info` are the status dots,
    with no glow. A dot with no words beside it takes a status class and an `aria-label` or `title`.
    `.dot.live` has a ring around the disc as well as its pulse, and the pulse stops under
    `prefers-reduced-motion`; an idle `.dot` is the bare disc.
  - The warn triangle is 1px wider than the other shapes of its component, so it weighs the same.
  - **Freshness:** `.fresh` is a disc, `.fresh.stale` a triangle, `.fresh.err` a cross, `.fresh.paused` a
    grey ring.
  - **Sparklines:** `.spark.up` ends in a triangle pointing up, `.spark.down` in one pointing down,
    `.spark.flat` in a disc. The line is never filled; the tinted area is `.spark-area`. A sparkline drawn
    with `preserveAspectRatio="none"` stretches its end mark with it, so the mark is true to shape only at
    the viewBox's own proportions: a sparkline never stands without a `.delta` or a value beside it, and
    that is what states the direction.
  - In forced colours the shapes take the system's text colour.
- **Where a shape does not fit, words do.**
  - A `.news-item.pos` or `.neg` carries its signed `.news-tone`.
  - A `.dropzone.success` names the file that landed, starting with `✔`.
  - A `.copy-btn.done` changes its label to "Copied".
  - A `.cs-menu-item.danger` sits last, after a `.cs-menu-div`, and names the act.
  - A table row's state is a pill in a cell, never a row tint alone.
  - An invalid field gets a message under it that starts with `✖`, plus `aria-invalid`, never a red border
    alone.
- **Charts.** Two series differ by line style as well as colour (the second is dashed), and each line is
  labelled at its end or in a legend that repeats its style. Gain and loss colouring also carries a sign on
  the axis or in the tooltip.
- **System settings are honoured.** With *more contrast* (`prefers-contrast: more`) `--border` reaches 3:1 or
  better and `--text-sec` and `--text-muted` get louder, in Gold & Black and in Colourful. In *forced colours*
  (Windows high contrast) a state shown only by a fill, such as a primary button, an active toggle, a checked
  switch or a progress bar, takes the system's `Highlight`, and gradient text becomes plain text. Motion
  already stops under `prefers-reduced-motion`.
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
  seamlessly over 1.5–4s, and animate only `stroke-dashoffset`, `transform` and `opacity`.
- Everything honours `prefers-reduced-motion`. Animations stop and hold a legible still frame instead of
  disappearing. On play pages, sound starts muted and any motion over 5s has a pause.

## Marks and name

- The hub's **gold C** has an empty bowl. Each product's mark puts one pictogram of its job in the bowl. Use
  the **mark** (`<stem>.svg`) for a dock, hero or share card, and the **glyph** (`<stem>-glyph.svg`,
  `currentColor`) at text size and under about 32px. `marks/marks.py` draws all of them, so don't hand-edit them.
- Pictograms are drawn from primitives (never copied from an icon set), use as few parts as possible, and
  include at least one solid shape so they survive at 16px.
- Products are named **"Carino <Name>"**. The name and marks are trademarks: a fork drops them but keeps the
  copyright notices ([`TRADEMARK.md`](TRADEMARK.md)).

## Print

`documents/` holds the letter-size letterhead and document template in three themes (`negro`, `blanco`, `azul`,
set by `data-theme`). To make a PDF, print from a Chromium browser with no margins and background graphics on.
