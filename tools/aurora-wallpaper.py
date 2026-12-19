"""Neues Gibeon-OS-Design (Dez. 2026): heller Pastell-Hintergrund mit fließenden Wellen.

  python3 tools/aurora-wallpaper.py              → Szene „aurora“ für die Shell und Bilder für den Startbildschirm
  python3 tools/aurora-wallpaper.py --vorschau D → zusätzlich Vorschaubilder (PNG) nach D

Szene (shell/creative_shell/qml/Creative/wallpapers*/szenen/aurora):
  grund.svg    heller Grund mit weichen Farbwolken (Pfirsich, Vanille, Flieder, Eisblau)
  bild.svg     dasselbe mit den Wellen – Standbild (Sperrbildschirm, „nicht bewegen“)
  ebenen.json  die Wellen als Bänder; Wallpaper.qml lässt sie langsam wogen (Art „waves“)

Startbildschirm (image/plymouth/gibeon): hintergrund.png, wellen-a.png, wellen-b.png (breiter als der
Bildschirm, wandern langsam hin und her), logo.png (G im Glaskreis), ring-NN.png (Ladering 0–100 %),
glanz.png (Lichtpunkt, der um den Ring läuft).
"""
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H = 3840, 2160
SZENE = ROOT / "shell/creative_shell/qml/Creative"
PLY = ROOT / "image/plymouth/gibeon"
LOGO = ROOT / "image/branding/gibeon-g.svg"
GRUND = "#f6f7fb"
DAUER = 90000          # eine ganze Wellenbewegung dauert 90 s – „langsam“

WOLKEN = [  # cx, cy, r, Farbe, Deckkraft
    (260, 1700, 1350, "#ffd3bc", 0.75), (2780, 820, 1350, "#fff0c6", 0.7), (3560, 1950, 1150, "#e2d6ff", 0.75),
    (1900, 1780, 1250, "#cdeefa", 0.65), (3300, 120, 950, "#d3f1fb", 0.6), (820, 260, 1100, "#eceffe", 0.55),
    (1500, 900, 900, "#f4f0ff", 0.45),
]


def band(y0, amp, wv, unten, oben, p, farben, op, breath=0.1, k=1.0):
    """Ein Band zwischen zwei Kurven (oben/unten = Abstand zur Mittellinie)."""
    return {"y0": y0, "amp": amp, "wv": wv, "o1": unten, "a1": 1.0, "p1": p, "o2": oben, "a2": k, "p2": p + 0.25 * (1 - k),
            "op": op, "c": farben, "breath": breath}


def linie(y0, amp, wv, o, p, op, dicke=5):
    return {"y0": y0, "amp": amp, "wv": wv, "o1": o - dicke / 2, "a1": 1.0, "p1": p, "o2": o + dicke / 2, "a2": 1.0, "p2": p,
            "op": op, "c": ["#ffffff", "#ffffff", "#ffffff"]}


# Große Welle: kommt links von der Mitte, sinkt zur Bildmitte unten und steigt rechts wieder an
EBENEN = [
    {"kind": "waves", "points": 80, "dir": 1, "k2": 1, "breath": 0.08, "speed": 1, "ph": 0, "min": 0.9, "max": 1,
     "ribbons": [
         band(1430, 330, 0.62, -40, 420, 0.0, ["#a8ecf5", "#aac8ff", "#d4bcff"], 0.42, k=0.9),
         band(1520, 300, 0.62, 60, 560, 0.35, ["#c8f2f8", "#bcd3ff", "#e6d2ff"], 0.34, k=0.85),
         band(1640, 260, 0.62, 120, 700, 0.75, ["#dff7fb", "#d3e0ff", "#f0e4ff"], 0.4, k=0.9),
         linie(1430, 330, 0.62, -42, 0.0, 0.95),
         linie(1520, 300, 0.62, 58, 0.35, 0.6, 3),
     ]},
    # Zweite Welle oben rechts: zarter Schleier mit Lichtkante
    {"kind": "waves", "points": 80, "dir": -1, "k2": 1, "breath": 0.1, "speed": 1, "ph": 0.3, "min": 0.85, "max": 1,
     "ribbons": [
         band(620, 300, 0.48, -30, 260, 2.2, ["#ffffff", "#d8f3fb", "#e3dcff"], 0.36, k=0.8),
         linie(620, 300, 0.48, -32, 2.2, 0.9, 4),
     ]},
]


