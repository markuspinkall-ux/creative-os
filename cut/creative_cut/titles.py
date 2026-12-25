"""Titel als durchsichtige PNG-Bilder (QPainter) – MLT legt sie als Bild-Clip über das Video."""
import hashlib
import json
import os
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen

DEFAULTS = {
    "text": "Titel", "schrift": "Inter", "groesse": 7.0, "gewicht": 700, "farbe": "#ffffff",
    "x": 0.5, "y": 0.5, "ausrichtung": "mitte", "kontur": 0.0, "konturfarbe": "#000000",
    "schatten": False, "kasten": False, "kastenfarbe": "#4f5be3", "kastendeckung": 0.9,
    "buchstabenabstand": 0, "kursiv": False, "bewegung": "", "blende": 12,
}


def cache_dir():
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "creative-cut" / "titel"
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError:                       # z. B. kein beschreibbares Zuhause (Build, Gastsitzung)
        import tempfile
        base = Path(tempfile.gettempdir()) / f"creative-cut-{os.getuid()}" / "titel"
        base.mkdir(parents=True, exist_ok=True)
    return base


def values(title):
    v = dict(DEFAULTS)
    v.update({k: title[k] for k in title if k in DEFAULTS})
    return v


def render(title, width, height):
    """Zeichnet den Titel in Projektgröße. Größe ist Prozent der Bildhöhe (wie in Kdenlive)."""
    v = values(title)
    img = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    font = QFont(v["schrift"])
    font.setPixelSize(max(4, round(v["groesse"] / 100 * height)))
    font.setWeight(QFont.Weight(int(v["gewicht"])))
    font.setItalic(bool(v["kursiv"]))
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, float(v["buchstabenabstand"]))
    fm = QFontMetricsF(font)
    lines = str(v["text"]).split("\n")
    line_h = fm.height() * 1.12
    block_w = max((fm.horizontalAdvance(line) for line in lines), default=0)
    block_h = line_h * len(lines)
    cx, cy = v["x"] * width, v["y"] * height
    align = v["ausrichtung"]
    left = cx if align == "links" else cx - block_w if align == "rechts" else cx - block_w / 2
    top = cy - block_h / 2
    if v["kasten"]:
        pad = font.pixelSize() * 0.45
        box = QColor(v["kastenfarbe"])
        box.setAlphaF(max(0.0, min(1.0, float(v["kastendeckung"]))))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(box)
        p.drawRoundedRect(QRectF(left - pad, top - pad * 0.6, block_w + 2 * pad, block_h + pad * 1.2), pad * 0.5, pad * 0.5)
    path = QPainterPath()
    for i, line in enumerate(lines):
        w = fm.horizontalAdvance(line)
        x = left if align == "links" else left + block_w - w if align == "rechts" else left + (block_w - w) / 2
        path.addText(QPointF(x, top + i * line_h + fm.ascent()), font, line)
    if v["schatten"]:
        p.save()
        p.translate(font.pixelSize() * 0.05, font.pixelSize() * 0.07)
        p.fillPath(path, QColor(0, 0, 0, 140))
        p.restore()
    if v["kontur"] > 0:
        p.strokePath(path, QPen(QColor(v["konturfarbe"]), float(v["kontur"]) / 100 * height,
                                Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.fillPath(path, QColor(v["farbe"]))
    p.end()
    return img


def image_path(title, width, height):
    """PNG des Titels im Zwischenspeicher (gleicher Inhalt → gleiche Datei)."""
    key = hashlib.sha1(json.dumps([values(title), width, height], sort_keys=True).encode()).hexdigest()[:16]
    path = cache_dir() / f"{key}.png"
    if not path.exists():
        img = render(title, width, height)
        tmp = path.with_name(path.name + ".neu.png")
        img.save(str(tmp), "PNG")
        tmp.replace(path)
    return str(path)
