"""Gibeon OS 5 „Jolly Jupiter“: bewegter Hintergrund mit drehendem Pastell-Jupiter.

  python3 tools/jupiter-wallpaper.py              → Szene „jupiter“ (hell und dunkel teilen sich dieselbe)
  python3 tools/jupiter-wallpaper.py --vorschau D → zusätzlich Vorschaubilder (PNG) nach D

Erinnert an „Aurora“: derselbe helle Grund mit Farbwolken und die fließenden Lichtbänder – darüber jetzt
ein großer Jupiter in Pastelltönen, der sich langsam dreht (ShaderEffect jupiter.frag: Kugel mit Licht,
Dämmerungskante und Atmosphärenschein), ein schimmernder Aurora-Ring und drei Monde auf Umlaufbahnen,
die hinter dem Planeten verschwinden.

Szene (shell/creative_shell/qml/Creative/wallpapers*/szenen/jupiter):
  grund.svg      heller Grund (wie Aurora) mit Funkelsternen
  textur.png     Wolkenbänder des Planeten (abgewickelt, waagrecht nahtlos) – dreht sich im Shader
  planet.png     derselbe Planet als fertiges Bild (Ersatz, falls der Shader nicht läuft, und für bild.svg)
  ring-hinten.png / ring-vorne.png   Aurora-Ring, hinterer Teil hinter, vorderer vor dem Planeten
  mond-*.svg     die Monde
  bild.svg       alles zusammen als Standbild (Sperrbildschirm, „nicht bewegen“)
  ebenen.json    Ebenen für Wallpaper.qml
"""
import base64
import importlib.util
import io
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
W, H = 3840, 2160
SZENE = ROOT / "shell/creative_shell/qml/Creative"
DAUER = 90000              # eine Runde: Planet dreht sich einmal, Wellen wogen einmal

# Aurora-Grund und -Wellen wiederverwenden – der neue Hintergrund soll an den alten erinnern
_spec = importlib.util.spec_from_file_location("aurora", ROOT / "tools/aurora-wallpaper.py")
aurora = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(aurora)

# Planet: Mitte, Radius, Neigung der Bänder (Grad, gegen den Uhrzeigersinn positiv), Licht von oben links
PCX, PCY, PR = 2600, 930, 600
NEIGUNG = 16
RING_RX, RING_RY = 1.7, 0.36
LICHT = (-0.62, -0.5, 0.62)
TW, TH = 2048, 1024        # Textur (abgewickelt)

# Bänder von Nord (v=0) nach Süd (v=1): Grenze, Farbe – Pastell passend zu Aurora
BAENDER = [
    (0.00, "#c7d3f6"), (0.10, "#d8d9fb"), (0.17, "#efe7ff"), (0.23, "#f9d9cf"), (0.29, "#fff1e4"),
    (0.35, "#ffc6b0"), (0.41, "#e8c4ea"), (0.455, "#fff6ea"), (0.545, "#d6ecfa"), (0.58, "#fff3e6"),
    (0.62, "#ffbfa8"), (0.70, "#ffe9dc"), (0.75, "#e2d4ff"), (0.81, "#fbe3d6"), (0.87, "#dcd9fb"),
    (0.93, "#c9d4f6"), (1.01, "#c2cef4"),
]
FLECK = (0.30, 0.655, 0.075, 0.038, "#ff9e8c")   # großer roter (hier: korallfarbener) Fleck: u, v, rx, ry


def _hex(c):
    c = c.lstrip("#")
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255