def kurve(r, o, a, p, T, dir_=1, k2=1, breath=0.1, n=80):
    amp = r["amp"] * (1 + breath * math.sin(T + r["p1"]))
    out = []
    for i in range(n + 1):
        x = -200 + (W + 400) * i / n
        y = (r["y0"] + o + amp * a * math.sin(2 * math.pi * r["wv"] * x / W + p + dir_ * T)
             + r["amp"] * 0.35 * math.sin(2 * math.pi * r["wv"] * 2.3 * x / W + 1.7 * p - dir_ * k2 * T))
        out.append((x, y))
    return out


def grund_svg():
    defs, kreise = [], []
    for i, (cx, cy, r, c, o) in enumerate(WOLKEN):
        defs.append(f'<radialGradient id="w{i}" cx="{cx}" cy="{cy}" r="{r}" gradientUnits="userSpaceOnUse">'
                    f'<stop offset="0" stop-color="{c}" stop-opacity="{o}"/><stop offset="0.55" stop-color="{c}" stop-opacity="{o * 0.45:.3f}"/>'
                    f'<stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>')
        kreise.append(f'<rect width="{W}" height="{H}" fill="url(#w{i})"/>')
    return defs, [f'<rect width="{W}" height="{H}" fill="{GRUND}"/>'] + kreise


def wellen_svg(ebenen, T=0.0, versatz=0):
    defs, teile = [], []
    nr = 0
    for ly in ebenen:
        for r in ly["ribbons"]:
            oben = kurve(r, r["o1"], r["a1"], r["p1"], T, ly["dir"], ly["k2"], ly["breath"])
            unten = kurve(r, r["o2"], r["a2"], r["p2"], T, ly["dir"], ly["k2"], ly["breath"])[::-1]
            pts = " ".join(f"{x + versatz:.1f},{y:.1f}" for x, y in oben + unten)
            c0, c1, c2 = r["c"]
            defs.append(f'<linearGradient id="b{nr}" x1="{-200 + versatz}" y1="0" x2="{W + 200 + versatz}" y2="0" gradientUnits="userSpaceOnUse">'
                        f'<stop offset="0" stop-color="{c0}" stop-opacity="0"/><stop offset="0.06" stop-color="{c0}"/>'
                        f'<stop offset="0.5" stop-color="{c1}"/><stop offset="0.94" stop-color="{c2}"/>'
                        f'<stop offset="1" stop-color="{c2}" stop-opacity="0"/></linearGradient>')
            teile.append(f'<polygon points="{pts}" fill="url(#b{nr})" opacity="{r["op"] * ly["max"]:.3f}"/>')
            nr += 1
    return defs, teile


def svg(defs, body, w=W, h=H, vb=None):
    vb = vb or f"0 0 {w} {h}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{vb}">\n'
            f'  <!-- Gibeon OS – Hintergrund „Aurora“ -->\n  <defs>{"".join(defs)}</defs>\n  '
            + "\n  ".join(body) + "\n</svg>\n")


def png(svg_text, out, w, h=None):
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f:
        f.write(svg_text)
    args = ["rsvg-convert", "-w", str(w)] + (["-h", str(h)] if h else []) + [f.name, "-o", str(out)]
    subprocess.run(args, check=True)


