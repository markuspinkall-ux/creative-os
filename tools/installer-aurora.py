#!/usr/bin/python3
"""Installer (Anaconda auf der ISO) im Aurora-Look: Bilder aus dem Aurora-Hintergrund und dem G-Logo.

  python3 tools/installer-aurora.py

Schreibt image/netinstall/installer/pixmaps/{creative-wallpaper,sidebar-bg,topbar-bg,sidebar-logo}.png
und färbt die Hinweis-Karten (rnotes/*.svg) hell mit G-Logo. Dazu die GRUB-Startauswahl (ISO und installiertes
System): Hintergrund, G-Logo, Auswahl-Balken in Indigo und helle Farben in theme.txt. Braucht rsvg-convert.
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INST = ROOT / "image/netinstall/installer"
BILD = ROOT / "shell/creative_shell/qml/Creative/wallpapers/szenen/aurora/bild.svg"
G = (ROOT / "image/branding/gibeon-g.svg").read_text(encoding="utf-8")


def svg_png(svg_text, out, w, h):
    subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-o", str(out)], input=svg_text.encode(), check=True)


def g_innen(x, y, size):
    """Das G als Gruppe zum Einbetten (eigene IDs, damit mehrere Bilder nicht kollidieren)."""
    body = G.split(">", 1)[1].rsplit("</svg>", 1)[0]
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = body.replace('id="band"', 'id="gband"').replace("url(#band)", "url(#gband)")
    body = body.replace('id="innen"', 'id="ginnen"').replace("url(#innen)", "url(#ginnen)")
    body = body.replace('id="balken"', 'id="gbalken"').replace("url(#balken)", "url(#gbalken)")
    return f'<g transform="translate({x},{y}) scale({size / 512})">{body}</g>'


def main():
    pix = INST / "pixmaps"
    # Hintergrund hinter Übersicht und Fortschritt: Aurora (16:10)
    bild = BILD.read_text(encoding="utf-8")
    svg_png(bild.replace('preserveAspectRatio="none"', ""), pix / "creative-wallpaper.png", 1920, 1200)
    for name, w, h in (("sidebar-bg.png", 300, 1000), ("topbar-bg.png", 64, 64)):
        svg_png(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}"><rect width="100%" height="100%" fill="#f5f6fb"/></svg>',
                pix / name, w, h)
    # Logo oben in der Seitenleiste: G im Glaskreis, darunter „Gibeon OS“
    logo = ('<svg xmlns="http://www.w3.org/2000/svg" width="150" height="125" viewBox="0 0 150 125">'
            '<defs><linearGradient id="glas" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/>'
            '<stop offset="1" stop-color="#eceefb"/></linearGradient></defs>'
            '<circle cx="75" cy="46" r="40" fill="url(#glas)" stroke="#dfe2f3" stroke-width="1.5"/>'
            + g_innen(51, 22, 48) +
            '<text x="75" y="114" text-anchor="middle" font-family="Liberation Sans, Arial, sans-serif" font-size="17" '
            'font-weight="700" fill="#1b1f3a">Gibeon OS</text></svg>')
    svg_png(logo, pix / "sidebar-logo.png", 150, 125)
    # Hinweis-Karten während der Installation: hell, Symbol-Kachel mit G
    for f in sorted((INST / "rnotes").glob("*.svg")):
        t = f.read_text(encoding="utf-8")
        t = re.sub(r'<rect width="750" height="120" rx="14" fill="[^"]+"/>',
                   '<defs><linearGradient id="kachel" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#e4e8ff"/>'
                   '<stop offset="1" stop-color="#efe3ff"/></linearGradient></defs>'
                   '<rect x="0.5" y="0.5" width="749" height="119" rx="14" fill="#ffffff" stroke="#e0e3f0"/>', t)
        t = re.sub(r'<rect x="22" y="26" width="68" height="68" rx="18" fill="[^"]+"/>\s*'
                   r'(<path d="M56 38c8 6[^>]*/>\s*<circle cx="56" cy="55"[^>]*/>\s*<path d="M51 80h10l-5 9z"[^>]*/>|<g transform="translate\(29,33\)[\s\S]*?</g>)',
                   '<rect x="22" y="26" width="68" height="68" rx="18" fill="url(#kachel)"/>' + g_innen(29, 33, 54), t)
        t = t.replace('fill="#dce6ff"', 'fill="#1b1f3a"').replace('fill="#a9b6d3"', 'fill="#5c6283"')
        f.write_text(t, encoding="utf-8")


def grub():
    g = ROOT / "image/netinstall/grub-theme"
    bild = BILD.read_text(encoding="utf-8")
    svg_png(bild, g / "background.png", 1920, 1080)
    logo = ('<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96">'
            '<defs><linearGradient id="glas" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/>'
            '<stop offset="1" stop-color="#eceefb"/></linearGradient></defs>'
            '<circle cx="48" cy="48" r="46" fill="url(#glas)" stroke="#dfe2f3" stroke-width="1.5"/>' + g_innen(18, 18, 60) + '</svg>')
    svg_png(logo, g / "logo.png", 96, 96)
    # Auswahl-Balken (9 Teile): Indigo, Ecken rund
    def teil(name, w, h, x, y):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">'
               f'<rect x="{-x}" y="{-y}" width="40" height="40" rx="10" fill="#4f5be3"/></svg>')
        svg_png(svg, g / f"select_{name}.png", w, h)
    for name, w, h, x, y in (("nw", 10, 10, 0, 0), ("n", 20, 10, 10, 0), ("ne", 10, 10, 30, 0),
                             ("w", 10, 20, 0, 10), ("c", 20, 20, 10, 10), ("e", 10, 20, 30, 10),
                             ("sw", 10, 10, 0, 30), ("s", 20, 10, 10, 30), ("se", 10, 10, 30, 30)):
        teil(name, w, h, x, y)
    for t in (ROOT / "image/grub-theme/theme.txt", g / "theme.txt"):
        text = t.read_text(encoding="utf-8")
        for a, b in (('desktop-color: "#12151b"', 'desktop-color: "#eef0f8"'), ('color = "#dce6ff"', 'color = "#1b1f3a"'),
                     ('item_color = "#dce6ff"', 'item_color = "#1b1f3a"'), ('selected_item_color = "#12151b"', 'selected_item_color = "#ffffff"'),
                     ('color = "#8fa0c4"', 'color = "#5c6283"'), ('color = "#5d6884"', 'color = "#8b90ab"'),
                     ("im Graphit-Look", "im Aurora-Look")):
            text = text.replace(a, b)
        t.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    grub()
    main()