def textur():
    """Abgewickelte Wolkenbänder, waagrecht nahtlos (alle Wellen haben ganzzahlige Frequenzen in u)."""
    rng = np.random.default_rng(5)
    u = np.linspace(0, 1, TW, endpoint=False, dtype=np.float32)[None, :]
    v = (np.arange(TH, dtype=np.float32)[:, None] + 0.5) / TH
    # Verwirbelung der Bandgrenzen
    warp = np.zeros((TH, TW), np.float32)
    for _ in range(22):
        k = int(rng.integers(1, 8))
        fy = rng.uniform(2, 16)
        a = rng.uniform(0.002, 0.007) / (1 + k * 0.25)
        warp += a * np.sin(2 * np.pi * k * u + fy * v * 2 * np.pi + rng.uniform(0, 6.3))
    # Am Äquator stärkere „Girlanden“
    eq = np.exp(-((v - 0.5) / 0.05) ** 2)
    warp += eq * 0.012 * np.sin(2 * np.pi * 9 * u + 30 * v) * np.sin(2 * np.pi * 3 * u + 1.2)
    # Strudel um den Fleck
    fu, fv, frx, fry, fc = FLECK
    du = (u - fu + 0.5) % 1 - 0.5
    d = np.sqrt((du / (frx * 2.2)) ** 2 + ((v - fv) / (fry * 2.2)) ** 2)
    ang = np.arctan2((v - fv) / fry, du / frx)
    swirl = np.exp(-d * d * 1.6)
    warp += swirl * 0.018 * np.sin(ang * 2 + d * 9)
    b = np.clip(v + warp, 0, 0.9999)
    # Farbe: weicher Übergang zwischen den Bändern
    grenzen = np.array([g for g, _ in BAENDER], np.float32)
    farben = np.stack([_hex(c) for _, c in BAENDER])
    idx = np.clip(np.searchsorted(grenzen, b, side="right") - 1, 0, len(BAENDER) - 2)
    g0, g1 = grenzen[idx], grenzen[idx + 1]
    t = np.clip((b - g0) / np.maximum(g1 - g0, 1e-4), 0, 1)
    t = np.clip((t - 0.72) / 0.28, 0, 1)                 # Band breit, Übergang schmal und weich
    t = t * t * (3 - 2 * t)
    col = farben[idx] * (1 - t[..., None]) + farben[idx + 1] * t[..., None]
    # feine Streifen im Band (Helligkeit)
    streifen = 1 + 0.035 * np.sin(b * 2 * np.pi * 70) + 0.02 * np.sin(b * 2 * np.pi * 190 + 2 * np.pi * 3 * u)
    col = col * streifen[..., None]
    # Fleck mit hellem Rand
    fl = np.sqrt((du / frx) ** 2 + ((v - fv) / fry) ** 2)
    kern = np.clip(1.15 - fl, 0, 1) ** 0.7
    rand = np.exp(-((fl - 1.05) / 0.12) ** 2)
    col = col * (1 - kern[..., None] * 0.9) + _hex(fc) * kern[..., None] * 0.9
    col = col + rand[..., None] * 0.08
    # helle Wirbel-Ovale im Süden
    for ou, ov, orx, ory in ((0.62, 0.73, 0.022, 0.012), (0.70, 0.735, 0.018, 0.01), (0.80, 0.728, 0.02, 0.011),
                             (0.08, 0.27, 0.016, 0.009), (0.92, 0.84, 0.02, 0.011)):
        ddu = (u - ou + 0.5) % 1 - 0.5
        o = np.exp(-(((ddu / orx) ** 2 + ((v - ov) / ory) ** 2) ** 1.5))
        col = col * (1 - o[..., None] * 0.7) + np.array([1, 0.99, 0.98], np.float32) * o[..., None] * 0.7
    return np.clip(col, 0, 1)


