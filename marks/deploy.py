"""Put each mark where its site actually looks for one.

Targets come from the icon survey, not from a guess: every path below is
either referenced by a <link rel=icon>/og:image, or is an existing logo file
that would otherwise be left showing the old mark.
"""
import os, shutil, sys

SRC = os.path.expanduser("~/Github/Branding/marks")
GH  = os.path.expanduser("~/Github")

# stem -> (svg destinations, raster destinations)
T = {
 "aldis":    (["Aldis-Lamp/logo.svg"], ["Aldis-Lamp/logo.webp"]),
 "asobi":    (["Asobi/logo.svg"], ["Asobi/logo.webp"]),
 "branding": (["Branding/logo.svg"], ["Branding/logo.webp"]),
 "carino":   (["Carino-Systems/logo.svg"], ["Carino-Systems/logo.webp"]),
 "compass":  (["Compass/logo.svg"], ["Compass/logo.webp"]),
 "currency": (["Currency/logo.svg"], ["Currency/logo.webp"]),
 "cve":      (["CVE/logo.svg"], ["CVE/logo.webp"]),
 "cybercity":(["CyberCity/logo.svg"], ["CyberCity/logo.webp"]),
 # dcm: site root, plus the desktop app's asset
 "dcm":      (["DICOM-editor/logo.svg", "DICOM-editor/desktop/assets/logo.svg",
               "Carino-DICOM/pacs/web/editor/logo.svg"],
              ["DICOM-editor/logo.webp", "Carino-DICOM/pacs/web/editor/logo.webp"]),
 "desk":     (["Desk/logo.svg"], ["Desk/logo.webp"]),
 # dicom: the public site is docs/, the PACS server ships its own web UI, and
 # docs/favicon.webp + pacs/web/{logo,favicon}.webp are all one file today.
 "dicom":    (["Carino-DICOM/docs/logo.svg", "Carino-DICOM/desktop/assets/logo.svg",
               "Carino-DICOM/pacs/web/logo.svg"],
              ["Carino-DICOM/docs/favicon.webp", "Carino-DICOM/docs/logo.webp",
               "Carino-DICOM/pacs/web/logo.webp", "Carino-DICOM/pacs/web/favicon.webp"]),
 "distro":   (["findmeadistro/logo.svg"], ["findmeadistro/logo.webp"]),
 "donate":   (["Donate/logo.svg"], ["Donate/logo.webp"]),
 "files":    (["Files/logo.svg"], ["Files/logo.webp"]),
 "fiscal":   (["Fiscal/logo.svg"], ["Fiscal/logo.webp"]),
 "font":     (["Fonts/logo.svg"], ["Fonts/logo.webp"]),
 "hardware": (["Hardware/logo.svg"], ["Hardware/logo.webp"]),
 "hash":     (["Hash/logo.svg"], ["Hash/logo.webp"]),
 "atrium":   (["Atrium/docs/logo.svg"], ["Atrium/docs/logo.webp"]),
 "awards":   (["Awards/static/logo.svg"], ["Awards/static/logo.webp"]),
 "images":   (["Custom-Images/docs/logo.svg"], ["Custom-Images/docs/logo.webp"]),
 "jellyfish":(["Jellyfish/logo.svg"], ["Jellyfish/logo.webp"]),
 "kanban":   (["Kanban/logo.svg"], ["Kanban/logo.webp"]),
 "law":      (["Law/logo.svg"], ["Law/logo.webp"]),
 "learn":    (["Learn/logo.svg"], ["Learn/logo.webp"]),
 "music":    (["MusicGrid/assets/images/logo.svg"], ["MusicGrid/assets/images/logo.webp"]),
 # clinic (Carino Clinic, once Musubi): the product page (site/, an svg favicon, no webp) and the app's own icon.svg, which is its favicon, its
 # PWA icon and the mark in its bar. The desktop shell's src-tauri/icons/*.png are rendered from it, not copied here.
 "clinic":   (["Clinic/site/logo.svg", "Clinic/icon.svg"], []),
 "netplan":  (["NetplanConfig/logo.svg"], ["NetplanConfig/logo.webp"]),
 "offline":  (["Offline/logo.svg"], ["Offline/logo.webp"]),
 "password": (["Password/logo.svg"], ["Password/logo.webp"]),
 "ping":     (["Ping/logo.svg"], ["Ping/logo.webp"]),
 "quote":    (["Quote/logo.svg"], ["Quote/logo.webp"]),
 "report":   (["Report/logo.svg"], ["Report/logo.webp"]),
 "retina":   (["Retina/logo.svg", "Retina/desktop/assets/logo.svg"], ["Retina/logo.webp"]),
 "setup":    (["SimpleSetup/logo.svg"], ["SimpleSetup/logo.webp"]),
 "software": (["SoftwareCatalog/assets/images/logo.svg"],
              ["SoftwareCatalog/assets/images/logo.webp"]),
 "stocks":   (["Stocks/logo.svg"], ["Stocks/logo.webp"]),
 "subs":     (["SyncSubsStudio/logo.svg"], ["SyncSubsStudio/logo.webp"]),
 "teleprompter": (["Teleprompter/logo.svg"], ["Teleprompter/logo.webp"]),
 "test":     (["Test/logo.svg"], ["Test/logo.webp"]),
 "time":     (["Time/logo.svg"], ["Time/logo.webp"]),
 "topo":     (["Topo/logo.svg"], ["Topo/logo.webp"]),
 "tv":       (["TV/logo.svg"], ["TV/logo.webp"]),
 "vitae":    (["Vitae/logo.svg"], ["Vitae/logo.webp"]),
}


