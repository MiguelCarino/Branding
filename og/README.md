# Share cards (og.jpg)

The 1200×630 share preview a site links as `og:image`. Each `<site>.svg` here is the
source of that site's `og.jpg`; draw a new one by copying an existing card.

| source | renders to |
|---|---|
| `images.svg` | `Custom-Images/docs/og.jpg` |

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
