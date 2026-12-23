#!/usr/bin/env python3
"""Zeichnet die Gibeon-Mauszeiger und schreibt das Cursor-Thema theme/cursor/Gibeon:
  left_ptr – lila Pfeil mit weißem Rand
  pointer  – lila Hand für Links und Knöpfe, mit kleiner Animation (ein Aurora-Ring
             pulsiert sanft von der Fingerspitze aus, dann Pause)
Xcursor-Dateien in mehreren Größen, Aliasse als Verknüpfungen; alle anderen Zeiger
(Text, Warten …) erbt das Thema von Breeze.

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
HAND_ALIASSE = ("pointing_hand", "hand", "hand1", "hand2",
                "e29285e634086352946a0e7090d73106", "9d800788f1b08800ae810202380a0822")
LINIE = (72, 50, 178, 255)           # Fingerfugen, etwas dunkler als die Füllung
RING = (185, 166, 255)               # Aurora-Lavendel für den Puls
PULS_BILDER = 9                      # Bilder der Ring-Animation …
PULS_MS = 70                         # … je 70 ms
PAUSE_MS = 1100                      # danach ruhig, damit es nicht nervt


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


# Hand in Einheiten, Fingerspitze oben bei x = 3.2 (dort ist der Hotspot)
HAND_TEILE = [                      # abgerundete Rechtecke (x0, y0, x1, y1, radius)
    (2.1, 0.0, 4.3, 7.4, 1.1),      # Zeigefinger
    (1.0, 5.4, 9.5, 12.0, 2.1),     # Handfläche
    (4.2, 4.5, 6.3, 8.4, 1.0),      # Mittelfinger (eingeklappt)
    (6.2, 5.0, 8.1, 8.6, 0.95),     # Ringfinger
    (8.0, 5.8, 9.7, 9.0, 0.85),     # kleiner Finger
]
DAUMEN = ((1.9, 9.8), (0.2, 6.9), 1.0)   # dicke Linie mit runden Enden (von, bis, halbe Breite)
FUGEN = [((4.3, 6.2), (4.3, 8.0)), ((6.25, 6.4), (6.25, 8.3)), ((8.05, 6.9), (8.05, 8.7))]


def hand_bilder(groesse):
    """→ ([(RGBA-Bild, Dauer ms), …], Hotspot x, y) – erst der Ring-Puls, dann die Pause."""
    ss = 8
    n = groesse * ss
    e = groesse * 0.058 * ss
    rand = max(1.0, groesse / 26) * ss
    ox, oy = rand * 1.2, groesse * 0.2 * ss          # oben Platz für den Ring
    P = lambda x, y: (ox + x * e, oy + y * e)

    maske = Image.new("L", (n, n), 0)
    dm = ImageDraw.Draw(maske)
    for x0, y0, x1, y1, r in HAND_TEILE:
        dm.rounded_rectangle((*P(x0, y0), *P(x1, y1)), radius=r * e, fill=255)
    (a, b, halb) = DAUMEN
    dm.line((P(*a), P(*b)), fill=255, width=int(halb * 2 * e))
    for x, y in (a, b):
        cx, cy = P(x, y)
        dm.ellipse((cx - halb * e, cy - halb * e, cx + halb * e, cy + halb * e), fill=255)

    breit = int(rand * 2) | 1
    umriss = maske.filter(ImageFilter.MaxFilter(breit))
    schatten_m = umriss.filter(ImageFilter.GaussianBlur(groesse * 0.07 * ss))
    schatten = Image.new("RGBA", (n, n), (20, 16, 60, 0))
    schatten.putalpha(schatten_m.point(lambda v: v * 110 // 255))
    schatten = schatten.transform((n, n), Image.AFFINE, (1, 0, 0, 0, 1, -groesse * 0.05 * ss))

    hand = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    weiss = Image.new("RGBA", (n, n), RAND)
    hand.paste(weiss, mask=umriss)
    lila = Image.new("RGBA", (n, n), FARBE)
    hand.paste(lila, mask=maske)
    dh = ImageDraw.Draw(hand)
    if groesse >= 32:                                  # Fingerfugen nur, wo man sie sieht
        for v, bis in FUGEN:
            dh.line((P(*v), P(*bis)), fill=LINIE, width=max(ss, int(e * 0.28)))
    grund = Image.alpha_composite(schatten, hand)

    spitze = P(3.2, 0.0)
    bilder = []
    for i in range(PULS_BILDER):
        t = (i + 1) / PULS_BILDER
        r = (0.9 + 2.6 * t) * e
        alpha = int(255 * (1 - t) ** 1.2)
        ring = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        dr = ImageDraw.Draw(ring)
        dick = max(ss, int(e * (0.6 - 0.3 * t)))
        dr.ellipse((spitze[0] - r, spitze[1] - r, spitze[0] + r, spitze[1] + r),
                   outline=(*RING, alpha), width=dick)
        dr.ellipse((spitze[0] - r + dick * 0.3, spitze[1] - r + dick * 0.3,
                    spitze[0] + r - dick * 0.3, spitze[1] + r - dick * 0.3),
                   outline=(255, 255, 255, alpha * 2 // 3), width=max(ss // 2, dick // 3))
        # Reihenfolge: Schatten, Ring, Hand – der Ring leuchtet hinter der Hand, auch auf dunklem Grund
        bild_i = Image.alpha_composite(Image.alpha_composite(schatten, ring), hand)
        bilder.append((bild_i.resize((groesse, groesse), Image.LANCZOS), PULS_MS))
    bilder.append((grund.resize((groesse, groesse), Image.LANCZOS), PAUSE_MS))
    return bilder, round(spitze[0] / ss), round(spitze[1] / ss)


def xcursor(bilder):
    """Xcursor-Datei aus [(nenngroesse, RGBA-Bild, xhot, yhot[, dauer ms]), …] (ARGB, vormultipliziert).
    Mehrere Bilder gleicher Nenngröße hintereinander ergeben eine Animation."""
    kopf = struct.pack("<4sIII", b"Xcur", 16, 0x10000, len(bilder))
    inhalt = []
    pos = 16 + 12 * len(bilder)
    toc = b""
    for nenn, im, xh, yh, *dauer in bilder:
        pixel = bytearray()
        for r, g, b, a in im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata():
            pixel += struct.pack("<I", (a << 24) | ((r * a // 255) << 16) | ((g * a // 255) << 8) | (b * a // 255))
        chunk = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, nenn, 1, im.width, im.height, xh, yh,
                            dauer[0] if dauer else 0) + bytes(pixel)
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
    hand = []
    for g in GROESSEN:
        folge, xh, yh = hand_bilder(g)
        hand += [(g, im, xh, yh, ms) for im, ms in folge]
    (ZIEL / "cursors" / "pointer").write_bytes(xcursor(hand))
    for ziel, namen in (("left_ptr", ALIASSE), ("pointer", HAND_ALIASSE)):
        for a in namen:
            p = ZIEL / "cursors" / a
            if p.is_symlink() or p.exists():
                p.unlink()
            os.symlink(ziel, p)
    (ZIEL / "index.theme").write_text(
        "[Icon Theme]\nName=Gibeon\nComment=Gibeon OS – lila Pfeil und Hand, alle anderen Zeiger von Breeze\n"
        "Inherits=breeze_cursors\n", encoding="utf-8")
    vorschau = Image.new("RGBA", (384, 192), (0, 0, 0, 0))
    vorschau.paste(bilder[3][1].resize((192, 192), Image.NEAREST), (0, 0))
    vorschau.paste(hand_bilder(48)[0][-1][0].resize((192, 192), Image.NEAREST), (192, 0))
    vorschau.save(ZIEL / "vorschau.png")


if __name__ == "__main__":
    main()