def kugel(tex, r_px, spin=0.0, rand=1.25):
    """Planet wie im Shader berechnen (für planet.png und die Vorschau). Gibt RGBA (vormultipliziert nicht)."""
    n = int(2 * r_px * rand)
    k = (np.arange(n, dtype=np.float32) + 0.5) / n * 2 - 1
    qx, qy = np.meshgrid(k * rand, k * rand)
    d = np.sqrt(qx * qx + qy * qy)
    inside = d < 1
    z = np.sqrt(np.clip(1 - d * d, 0, 1))
    a = math.radians(NEIGUNG)
    rx = qx * math.cos(a) - qy * math.sin(a)
    ry = qx * math.sin(a) + qy * math.cos(a)
    # gedrehte Kugel: Breite/Länge
    lat = np.arcsin(np.clip(ry, -1, 1))
    zz = np.sqrt(np.clip(1 - ry * ry, 1e-6, 1))
    lon = np.arctan2(rx, z)
    uu = (spin + lon / (2 * np.pi) + 0.5) % 1
    vv = 0.5 + lat / np.pi
    th, tw = tex.shape[:2]
    col = tex[np.clip((vv * th).astype(int), 0, th - 1), np.clip((uu * tw).astype(int), 0, tw - 1)]
    L = np.array(LICHT, np.float32)
    L /= np.linalg.norm(L)
    diff = np.clip(qx * L[0] + qy * L[1] + z * L[2], 0, 1)
    out = shade(col, diff, z, d)
    alpha = np.clip((1 - d) * r_px, 0, 1)
    # Atmosphärenschein außerhalb
    halo = np.exp(-(d - 1) * 9) * 0.5 * (d >= 1)
    halo_col = _hex("#dfe3ff")
    rgb = np.where(inside[..., None], out, halo_col)
    a_all = np.where(inside, alpha, halo)
    return np.dstack([rgb, a_all])


def shade(col, diff, z, d):
    """Licht wie im Shader: hell und pastellig, Nachtseite fliederfarben statt schwarz, heller Rand."""
    flieder = _hex("#9c8fe0")
    licht = 0.8 + 0.3 * diff
    c = col * licht[..., None]
    nacht = np.clip(1 - diff * 1.6, 0, 1) ** 1.5
    c = c * (1 - nacht[..., None] * 0.5) + flieder * nacht[..., None] * 0.5
    fres = np.clip(1 - z, 0, 1) ** 3
    c = c + fres[..., None] * 0.35 * _hex("#eef0ff")
    glanz = np.clip(diff, 0, 1) ** 24 * 0.12
    return np.clip(c + glanz[..., None], 0, 1)


def ring_svgs():
    """Aurora-Ring: mehrere zarte Ellipsen in Eisblau → Blau → Flieder, gekippt wie die Bänder."""
    rx, ry = PR * RING_RX, PR * RING_RY
    defs = (f'<linearGradient id="rg" x1="{PCX - rx}" y1="0" x2="{PCX + rx}" y2="0" gradientUnits="userSpaceOnUse">'
            '<stop offset="0" stop-color="#a8ecf5" stop-opacity="0"/><stop offset="0.12" stop-color="#a8ecf5"/>'
            '<stop offset="0.5" stop-color="#aac8ff"/><stop offset="0.88" stop-color="#d4bcff"/>'
            '<stop offset="1" stop-color="#d4bcff" stop-opacity="0"/></linearGradient>'
            '<filter id="weich" x="-10%" y="-50%" width="120%" height="200%"><feGaussianBlur stdDeviation="1.5"/></filter>')
    ringe = []
    for f, sw, op in ((1.0, 40, 0.55), (1.07, 14, 0.7), (0.92, 8, 0.6), (1.16, 4, 0.75)):
        ringe.append(f'<ellipse cx="{PCX}" cy="{PCY}" rx="{rx * f:.1f}" ry="{ry * f:.1f}" fill="none" '
                     f'stroke="url(#rg)" stroke-width="{sw}" opacity="{op}"/>')
    ringe.append(f'<ellipse cx="{PCX}" cy="{PCY}" rx="{rx * 1.12:.1f}" ry="{ry * 1.12:.1f}" fill="none" '
                 f'stroke="#ffffff" stroke-width="2.5" opacity="0.9"/>')
    out = {}
    for name, (y0, h) in (("ring-hinten.svg", (0, PCY)), ("ring-vorne.svg", (PCY, H - PCY))):
        cid = "c" + name[5]
        clip = f'<clipPath id="{cid}"><rect x="-2000" y="{y0}" width="{W + 4000}" height="{h}"/></clipPath>'
        body = (f'<g transform="rotate({-NEIGUNG} {PCX} {PCY})"><g clip-path="url(#{cid})">'
                f'<g filter="url(#weich)">{"".join(ringe[:-1])}</g>{ringe[-1]}</g></g>')
        out[name] = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
                     f'  <defs>{defs}{clip}</defs>\n  {body}\n</svg>\n')
    return out