# Vendored copies outside the sites themselves. The hub draws every tool's mark
# from its own assets/marks/ (the spotlight and the plate wall), and the
# profile site, MiguelCarino, shows a subset beside its project list. Both were
# byte copies of the files here, so they move with them.
HUB = "Carino-Systems/assets/marks"
PROFILE = "MiguelCarino/assets"
# The hub also takes each tool's glyph, for its directory rows, its colour
# mark, for the picks in the Colourful theme, and its Pink Moe mark.
GLYPHS = []
for stem, (svgs, _) in T.items():
    if os.path.exists(os.path.join(GH, HUB, f"{stem}.svg")):
        svgs.append(f"{HUB}/{stem}.svg")
        for kind in ("glyph", "color", "moe"):
            if os.path.exists(os.path.join(SRC, f"{stem}-{kind}.svg")):
                GLYPHS.append((f"{stem}-{kind}.svg", f"{HUB}/{stem}-{kind}.svg"))
    if os.path.exists(os.path.join(GH, PROFILE, f"{stem}.svg")):
        svgs.append(f"{PROFILE}/{stem}.svg")


# Glyphs a site keeps for itself (the hub's are found above).
GLYPHS.append(("clinic-glyph.svg", "Clinic/site/mark-glyph.svg"))


# PNG icons are re-rendered from the stem's svg at the file's own size rather
# than copied: there is no .png source here. Fiscal and Report ship a 180x180
# apple-touch-icon.png, which verify.py checks the same way.
PNG = {"fiscal": ["Fiscal/apple-touch-icon.png"], "report": ["Report/apple-touch-icon.png"]}