def szene():
    gd, gb = grund_svg()
    wd, wb = wellen_svg(EBENEN)
    daten = {"size": [W, H], "duration": DAUER, "starColor": "#ffffff", "stars": [], "layers": [
        {"file": "grund.svg", "kind": "static"}] + EBENEN}
    # Schreibtisch (hell/dunkel teilen sich seit Aurora dasselbe Bild) und Anmeldebildschirm (SDDM)
    for d in [SZENE / o / "szenen" / "aurora" for o in ("wallpapers", "wallpapers-light")] + [ROOT / "login/creative/aurora"]:
        d.mkdir(parents=True, exist_ok=True)
        (d / "grund.svg").write_text(svg(gd, gb), encoding="utf-8")
        (d / "bild.svg").write_text(svg(gd + wd, gb + wb), encoding="utf-8")
        (d / "ebenen.json").write_text(json.dumps(daten, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def startbild():
    """Bilder für den Startbildschirm (Plymouth, Skript-Thema) – Grundmaß 1920×1080."""
    PLY.mkdir(parents=True, exist_ok=True)
    gd, gb = grund_svg()
    png(svg(gd, gb), PLY / "hintergrund.png", 1920, 1080)
    # Wellen breiter als der Bildschirm (+25 %), damit sie hin und her wandern können
    breit = int(W * 1.25)
    for name, ebene in (("wellen-a.png", EBENEN[0]), ("wellen-b.png", EBENEN[1])):
        wd, wb = wellen_svg([ebene], versatz=0)
        # Kurven über die volle Breite: x von -200 … W+200 → auf breit strecken
        body = [f'<g transform="scale({breit / W:.4f},1)">'] + wb + ["</g>"]
        png(svg(wd, body, breit, H), PLY / name, int(1920 * 1.25), 1080)
    # Logo im Glaskreis
    g = LOGO.read_text(encoding="utf-8")
    inner = g[g.index(">", g.index("<svg")) + 1:g.rindex("</svg>")]
    glas = f'''<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400" viewBox="0 0 400 400">
  <defs>
    <radialGradient id="schein" cx="200" cy="200" r="200" gradientUnits="userSpaceOnUse">
      <stop offset="0.6" stop-color="#c9b8ff" stop-opacity="0.35"/><stop offset="1" stop-color="#c9b8ff" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="glas" x1="0" y1="60" x2="0" y2="340" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.95"/><stop offset="1" stop-color="#f1f2fb" stop-opacity="0.85"/>
    </linearGradient>
  </defs>
  <circle cx="200" cy="200" r="200" fill="url(#schein)"/>
  <circle cx="200" cy="200" r="132" fill="url(#glas)" stroke="#ffffff" stroke-width="3"/>
  <circle cx="200" cy="200" r="132" fill="none" stroke="#dcd8f2" stroke-width="1.5" stroke-opacity="0.8"/>
  <g transform="translate(118,118) scale(0.32)">{inner}</g>
</svg>'''
    png(glas, PLY / "logo.png", 400)
    # Ladering: 0 … 100 % in 48 Stufen, Blau → Violett → Flieder
    for i in range(49):
        f = i / 48
        a0, a1 = -90, -90 + 360 * f
        x0, y0 = 200 + 150 * math.cos(math.radians(a0)), 200 + 150 * math.sin(math.radians(a0))
        x1, y1 = 200 + 150 * math.cos(math.radians(a1)), 200 + 150 * math.sin(math.radians(a1))
        gross = 1 if a1 - a0 > 180 else 0
        bogen = "" if f == 0 else (
            '<circle cx="200" cy="200" r="150" fill="none" stroke="url(#ring)" stroke-width="7"/>' if f >= 1 else
            f'<path d="M {x0:.2f} {y0:.2f} A 150 150 0 {gross} 1 {x1:.2f} {y1:.2f}" fill="none" stroke="url(#ring)" stroke-width="7" stroke-linecap="round"/>')
        png(f'''<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400" viewBox="0 0 400 400">
  <defs><linearGradient id="ring" x1="60" y1="60" x2="340" y2="340" gradientUnits="userSpaceOnUse">
    <stop offset="0" stop-color="#4b6bff"/><stop offset="0.5" stop-color="#8b5cf6"/><stop offset="1" stop-color="#d6a8ff"/></linearGradient></defs>
  <circle cx="200" cy="200" r="150" fill="none" stroke="#ffffff" stroke-opacity="0.75" stroke-width="7"/>
  {bogen}
</svg>''', PLY / f"ring-{i:02d}.png", 400)
    png('''<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
  <defs><radialGradient id="g" cx="32" cy="32" r="32" gradientUnits="userSpaceOnUse">
    <stop offset="0" stop-color="#ffffff"/><stop offset="0.25" stop-color="#e9dcff" stop-opacity="0.95"/>
    <stop offset="1" stop-color="#b48cff" stop-opacity="0"/></radialGradient></defs>
  <circle cx="32" cy="32" r="32" fill="url(#g)"/></svg>''', PLY / "glanz.png", 64)


def vorschau(ordner):
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    gd, gb = grund_svg()
    for i, T in enumerate((0, 1.6, 3.2)):
        wd, wb = wellen_svg(EBENEN, T)
        png(svg(gd + wd, gb + wb), ordner / f"aurora-{i}.png", 1920, 1080)


if __name__ == "__main__":
    szene()
    startbild()
    if "--vorschau" in sys.argv:
        vorschau(sys.argv[sys.argv.index("--vorschau") + 1])
    print("fertig")