MONDE = [  # Datei, Farben (hell, dunkel), Größe, Bahn-Faktor, Tempo (ganzzahlig: Runde schließt nahtlos), Phase
    ("mond-io.svg", ("#fff3cf", "#f1b98f"), 60, 1.35, 2, 0.12),
    ("mond-europa.svg", ("#ffffff", "#bcc8ef"), 50, 1.6, 1, 0.6),
    ("mond-ganymed.svg", ("#f3ecff", "#a79bd8"), 84, 1.92, 1, 0.08),
]


def mond_svg(hell, dunkel):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200" viewBox="0 0 200 200">
  <defs>
    <radialGradient id="k" cx="70" cy="66" r="125" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#ffffff"/><stop offset="0.35" stop-color="{hell}"/><stop offset="1" stop-color="{dunkel}"/>
    </radialGradient>
    <radialGradient id="s" cx="100" cy="100" r="100" gradientUnits="userSpaceOnUse">
      <stop offset="0.78" stop-color="#ffffff" stop-opacity="0.55"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <circle cx="100" cy="100" r="100" fill="url(#s)"/>
  <circle cx="100" cy="100" r="78" fill="url(#k)"/>
  <circle cx="100" cy="100" r="77" fill="none" stroke="#ffffff" stroke-opacity="0.7" stroke-width="2"/>