# The colour marks (<stem>-color.svg), only where a page has asked for one.
# Never a favicon: verify.py holds every favicon to the gold mark.
COLOR = {"software": ["SoftwareCatalog/assets/images/logo-color.svg"],
         "font": ["Fonts/logo-color.svg"],
         "currency": ["Currency/logo-color.svg"],
         "atrium": ["Atrium/docs/logo-color.svg"],
         "awards": ["Awards/static/logo-color.svg"],
         "images": ["Custom-Images/docs/logo-color.svg"],
         "offline": ["Offline/logo-color.svg"],
         "setup": ["SimpleSetup/logo-color.svg"],
         "aldis": ["Aldis-Lamp/logo-color.svg"],
         "asobi": ["Asobi/logo-color.svg"],
         "compass": ["Compass/logo-color.svg"],
         "cve": ["CVE/logo-color.svg"],
         "cybercity": ["CyberCity/logo-color.svg"],
         "dcm": ["DICOM-editor/logo-color.svg", "Carino-DICOM/pacs/web/editor/logo-color.svg"],
         "desk": ["Desk/logo-color.svg"],
         "dicom": ["Carino-DICOM/docs/logo-color.svg"],
         "distro": ["findmeadistro/logo-color.svg"],
         "donate": ["Donate/logo-color.svg"],
         "files": ["Files/logo-color.svg"],
         "fiscal": ["Fiscal/logo-color.svg"],
         "hardware": ["Hardware/logo-color.svg"],
         "hash": ["Hash/logo-color.svg"],
         "jellyfish": ["Jellyfish/logo-color.svg"],
         "kanban": ["Kanban/logo-color.svg"],
         "law": ["Law/logo-color.svg"],
         "learn": ["Learn/logo-color.svg"],
         "music": ["MusicGrid/assets/images/logo-color.svg"],
         "clinic": ["Clinic/site/logo-color.svg"],
         "netplan": ["NetplanConfig/logo-color.svg"],
         "password": ["Password/logo-color.svg"],
         "ping": ["Ping/logo-color.svg"],
         "quote": ["Quote/logo-color.svg"],
         "report": ["Report/logo-color.svg"],
         "retina": ["Retina/logo-color.svg"],
         "stocks": ["Stocks/logo-color.svg"],
         "subs": ["SyncSubsStudio/logo-color.svg"],
         "teleprompter": ["Teleprompter/logo-color.svg"],
         "test": ["Test/logo-color.svg"],
         "time": ["Time/logo-color.svg"],
         "topo": ["Topo/logo-color.svg"],
         "tv": ["TV/logo-color.svg"],
         "vitae": ["Vitae/logo-color.svg"]}

# The Pink Moe marks (<stem>-moe.svg) sit beside each colour mark as
# logo-moe.svg; a page shows one only once it offers the theme. Branding keeps
# one too. Never a favicon.
MOE = {stem: [p.replace("logo-color.svg", "logo-moe.svg") for p in paths] for stem, paths in COLOR.items()}
MOE["branding"] = ["Branding/logo-moe.svg"]


def main():
    import subprocess, struct
    made = new = 0
    for stem, dests in sorted(PNG.items()):
        for dst in dests:
            p = os.path.join(GH, dst)
            with open(p, "rb") as fh:
                w = struct.unpack(">I", fh.read(24)[16:20])[0]
            subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(w),
                            os.path.join(SRC, f"{stem}.svg"), "-o", p], check=True)
            made += 1
            print(f"    {dst} ({w}px)")
    for stem, (svgs, rasters) in sorted(T.items()):
        for dst, src in [(d, f"{stem}.svg") for d in svgs] + [(d, f"{stem}.webp") for d in rasters]:
            s, p = os.path.join(SRC, src), os.path.join(GH, dst)
            assert os.path.exists(s), s
            if not os.path.isdir(os.path.dirname(p)):
                print(f"  MISSING DIR for {dst}"); sys.exit(1)
            fresh = not os.path.exists(p)
            shutil.copyfile(s, p)
            made += 1; new += fresh
            print(f"  {'+' if fresh else ' '} {dst}")
    for stem, dests in sorted(COLOR.items()):
        GLYPHS.extend((f"{stem}-color.svg", d) for d in dests)
    for stem, dests in sorted(MOE.items()):
        GLYPHS.extend((f"{stem}-moe.svg", d) for d in dests)
    for src, dst in GLYPHS:
        p = os.path.join(GH, dst)
        fresh = not os.path.exists(p)
        shutil.copyfile(os.path.join(SRC, src), p)
        made += 1; new += fresh
    print(f"\n{made} files written ({new} new), {len(T)} sites")

main()
