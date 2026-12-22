#!/usr/bin/env python3
"""Zeichnet den Gibeon-Mauszeiger (lila Pfeil mit weißem Rand) und schreibt das Cursor-Thema
theme/cursor/Gibeon: Xcursor-Datei „left_ptr“ in mehreren Größen, Aliasse als Verknüpfungen,
alle anderen Zeiger (Hand, Text, Warten …) erbt das Thema von Breeze.

  python3 theme/cursor/zeiger-bauen.py        (braucht Pillow; das Ergebnis liegt im Repo)
"""
import os
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ZIEL = Path(__file__).resolve().parent / "Gibeon"
GROESSEN = (24, 32, 36, 48, 64, 72, 96)
FARBE = (106, 77, 225, 255)          # #6a4de1 wie im Vorbild
RAND = (255, 255, 255, 255)
# Pfeilspitze bei (0,0); Einheiten: Höhe des Pfeils = 12
FORM = [(0.0, 0.0), (11.0, 4.6), (6.2, 6.0), (4.4, 11.6)]
ALIASSE = ("default", "arrow", "top_left_arrow", "left_arrow")


def bild(groesse):
    """→ (RGBA-Bild groesse×groesse, Hotspot x, y)"""
    ss = 8
    n = groesse * ss
    einheit = groesse * 0.058 * ss               # 12 Einheiten ≈ 70 % der Nenngröße
    rand = max(1.0, groesse / 26) * ss
    ox, oy = rand * 1.1, rand * 1.1                # Platz für den Rand oben links
    punkte = [(ox + x * einheit, oy + y * einheit) for x, y in FORM]

    schatten = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ds = ImageDraw.Draw(schatten)
    verschoben = [(x, y + groesse * 0.05 * ss) for x, y in punkte]
    ds.polygon(verschoben, fill=(20, 16, 60, 110))
    ds.line(verschoben + [verschoben[0]], fill=(20, 16, 60, 110), width=int(rand * 2), joint="curve")
    schatten = schatten.filter(ImageFilter.GaussianBlur(groesse * 0.07 * ss))

    zeiger = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    dz = ImageDraw.Draw(zeiger)
    dz.line(punkte + [punkte[0], punkte[1]], fill=RAND, width=int(rand * 2), joint="curve")
    for x, y in punkte:                                   # runde Ecken im Rand
        dz.ellipse((x - rand, y - rand, x + rand, y + rand), fill=RAND)
    dz.polygon(punkte, fill=RAND)
    # Füllung etwas nach innen, damit der weiße Rand rundum gleich breit bleibt
    mitte = (sum(x for x, _ in punkte) / 4, sum(y for _, y in punkte) / 4)
    innen = [(mx + (x - mx) * 0.9, my + (y - my) * 0.9) for (x, y), (mx, my) in zip(punkte, [mitte] * 4)]
    innen[0] = (punkte[0][0] + rand * 0.55, punkte[0][1] + rand * 0.55)
    dz.polygon(innen, fill=FARBE)

    ganz = Image.alpha_composite(schatten, zeiger).resize((groesse, groesse), Image.LANCZOS)
    return ganz, round(ox / ss), round(oy / ss)


def xcursor(bilder):
    """Xcursor-Datei aus [(nenngroesse, RGBA-Bild, xhot, yhot), …] (ARGB, vormultipliziert)."""
    kopf = struct.pack("<4sIII", b"Xcur", 16, 0x10000, len(bilder))
    inhalt = []
    pos = 16 + 12 * len(bilder)
    toc = b""
    for nenn, im, xh, yh in bilder:
        pixel = bytearray()
        for r, g, b, a in im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata():
            pixel += struct.pack("<I", (a << 24) | ((r * a // 255) << 16) | ((g * a // 255) << 8) | (b * a // 255))
        chunk = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, nenn, 1, im.width, im.height, xh, yh, 0) + bytes(pixel)
        toc += struct.pack("<III", 0xFFFD0002, nenn, pos)
        inhalt.append(chunk)
        pos += len(chunk)
    return kopf + toc + b"".join(inhalt)


def main():
    (ZIEL / "cursors").mkdir(parents=True, exist_ok=True)
    bilder = []
    for g in GROESSEN:
        im, xh, yh = bild(g)
        bilder.append((g, im, xh, yh))
    (ZIEL / "cursors" / "left_ptr").write_bytes(xcursor(bilder))
    for a in ALIASSE:
        p = ZIEL / "cursors" / a
        if p.is_symlink() or p.exists():
            p.unlink()
        os.symlink("left_ptr", p)
    (ZIEL / "index.theme").write_text(
        "[Icon Theme]\nName=Gibeon\nComment=Gibeon OS – lila Pfeil, alle anderen Zeiger von Breeze\nInherits=breeze_cursors\n",
        encoding="utf-8")
    bilder[3][1].resize((192, 192), Image.NEAREST).save(ZIEL / "vorschau.png")


if __name__ == "__main__":
    main()