</svg>
'''


def sterne():
    rng = np.random.default_rng(11)
    out = []
    for _ in range(70):
        x, y = float(rng.uniform(80, W - 80)), float(rng.uniform(60, 1250))
        if math.hypot(x - PCX, y - PCY) < PR * 1.35:
            continue
        out.append({"x": round(x), "y": round(y), "r": round(float(rng.uniform(1.6, 4.2)), 1),
                    "o": round(float(rng.uniform(0.35, 0.85)), 2), "s": int(rng.integers(1, 4)), "p": round(float(rng.uniform(0, 1)), 2)})
    return out


def png_b64(arr):
    buf = io.BytesIO()
    Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


def szene(vorschau=None):
    tex = textur()
    planet = kugel(tex, PR)
    ringe = ring_svgs()
    gd, gb = aurora.grund_svg()
    wd, wb = aurora.wellen_svg([aurora.EBENEN[0]])                  # große Welle vor dem Planeten
    od, ob = aurora.wellen_svg([aurora.EBENEN[1]])                  # obere Welle dahinter
    od = [x.replace('id="b', 'id="o') for x in od]
    ob = [x.replace('url(#b', 'url(#o') for x in ob]
    n = planet.shape[0]
    bahn = []
    for datei, _, groesse, f, tempo, ph in MONDE:
        bahn.append({"kind": "orbit", "file": datei, "turn": False, "cx": PCX, "cy": PCY,
                     "rx": round(PR * f), "ry": round(PR * f * RING_RY / RING_RX),
                     "tilt": -NEIGUNG, "speed": tempo, "ph": ph, "w": groesse, "h": groesse})
    ebenen = ([{"file": "grund.svg", "kind": "static"},
               {"kind": "sway", "file": "ring-hinten.png", "z": 15, "speed": 2, "min": 0.8, "max": 1},
               {"kind": "planet", "file": "textur.png", "still": "planet.png", "z": 20, "cx": PCX, "cy": PCY, "r": PR,
                "rand": 1.25, "tilt": NEIGUNG, "light": list(LICHT), "speed": 1},
               {"kind": "sway", "file": "ring-vorne.png", "z": 25, "speed": 2, "min": 0.8, "max": 1}]
              + bahn + [dict(aurora.EBENEN[0]), dict(aurora.EBENEN[1], z=12)])
    daten = {"size": [W, H], "duration": DAUER, "starColor": "#a9b6ff", "stars": sterne(), "layers": ebenen}
    # Standbild: Grund, hinterer Ring, Planet, vorderer Ring, Monde vorne, Wellen
    pl = (f'<image x="{PCX - n / 2:.1f}" y="{PCY - n / 2:.1f}" width="{n}" height="{n}" '
          f'href="data:image/png;base64,{png_b64(planet)}"/>')

    def inner(s):
        return s[s.index(">", s.index("<svg")) + 1:s.rindex("</svg>")]

    monde_bild = []
    for m, (datei, (hell, dunkel), groesse, f, tempo, ph) in zip(bahn, MONDE):
        t = 2 * math.pi * ph
        a = math.radians(m["tilt"])
        ox, oy = m["rx"] * math.cos(t), m["ry"] * math.sin(t)
        x = PCX + ox * math.cos(a) - oy * math.sin(a)
        y = PCY + ox * math.sin(a) + oy * math.cos(a)
        if math.sin(t) >= 0:
            monde_bild.append(f'<g transform="translate({x - groesse / 2:.1f},{y - groesse / 2:.1f}) scale({groesse / 200:.4f})">'
                              f'{inner(mond_svg(hell, dunkel)).replace("id=\"k\"", f"id=\"k{datei}\"").replace("url(#k)", f"url(#k{datei})").replace("id=\"s\"", f"id=\"s{datei}\"").replace("url(#s)", f"url(#s{datei})")}</g>')
    voll = aurora.svg(gd + wd + od, gb + ob + [inner(ringe["ring-hinten.svg"]), pl, inner(ringe["ring-vorne.svg"])] + monde_bild + wb)
    # Qt SVG kann weder clipPath noch Filter: Ringe und Standbild deshalb fertig gerechnet (rsvg) als Bild
    tmp = Path(tempfile.mkdtemp())
    aurora.png(voll, tmp / "bild.png", W, H)
    buf = io.BytesIO()
    Image.open(tmp / "bild.png").convert("RGB").save(buf, "JPEG", quality=92)
    bild = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}" '
            f'viewBox="0 0 {W} {H}">\n  <!-- Gibeon OS – Hintergrund „Jupiter“ (Standbild, aus tools/jupiter-wallpaper.py) -->\n'
            f'  <image x="0" y="0" width="{W}" height="{H}" xlink:href="data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}"/>\n</svg>\n')
    for name, text in ringe.items():
        aurora.png(text, tmp / name.replace(".svg", ".png"), W, H)
    for d in [SZENE / o / "szenen" / "jupiter" for o in ("wallpapers", "wallpapers-light")]:
        d.mkdir(parents=True, exist_ok=True)
        (d / "grund.svg").write_text(aurora.svg(gd, gb).replace("„Aurora“", "„Jupiter“"), encoding="utf-8")
        (d / "bild.svg").write_text(bild, encoding="utf-8")
        for name in ringe:
            (d / name).unlink(missing_ok=True)
            png_name = name.replace(".svg", ".png")
            (d / png_name).write_bytes((tmp / png_name).read_bytes())
        for datei, (hell, dunkel), *_ in MONDE:
            (d / datei).write_text(mond_svg(hell, dunkel), encoding="utf-8")
        Image.fromarray((tex * 255).astype(np.uint8)).save(d / "textur.png")
        Image.fromarray((planet * 255).astype(np.uint8)).save(d / "planet.png")
        (d / "ebenen.json").write_text(json.dumps(daten, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if vorschau:
        Path(vorschau).mkdir(parents=True, exist_ok=True)
        Image.open(tmp / "bild.png").resize((1920, 1080), Image.LANCZOS).save(Path(vorschau) / "jupiter.png")


if __name__ == "__main__":
    szene(sys.argv[sys.argv.index("--vorschau") + 1] if "--vorschau" in sys.argv else None)
    print("fertig")
