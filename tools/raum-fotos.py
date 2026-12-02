"""Prüfbilder für den Raum-Modus: Laufbereich und Figurengrößen über das Bild gelegt.

Aufruf: python3 tools/raum-fotos.py <ausgabeordner von raum.py> <ziel.png>
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

out, target = Path(sys.argv[1]), Path(sys.argv[2])
info = json.loads((out / "raum.json").read_text())
img = Image.open(out / "eingabe.png").convert("RGB")
floor = np.asarray(Image.open(out / "boden.png")) > 127
over = np.asarray(img).astype(float)
over[floor] = over[floor] * 0.5 + np.array([60, 200, 120]) * 0.5
pic = Image.fromarray(over.astype(np.uint8))
d = ImageDraw.Draw(pic)
rows = info["figur"]["pixel_pro_meter"]
if rows:
    pick = [rows[int(i)] for i in np.linspace(0, len(rows) - 1, min(6, len(rows)))]
    for n, (y, ppm, dist) in enumerate(pick):
        xs = np.flatnonzero(floor[y]) if y < floor.shape[0] else []
        if not len(xs):
            continue
        x = int(xs[len(xs) // 2] + (n - 2.5) * 0.06 * img.width)
        x = max(5, min(img.width - 5, x))
        hpx = ppm * 1.75
        w = hpx * 0.25
        d.rectangle([x - w / 2, y - hpx, x + w / 2, y], outline=(255, 60, 60), width=3)
        d.ellipse([x - w / 3, y - hpx, x + w / 3, y - hpx + w * 0.66], outline=(255, 60, 60), width=3)
        d.text((x + w / 2 + 4, y - hpx), f"1,75 m · {dist:.1f} m", fill=(255, 255, 255))
depth = Image.open(out / "tiefe-vorschau.png").convert("RGB").resize(img.size)
sheet = Image.new("RGB", (img.width * 2, img.height), (0, 0, 0))
sheet.paste(pic, (0, 0))
sheet.paste(depth, (img.width, 0))
sheet.save(target)
print("Foto:", target, "· Boden-Anteil", info["boden"]["anteil"], "· FOV", info["kamera"]["fov_x_grad"])
