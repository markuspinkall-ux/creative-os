"""Start-/Herunterfahr-Logo von Gibeon OS je Akzentfarbe (Plymouth).

Quellen: image/plymouth/quellen/erde.jpg (blau) und mars.jpg (orange), beide „GIBEON OS“ auf Schwarz.
Grün, Lila und Grau entstehen aus diesen Bildern: nur der Planet (kräftige Farben) wird umgefärbt,
die weiße Schrift bleibt unverändert.

    python3 tools/bootlogo.py            → image/plymouth/watermark.png (blau) und varianten/<akzent>.png
    python3 tools/bootlogo.py --vorschau ordner   → zusätzlich Vorschaubilder 1920×1080
"""
import colorsys
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PLY = ROOT / "image" / "plymouth"
BREITE = 720

# Akzent → (Quelle, Umfärbung)
VARIANTEN = {
    "blau": ("erde.jpg", None),
    "orange": ("mars.jpg", None),
    "gruen": ("erde.jpg", ("dreh", -0.22)),     # Meer blau → grün, Land grün → gelbgrün
    "lila": ("mars.jpg", ("dreh", -0.30)),      # Rot-Orange → Violett
    "grau": ("mars.jpg", ("grau", 0.0)),        # Mars ohne Farbe → mondgrauer Planet
}


def umfaerben(im, art):
    if art is None:
        return im
    mode, wert = art
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b = (c / 255 for c in px[x, y])
            h, s, v = colorsys.rgb_to_hsv(r, g, b)
            if s < 0.18:            # Schrift (weiß/grau) und Hintergrund bleiben
                continue
            if mode == "dreh":
                h = (h + wert) % 1.0
            else:
                s = s * 0.08
                v = min(1.0, v * 1.05)
            r, g, b = colorsys.hsv_to_rgb(h, s, v)
            px[x, y] = (round(r * 255), round(g * 255), round(b * 255))
    return im


def logo(akzent):
    quelle, art = VARIANTEN[akzent]
    im = Image.open(PLY / "quellen" / quelle).convert("RGB")
    gray = im.convert("L").point(lambda v: 255 if v > 40 else 0)
    x0, y0, x1, y1 = gray.getbbox()
    pad = 12
    im = im.crop((x0 - pad, y0 - pad, x1 + pad, y1 + pad))
    im = umfaerben(im, art)
    # Schwarz → durchsichtig (weicher Übergang, saubere Kanten)
    out = Image.new("RGBA", im.size)
    out.putdata([(r, g, b, 0 if max(r, g, b) < 14 else 255 if max(r, g, b) > 60 else int((max(r, g, b) - 14) * 255 / 46))
                 for r, g, b in im.getdata()])
    return out.resize((BREITE, round(out.height * BREITE / out.width)), Image.LANCZOS)


def main(argv):
    (PLY / "varianten").mkdir(exist_ok=True)
    vorschau = Path(argv[argv.index("--vorschau") + 1]) if "--vorschau" in argv else None
    for akzent in VARIANTEN:
        bild = logo(akzent)
        ziel = PLY / "watermark.png" if akzent == "blau" else PLY / "varianten" / f"{akzent}.png"
        bild.save(ziel, optimize=True)
        print("geschrieben:", ziel.relative_to(ROOT))
        if vorschau:
            vorschau.mkdir(parents=True, exist_ok=True)
            bg = Image.new("RGB", (1920, 1080), (0, 0, 0))
            bg.paste(bild, ((1920 - bild.width) // 2, (1080 - bild.height) // 2), bild)
            bg.save(vorschau / f"bootlogo-{akzent}.png")


if __name__ == "__main__":
    main(sys.argv[1:])
