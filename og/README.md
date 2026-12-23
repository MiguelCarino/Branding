# Share cards (og.jpg)

The 1200×630 share preview a site links as `og:image`. Each `<site>.svg` here is the
source of that site's `og.jpg`; draw a new one by copying an existing card.

| source | renders to |
|---|---|
| `images.svg` | `Custom-Images/docs/og.jpg` |
| `branding-moe.svg` | `og-moe.jpg` at the root of this repo: the Pink Moe alternate, linked by nothing |

Layout, as on the older hand-made cards: the site's mark from `marks/<stem>.svg`
(pasted in, centred), the product name in gold, a one- or two-line headline in white,
the domain in mono, and the gold bar along the bottom.

The text names its fonts by family (Red Hat Display, IBM Plex Mono), so render
with both installed. On Fedora:

```bash
sudo dnf install librsvg2-tools ImageMagick redhat-display-fonts ibm-plex-mono-fonts
```

```bash
rsvg-convert -w 1200 -h 630 og/images.svg -o /tmp/og.png && magick /tmp/og.png -strip -quality 90 ../Custom-Images/docs/og.jpg
```

When a site's mark changes, paste the new mark into its card and render again.

## The Pink Moe card

`branding-moe.svg` is a static alternate, linked by nothing by default. A page has one
`og:image`, it is fetched and cached by the networks, and it cannot follow a visitor's
theme; the same is true of the favicon and of `404.html`, which all stay gold. The gold
`/og.jpg` stays every page's `og:image`.

It is built like `images.svg`, with the wording of Branding's own `/og.jpg` (which has
no source here): the pale ground `#fdf1f5`, the mark from `marks/branding-moe.svg`
(rose ring, gold sparkle), the product name in `#a3245a`, the headline in `#2b1d23`,
the domain in `#735a66`, a rose bar, and three ornaments: two gold sparkles and one
faint blossom. All colours are literal hex and there are no filters.

`og-moe.jpg` is built on a Forgejo runner, with the same tools and fonts as above:

```bash
rsvg-convert -w 1200 -h 630 og/branding-moe.svg -o /tmp/og-moe.png && magick /tmp/og-moe.png -strip -quality 90 og-moe.jpg
```

To look at it on a computer without them, put the SVG inline in a throwaway HTML page
whose `@font-face` rules point at `fonts/*.woff2`, take a 1200×630 screenshot with
headless Chromium and convert it with Pillow. That is a proof, not the file to commit.
When `marks/branding-moe.svg` changes, paste the new mark in and render again.
