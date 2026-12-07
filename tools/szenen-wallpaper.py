"""Bewegte Hintergründe für Gibeon OS – im Stil von „Emerald Earth“ (je Graphit und Porzellan).

  python3 tools/szenen-wallpaper.py --creative     → in Gibeon OS einsetzen
  python3 tools/szenen-wallpaper.py <ordner>       → Vorschaubilder (bild-<szene>-<design>.svg)

Szenen:
  umlaufbahn  ein Raumschiff zieht seine Runden um die Erde (fliegt auch hinter ihr vorbei)
  nordlicht   Nachtseite der Erde mit wehendem Polarlicht, ein Satellit zieht vorbei
  mondbasis   Erdaufgang über dem Mond: Mondbasis mit blinkenden Lichtern, die Rakete startbereit
  welle       fließende Lichtwellen, Lichtpunkte funkeln – eingefärbt in der gewählten Akzentfarbe
              (blau, grün, orange, lila, grau). Seit Dez. 2026 der einzige mitgelieferte Hintergrund;
              die übrigen Szenen bleiben nur als Vorschau (Ordner-Ausgabe) im Generator.

Jede Szene ist ein Ordner mit Ebenen (SVG) und ebenen.json. Die Shell (Wallpaper.qml) bewegt die
Ebenen nach ihrer Art: fade (überblenden), bob (schweben), sway (wehen), orbit (Umlaufbahn),
line (gerade Bahn), blink (blinken), occluder (Planet vor dem Raumschiff, wenn es dahinter ist).
"""
import importlib.util
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("earth", ROOT / "tools" / "earth-wallpaper.py")
E = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(E)
W, H = E.W, E.H
PAL = E.PAL


def wrap(body, note, w=W, h=H):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
            f'  <!-- Gibeon OS 3 – {note} -->\n  {body}\n</svg>\n')


def erde(cx, cy, r, p, seed, cloud_seed=None, night=None, haze=True):
    """Erdscheibe wie bei „Emerald Earth“; cloud_seed: andere Wolken (für die Überblend-Ebene)."""
    cs = seed + 1 if cloud_seed is None else cloud_seed
    shade = ""
    if night:
        nx, ny, nr = night
        shade = (f'<radialGradient id="nacht{seed}{cs}" gradientUnits="userSpaceOnUse" cx="{nx}" cy="{ny}" r="{nr}">'
                 f'<stop offset="0" stop-color="{p["night"]}" stop-opacity="0.92"/>'
                 f'<stop offset="0.55" stop-color="{p["night"]}" stop-opacity="0.7"/>'
                 f'<stop offset="1" stop-color="{p["night"]}" stop-opacity="0"/></radialGradient>'
                 f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#nacht{seed}{cs})"/>'
                 + E.city_lights(cx, cy, r, seed + 2, night))
    out = [f'<circle cx="{cx}" cy="{cy}" r="{r * 1.28:.0f}" fill="url(#haze)"/>'] if haze else []
    out.append(f'''<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#erde)"/>
  <g clip-path="url(#disc)">
    {E.continents(cx, cy, r, seed)}
    {E.cloud_bands(cx, cy, r, cs)}
    {shade}
  </g>
  <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{p["glow"]}" stroke-opacity="0.6" stroke-width="8"/>
  <circle cx="{cx}" cy="{cy}" r="{r + 12}" fill="none" stroke="{p["glow"]}" stroke-opacity="0.2" stroke-width="18"/>''')
    return "\n  ".join(out)


def defs(p, design, extra=""):
    return f"<defs>{E.defs_common(p, design)}{extra}</defs>"


# ---- Raumschiff und Satellit (eigene kleine Bilder, zeigen nach rechts) -------------------------
SHIP_W, SHIP_H = 300, 140


def raumschiff(p, flame=1.0):
    light = p is PAL["porzellan"]
    edge = ' stroke="#1c2433" stroke-opacity="0.35" stroke-width="1.6"' if light else ""
    return wrap(f'''<path d="M42 60 L{42 - 40 * flame:.0f} 70 L42 80 Z" fill="{p["flame"]}" fill-opacity="0.9"/>
  <path d="M42 64 L{42 - 22 * flame:.0f} 70 L42 76 Z" fill="#fff4dc" fill-opacity="0.85"/>
  <rect x="38" y="54" width="16" height="32" rx="4" fill="{p["rocket_fin"]}"/>
  <path d="M76 50 L100 20 H126 L114 50 Z" fill="{p["rocket_fin"]}"/>
  <path d="M76 90 L100 120 H126 L114 90 Z" fill="{p["rocket_fin"]}"/>
  <path d="M52 50 H212 C250 50 278 60 292 70 C278 80 250 90 212 90 H52 Z" fill="{p["rocket_body"]}"{edge}/>
  <rect x="62" y="67" width="150" height="6" rx="3" fill="{p["rocket_fin"]}" fill-opacity="0.85"/>
  <path d="M226 58 C246 59 262 64 272 70 L226 70 Z" fill="{p["rocket_window"]}"/>
  <circle cx="150" cy="60" r="4" fill="{p["rocket_window"]}"/><circle cx="170" cy="60" r="4" fill="{p["rocket_window"]}"/>
  <circle cx="190" cy="60" r="4" fill="{p["rocket_window"]}"/>''', "Raumschiff", SHIP_W, SHIP_H)


SAT_W, SAT_H = 220, 90


def satellit(p):
    panel = "#3d6fe0" if p is PAL["porzellan"] else "#5b7fd6"
    grid = "".join(f'<path d="M{x} 30 V60" stroke="{p["rocket_window"]}" stroke-opacity="0.5" stroke-width="2"/>'
                   for x in (24, 44, 64, 156, 176, 196))
    return wrap(f'''<rect x="6" y="30" width="78" height="30" rx="3" fill="{panel}"/>
  <rect x="136" y="30" width="78" height="30" rx="3" fill="{panel}"/>
  {grid}
  <rect x="84" y="43" width="52" height="4" fill="{p["rocket_fin"]}"/>
  <rect x="92" y="24" width="36" height="42" rx="6" fill="{p["rocket_body"]}"/>
  <circle cx="110" cy="45" r="7" fill="{p["rocket_window"]}"/>
  <path d="M110 24 V8" stroke="{p["rocket_body"]}" stroke-width="3"/><circle cx="110" cy="7" r="4" fill="{p["flame"]}"/>''',
                "Satellit", SAT_W, SAT_H)


# ---- Szene 1: Umlaufbahn -------------------------------------------------------------------------
U = {"cx": 2380, "cy": 1180, "r": 640, "rx": 1120, "ry": 330, "tilt": -12, "seed": 31,
     "night": (2380 + 640 * 0.7, 1180 + 640 * 0.55, 640 * 1.05)}


def _orbit_pos(theta):
    a = math.radians(U["tilt"])
    x0, y0 = U["rx"] * math.cos(theta), U["ry"] * math.sin(theta)
    return U["cx"] + x0 * math.cos(a) - y0 * math.sin(a), U["cy"] + x0 * math.sin(a) + y0 * math.cos(a)


def umlaufbahn(design):
    p = PAL[design]
    cx, cy, r = U["cx"], U["cy"], U["r"]
    clip = f'<clipPath id="disc"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
    orbit = (f'<ellipse cx="{cx}" cy="{cy}" rx="{U["rx"]}" ry="{U["ry"]}" transform="rotate({U["tilt"]} {cx} {cy})" '
             f'fill="none" stroke="{p["orbit"]}" stroke-opacity="{p["orbit_op"] * 1.6:.3f}" stroke-width="3" stroke-dasharray="10 26"/>')
    grund = f'''{defs(p, design, clip)}
  <rect width="{W}" height="{H}" fill="url(#base)"/>
  <circle cx="420" cy="2260" r="1100" fill="{p["blob1"]}"/>
  <circle cx="-260" cy="-240" r="1700" fill="url(#sun)"/>
  <circle cx="820" cy="420" r="84" fill="{p["moon"]}"/>
  <circle cx="842" cy="440" r="84" fill="{p["moon_shade"]}" fill-opacity="{p["moon_shade_op"]}"/>
  {orbit}
  {erde(cx, cy, r, p, U["seed"], night=U["night"])}'''
    wolken = f'''{defs(p, design, clip)}
  {erde(cx, cy, r, p, U["seed"], cloud_seed=U["seed"] + 9, night=U["night"], haze=False)}'''
    vorne = f'''{defs(p, design, clip)}
  {erde(cx, cy, r, p, U["seed"], night=U["night"], haze=False)}'''
    star_avoid = (cx, cy, r * 1.3)
    speed = 1
    meta = {
        "size": [W, H], "duration": 70000, "starColor": p["star"],
        "stars": E.star_list(61, 110, star_avoid),
        "layers": [
            {"file": "grund.svg", "kind": "static"},
            {"file": "wolken.svg", "kind": "fade", "speed": 1, "ph": 0},
            {"file": "schiff.svg", "kind": "orbit", "w": SHIP_W, "h": SHIP_H, "scale": 1.0,
             "cx": cx, "cy": cy, "rx": U["rx"], "ry": U["ry"], "tilt": U["tilt"], "speed": speed, "ph": 0.08},
            {"file": "vorne.svg", "kind": "occluder", "speed": speed, "ph": 0.08},
        ],
    }
    sx, sy = _orbit_pos(2 * math.pi * 0.08)
    still = f'''{grund}
  <g transform="translate({sx - SHIP_W / 2:.0f} {sy - SHIP_H / 2:.0f}) rotate(-8 {SHIP_W / 2} {SHIP_H / 2})">{raumschiff(p).split(">", 1)[1].rsplit("</svg>", 1)[0]}</g>
  {E.stars(p, 61, n=110, avoid=star_avoid)}'''
    return {
        "grund.svg": wrap(grund, f"Umlaufbahn, Grund ({design})"),
        "wolken.svg": wrap(wolken, f"Umlaufbahn, Wolken ({design})"),
        "vorne.svg": wrap(vorne, f"Umlaufbahn, Erde vor dem Schiff ({design})"),
        "schiff.svg": raumschiff(p),
        "bild.svg": wrap(still, f"Umlaufbahn ({design})"),
        "ebenen.json": json.dumps(meta, indent=1) + "\n",
    }


# ---- Szene 2: Nordlicht --------------------------------------------------------------------------
N = {"cx": 1920, "cy": 3700, "r": 2400, "seed": 47}


def _aurora(design, seed, color_a, color_b, height, amp):
    """Polarlicht als weiche Bänder, die dem Erdrand folgen (unten hell, nach oben verblassend)."""
    rnd = random.Random(seed)
    cx, cy, r = N["cx"], N["cy"], N["r"]
    out = [f'''<defs><linearGradient id="pl{seed}" x1="0" y1="1" x2="0" y2="0">
      <stop offset="0" stop-color="{color_a}" stop-opacity="0"/>
      <stop offset="0.12" stop-color="{color_a}" stop-opacity="0.55"/>
      <stop offset="0.4" stop-color="{color_a}" stop-opacity="0.26"/>
      <stop offset="0.75" stop-color="{color_b}" stop-opacity="0.1"/>
      <stop offset="1" stop-color="{color_b}" stop-opacity="0"/></linearGradient></defs>''']

    def limb(xx):
        return cy - math.sqrt(max(0.0, r * r - (xx - cx) ** 2))

    for band in range(5):
        x0 = rnd.randint(-200, 1400) + band * 520
        w = rnd.randint(1300, 2000)
        h = height * rnd.uniform(0.7, 1.15)
        lift = rnd.uniform(40, 140)
        ph = rnd.uniform(0, 6.28)
        n = 40
        top, bot = [], []
        for i in range(n + 1):
            xx = x0 + w * i / n
            env = math.sin(math.pi * i / n) ** 0.8          # Band läuft an den Enden aus
            base = limb(xx) - lift
            hh = h * env * (0.75 + 0.25 * math.sin(xx / 210 + ph)) + amp * env * math.sin(xx / 520 + ph * 1.7)
            top.append((xx, base - max(0.0, hh)))
            bot.append((xx, base + 30 * env))
        d = "M" + " L".join(f"{a:.0f} {b:.0f}" for a, b in top) + " L" + " L".join(
            f"{a:.0f} {b:.0f}" for a, b in reversed(bot)) + " Z"
        out.append(f'<path d="{d}" fill="url(#pl{seed})"/>')
    return "\n  ".join(out)


def nordlicht(design):
    p = PAL[design]
    cx, cy, r = N["cx"], N["cy"], N["r"]
    green, cyan, violet = ("#3ee6a0", "#5cd6ff", "#9b7bff") if design == "graphit" else ("#18b47a", "#2b9bd6", "#7a5ae0")
    clip = f'<clipPath id="disc"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
    night = (cx, cy - r, r * 1.15)
    grund = f'''{defs(p, design, clip)}
  <rect width="{W}" height="{H}" fill="url(#base)"/>
  <circle cx="3900" cy="-200" r="1500" fill="url(#sun)"/>
  <circle cx="3120" cy="360" r="70" fill="{p["moon"]}"/>
  <circle cx="3098" cy="378" r="70" fill="{p["moon_shade"]}" fill-opacity="{p["moon_shade_op"]}"/>
  {erde(cx, cy, r, p, N["seed"], night=night)}'''
    licht1 = _aurora(design, 3, green, cyan, 620, 90)
    licht2 = _aurora(design, 8, green, violet, 760, 120)
    avoid = (cx, cy, r * 1.05)
    meta = {
        "size": [W, H], "duration": 40000, "starColor": p["star"], "stars": E.star_list(73, 140, avoid),
        "layers": [
            {"file": "grund.svg", "kind": "static"},
            {"file": "licht1.svg", "kind": "sway", "amp": 60, "speed": 1, "ph": 0, "min": 0.55, "max": 1.0},
            {"file": "licht2.svg", "kind": "sway", "amp": -80, "speed": 1, "ph": 0.5, "min": 0.15, "max": 0.85},
            {"file": "satellit.svg", "kind": "line", "w": SAT_W, "h": SAT_H, "scale": 0.8,
             "x0": -300, "y0": 1300, "x1": 4100, "y1": 300, "angle": -13, "speed": 1, "ph": 0.3},
        ],
    }
    still = f'''{grund}
  <g opacity="0.9">{licht1}</g>
  <g opacity="0.5">{licht2}</g>
  <g transform="translate(1500 760) rotate(-13) scale(0.8)">{satellit(p).split(">", 1)[1].rsplit("</svg>", 1)[0]}</g>
  {E.stars(p, 73, n=140, avoid=avoid)}'''
    return {
        "grund.svg": wrap(grund, f"Nordlicht, Grund ({design})"),
        "licht1.svg": wrap(licht1, f"Nordlicht, Vorhang 1 ({design})"),
        "licht2.svg": wrap(licht2, f"Nordlicht, Vorhang 2 ({design})"),
        "satellit.svg": satellit(p),
        "bild.svg": wrap(still, f"Nordlicht ({design})"),
        "ebenen.json": json.dumps(meta, indent=1) + "\n",
    }


# ---- Szene 3: Mondbasis --------------------------------------------------------------------------
M = {"earth": (2760, 760, 430), "seed": 53, "rocket": (1440, 1590, 0, 7.5)}


def _mond(design):
    rnd = random.Random(9)
    if design == "graphit":
        far, near, crater, rim = "#262b36", "#30364330", "#20252f", "#3a4150"
        near = "#2e3440"
    else:
        far, near, crater, rim = "#c4cbd9", "#b4bccb", "#a7afbf", "#d5dbe6"
    hills = (f'<path d="M0 1560 C 500 1480, 900 1540, 1400 1500 C 1900 1460, 2500 1560, 3000 1520 '
             f'C 3400 1490, 3700 1530, 3840 1510 V2160 H0 Z" fill="{far}"/>')
    ground = (f'<path d="M0 1760 C 600 1680, 1100 1720, 1700 1700 C 2300 1680, 2900 1760, 3840 1700 V2160 H0 Z" fill="{near}"/>')
    craters = []
    for _ in range(26):
        x, y = rnd.randint(80, 3760), rnd.randint(1790, 2120)
        rx = rnd.randint(40, 170)
        ry = rx * rnd.uniform(0.22, 0.32)
        craters.append(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry:.0f}" fill="{crater}"/>'
                       f'<ellipse cx="{x}" cy="{y - ry * 0.35:.0f}" rx="{rx}" ry="{ry * 0.6:.0f}" fill="none" stroke="{rim}" stroke-opacity="0.5" stroke-width="4"/>')
    return hills + "\n  " + ground + "\n  " + "\n  ".join(craters)


def _basis(p, design, lights_only=False):
    dome = "#dce6ff" if design == "graphit" else "#ffffff"
    dome_op = 0.16 if design == "graphit" else 0.75
    metal = p["rocket_fin"]
    lamp = "#ffcf7a"
    if lights_only:
        return "\n  ".join(f'<circle cx="{x}" cy="{y}" r="{rr}" fill="{lamp}"/>'
                           for x, y, rr in ((1960, 1610, 9), (2140, 1585, 9), (2320, 1612, 9), (1330, 1462, 11),
                                            (2650, 1650, 7), (2700, 1650, 7)))
    return f'''<path d="M1880 1700 A 220 150 0 0 1 2400 1700 Z" fill="{dome}" fill-opacity="{dome_op}" stroke="{metal}" stroke-opacity="0.6" stroke-width="5"/>
  <path d="M1960 1700 V1625 M2140 1700 V1585 M2320 1700 V1628" stroke="{metal}" stroke-opacity="0.35" stroke-width="4"/>
  <rect x="2560" y="1640" width="220" height="70" rx="20" fill="{p["rocket_body"]}" fill-opacity="{0.85 if design == "graphit" else 1}"/>
  <rect x="2590" y="1655" width="160" height="10" rx="5" fill="{metal}" fill-opacity="0.8"/>
  <path d="M2400 1690 H2560" stroke="{metal}" stroke-width="10" stroke-linecap="round"/>
  <!-- Startplatz -->
  <rect x="1270" y="1700" width="340" height="24" rx="8" fill="{metal}" fill-opacity="0.8"/>
  <path d="M1330 1470 V1700" stroke="{metal}" stroke-opacity="0.7" stroke-width="12"/>
  <path d="M1330 1520 H1395 M1330 1600 H1395" stroke="{metal}" stroke-opacity="0.7" stroke-width="7"/>
  <!-- Antenne -->
  <path d="M3200 1700 V1480" stroke="{metal}" stroke-width="8"/>
  <path d="M3130 1470 A 80 50 0 0 0 3270 1470 Z" fill="{p["rocket_body"]}" fill-opacity="0.9"/>'''


def mondbasis(design):
    p = PAL[design]
    ex, ey, er = M["earth"]
    clip = f'<clipPath id="disc"><circle cx="{ex}" cy="{ey}" r="{er}"/></clipPath>'
    night = (ex + er * 0.55, ey + er * 0.35, er * 1.15)
    grund = f'''{defs(p, design, clip)}
  <rect width="{W}" height="{H}" fill="url(#base)"/>
  <circle cx="-200" cy="-200" r="1500" fill="url(#sun)"/>
  {erde(ex, ey, er, p, M["seed"], night=night)}
  {_mond(design)}
  {_basis(p, design)}'''
    wolken = f'''{defs(p, design, clip)}
  {erde(ex, ey, er, p, M["seed"], cloud_seed=M["seed"] + 7, night=night, haze=False)}'''
    rx, ry, ang, sc = M["rocket"]
    keep = E.T
    E.T = 0.0
    rakete = E.rocket(rx, ry, ang, sc, p)
    E.T = keep
    lichter = _basis(p, design, lights_only=True)
    avoid = (ex, ey, er * 1.3)
    meta = {
        "size": [W, H], "duration": 30000, "starColor": p["star"],
        "stars": [s for s in E.star_list(91, 150, avoid) if s["y"] < 1450],
        "layers": [
            {"file": "grund.svg", "kind": "static"},
            {"file": "wolken.svg", "kind": "fade", "speed": 1, "ph": 0},
            {"file": "rakete.svg", "kind": "bob", "angle": 0, "amp": 22, "speed": 2, "ph": 0},
            {"file": "lichter.svg", "kind": "blink", "speed": 4, "ph": 0},
        ],
    }
    still = f'''{grund}
  {rakete}
  {lichter}
  {E.stars(p, 91, n=150, avoid=avoid).replace("<circle", "<circle")}'''
    return {
        "grund.svg": wrap(grund, f"Mondbasis, Grund ({design})"),
        "wolken.svg": wrap(wolken, f"Mondbasis, Wolken ({design})"),
        "rakete.svg": wrap(rakete, f"Mondbasis, Rakete ({design})"),
        "lichter.svg": wrap(lichter, f"Mondbasis, Lichter ({design})"),
        "bild.svg": wrap(still, f"Mondbasis ({design})"),
        "ebenen.json": json.dumps(meta, indent=1) + "\n",
    }


# ---- Welle: fließende Lichtbänder (eigene Gestaltung, angelehnt an ruhige Konsolen-Menüs) ------------
# Grund oben-links → Mitte → unten-rechts, Lichtfarbe der Bänder, Funkeln – je Design und Akzentfarbe
WELLE_FARBEN = {
    "graphit": {
        "blau": ("#0a1630", "#0d2e6e", "#1a56b8", "#bcd4ff", "#dce9ff"),
        "gruen": ("#061d1a", "#0b4539", "#157e68", "#b8f0e0", "#d8fff4"),
        "orange": ("#1f1008", "#55270d", "#ad521b", "#ffd2b0", "#ffe6d2"),
        "lila": ("#140b2a", "#321a68", "#6538c4", "#dacbff", "#ece4ff"),
        "grau": ("#0b0b0d", "#202024", "#46464c", "#d8d8dc", "#ececef"),
    },
    "porzellan": {
        "blau": ("#dce9fb", "#a7c6f1", "#6c9be0", "#ffffff", "#ffffff"),
        "gruen": ("#dcf4ed", "#a3dccb", "#5bb99c", "#ffffff", "#ffffff"),
        "orange": ("#fbeadf", "#f3c5a3", "#e0915c", "#ffffff", "#ffffff"),
        "lila": ("#ebe4fb", "#cab7f2", "#9a7ae3", "#ffffff", "#ffffff"),
        "grau": ("#ededf0", "#cfcfd5", "#a0a0a8", "#ffffff", "#ffffff"),
    },
}
AKZENTE = ("blau", "gruen", "orange", "lila", "grau")     # blau = grund.svg/bild.svg, sonst grund-<akzent>.svg …


WELLE_PUNKTE = 72        # Stützpunkte je Kurve (live in Wallpaper.qml genauso viele)


def _band(seed, y0, amp, waves, thick, lines, op, phase=0.0):
    """Ein Lichtband als Liste von Streifen (je obere und untere Kurve): zarte Füllung + feine Linien.
    Kurve: y = y0 + o + amp·a·sin(2π·wv·x/W + p + T1) + 0,35·amp·sin(2π·2,3·wv·x/W + 1,7·p + T2)
    – T1/T2 sind die Zeit (Wallpaper.qml lässt die Bänder damit wogen; im Standbild 0)."""
    rnd = random.Random(seed)
    out = [{"y0": y0, "amp": amp, "wv": waves, "o1": -thick / 2, "a1": 1.0, "p1": phase,
            "o2": thick / 2, "a2": 0.82, "p2": phase + 0.6, "op": round(op * 0.10, 3)}]
    for k in range(lines):
        f = k / max(1, lines - 1)
        off = -thick / 2 + thick * f
        a = 1.0 - 0.18 * f
        ph = round(phase + 0.6 * f + rnd.uniform(-0.05, 0.05), 3)
        w = 1.4 + 2.2 * (1 - abs(f - 0.5) * 2)
        out.append({"y0": y0, "amp": amp, "wv": waves, "o1": round(off - w / 2, 2), "a1": round(a, 3), "p1": ph,
                    "o2": round(off + w / 2, 2), "a2": round(a, 3), "p2": ph,
                    "op": round(op * (0.25 + 0.5 * (1 - abs(f - 0.5) * 2)), 3)})
    return out


def _wellen_streifen(variant):
    ph = 0.0 if variant == "a" else 1.9
    return (_band(11, 1180, 150, 1.15, 220, 9, 0.95, ph)
            + _band(23, 1330, 110, 0.9, 140, 6, 0.7, ph + 0.8)
            + _band(37, 1020, 90, 1.4, 90, 4, 0.45, ph + 2.1))


def _kurve(r, o, a, p):
    pts = []
    for i in range(WELLE_PUNKTE + 1):
        x = -200 + (W + 400) * i / WELLE_PUNKTE
        y = (r["y0"] + o + r["amp"] * a * math.sin(2 * math.pi * r["wv"] * x / W + p)
             + r["amp"] * 0.35 * math.sin(2 * math.pi * r["wv"] * 2.3 * x / W + 1.7 * p))
        pts.append((x, y))
    return pts


def _wellen_ebene(design, variant, akzent="blau"):
    """Bänder als Standbild (für Anmeldung, Sperre, Installer …). Ränder blenden über einen
    Farbverlauf aus – keine SVG-Maske (die zeichnet Qt nicht sauber: eckige Kästen)."""
    light = WELLE_FARBEN[design][akzent][3]
    grad = (f'<linearGradient id="rand{variant}" gradientUnits="userSpaceOnUse" x1="-200" y1="0" x2="{W + 200}" y2="0">'
            f'<stop offset="0" stop-color="{light}" stop-opacity="0"/><stop offset="0.12" stop-color="{light}"/>'
            f'<stop offset="0.88" stop-color="{light}"/><stop offset="1" stop-color="{light}" stop-opacity="0"/></linearGradient>')
    paths = []
    for r in _wellen_streifen(variant):
        top = _kurve(r, r["o1"], r["a1"], r["p1"])
        bot = _kurve(r, r["o2"], r["a2"], r["p2"])
        d = "M" + " L".join(f"{x:.0f} {y:.1f}" for x, y in top + list(reversed(bot))) + " Z"
        paths.append(f'<path d="{d}" fill="url(#rand{variant})" fill-opacity="{r["op"]}"/>')
    return f'<defs>{grad}</defs>\n  ' + "\n  ".join(paths)


def _welle_grund(c):
    return f'''<defs>
    <linearGradient id="tief" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{c[0]}"/><stop offset="0.55" stop-color="{c[1]}"/><stop offset="1" stop-color="{c[2]}"/>
    </linearGradient>
    <radialGradient id="schein" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="{c[3]}" stop-opacity="0.22"/><stop offset="1" stop-color="{c[3]}" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="{W}" height="{H}" fill="url(#tief)"/>
  <ellipse cx="{W * 0.62:.0f}" cy="{H * 0.6:.0f}" rx="{W * 0.55:.0f}" ry="{H * 0.42:.0f}" fill="url(#schein)"/>'''


def _datei(name, akzent):
    return name if akzent == "blau" else name.replace(".svg", f"-{akzent}.svg")


def welle_daten(design):
    """ebenen.json der Welle (ohne Dateien) – auch für den Anmeldebildschirm."""
    farben = WELLE_FARBEN[design]
    c = farben["blau"]
    rnd = random.Random(7)
    # Lichtpunkte: kleine, weich funkelnde Punkte vor allem rund um die Bänder
    stars = []
    for _ in range(110):
        x = rnd.uniform(60, W - 60)
        y = rnd.gauss(H * 0.58, H * 0.2)
        if not 40 < y < H - 40:
            continue
        stars.append({"x": round(x), "y": round(y), "r": rnd.choice((2, 2.5, 3, 4)),
                      "o": round(rnd.uniform(0.25, 0.7), 2), "s": rnd.choice((1, 2)), "p": round(rnd.random(), 3)})
    return {
        "size": [W, H], "duration": 40000, "starColor": c[4], "stars": stars,
        # Je Akzentfarbe eigener Grund, eigenes Standbild und eigene Lichtfarbe (Shell und Anmeldung wählen aus)
        "accents": {a: {"grund": _datei("grund.svg", a), "bild": _datei("bild.svg", a), "ground": list(f[:3]),
                        "color": f[3], "starColor": f[4]} for a, f in farben.items()},
        "layers": [
            {"file": "grund.svg", "kind": "static"},
            # Lichtbänder werden live gezeichnet und wogen (Wallpaper.qml, Art „waves“)
            {"kind": "waves", "color": c[3], "points": WELLE_PUNKTE, "dir": 1, "k2": 2, "breath": 0.12,
             "speed": 1, "ph": 0, "min": 0.7, "max": 1, "ribbons": _wellen_streifen("a")},
            {"kind": "waves", "color": c[3], "points": WELLE_PUNKTE, "dir": -1, "k2": 1, "breath": 0.18,
             "speed": 1, "ph": 0.5, "min": 0.2, "max": 0.75, "ribbons": _wellen_streifen("b")},
        ],
    }


def welle_bild(design, akzent="blau"):
    c = WELLE_FARBEN[design][akzent]
    return wrap(f"{_welle_grund(c)}\n  {_wellen_ebene(design, 'a', akzent)}", f"Welle ({design}, {akzent})")


def welle(design):
    files = {"ebenen.json": json.dumps(welle_daten(design), indent=1) + "\n"}
    for akzent, c in WELLE_FARBEN[design].items():
        files[_datei("grund.svg", akzent)] = wrap(_welle_grund(c), f"Welle, Grund ({design}, {akzent})")
        files[_datei("bild.svg", akzent)] = welle_bild(design, akzent)
    return files


SZENEN = {"umlaufbahn": umlaufbahn, "nordlicht": nordlicht, "mondbasis": mondbasis, "welle": welle}
MITGELIEFERT = ("welle",)   # nur „Welle“ kommt ins System (Dez. 2026); die anderen nur als Vorschau
STANDARD = "welle"   # Standard-Hintergrund seit Gibeon OS 4 „Mellow Mars“

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "--creative":
    qml = ROOT / "shell/creative_shell/qml/Creative"
    for design, base in (("graphit", qml / "wallpapers"), ("porzellan", qml / "wallpapers-light")):
        for name in MITGELIEFERT:
            folder = base / "szenen" / name
            folder.mkdir(parents=True, exist_ok=True)
            for old in folder.iterdir():          # alte Dateien (z. B. rakete.svg) entfernen
                old.unlink()
            for fname, text in SZENEN[name](design).items():
                (folder / fname).write_text(text, encoding="utf-8")
            print("geschrieben:", folder.relative_to(ROOT))
    # Gibeon OS 4 „Mellow Mars“: „Welle“ ist der Standard – als Standbild auf Schreibtisch (ohne
    # Bewegung), Anmelde- und Sperrbildschirm, Installer und Startseite des Browsers
    welle = {d: SZENEN[STANDARD](d)["bild.svg"] for d in ("graphit", "porzellan")}
    for path, design in ((qml / "wallpapers/graphit.svg", "graphit"), (qml / "wallpapers-light/porzellan.svg", "porzellan"),
                         (ROOT / "browser/startpage/graphit.svg", "graphit"), (ROOT / "browser/startpage/porzellan.svg", "porzellan"),
                         (ROOT / "login/creative/background.svg", "graphit"), (ROOT / "login/creative/background-light.svg", "porzellan"),
                         (ROOT / "shell/lockscreen/graphit.svg", "graphit")):
        path.write_text(welle[design], encoding="utf-8")
        print("geschrieben:", path.relative_to(ROOT))
    # Anmeldebildschirm: bewegte Welle in der Akzentfarbe (Daten für beide Designs)
    login = ROOT / "login/creative/welle.json"
    login.write_text(json.dumps({d: welle_daten(d) for d in ("graphit", "porzellan")}, separators=(",", ":")) + "\n",
                     encoding="utf-8")
    print("geschrieben:", login.relative_to(ROOT))
    for design in ("graphit", "porzellan"):
        folder = ROOT / "login/creative/welle" / design
        folder.mkdir(parents=True, exist_ok=True)
        for akzent, c in WELLE_FARBEN[design].items():
            (folder / _datei("grund.svg", akzent)).write_text(wrap(_welle_grund(c), f"Welle, Grund ({design}, {akzent})"),
                                                              encoding="utf-8")
        print("geschrieben:", folder.relative_to(ROOT))
    sys.exit(0)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "--iso":
    # Bilder der Installations-ISO (GRUB-Startmenü, Anaconda) aus „Welle“ – braucht rsvg-convert
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        svg = Path(tmp) / "welle.svg"
        svg.write_text(SZENEN[STANDARD]("graphit")["bild.svg"], encoding="utf-8")
        for out, w, h in ((ROOT / "image/netinstall/grub-theme/background.png", 1920, 1080),
                          (ROOT / "image/netinstall/installer/pixmaps/creative-wallpaper.png", 1920, 1200)):
            big = Path(tmp) / "gross.png"
            scale = max(w / 3840, h / 2160)
            subprocess.run(["rsvg-convert", "-w", str(round(3840 * scale)), "-h", str(round(2160 * scale)),
                            str(svg), "-o", str(big)], check=True)
            from PIL import Image
            im = Image.open(big).convert("RGB")
            x, y = (im.width - w) // 2, (im.height - h) // 2
            im.crop((x, y, x + w, y + h)).save(out, optimize=True)
            print("geschrieben:", out.relative_to(ROOT))
    sys.exit(0)

if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in SZENEN.items():
        for design in PAL:
            files = fn(design)
            (out / f"bild-{name}-{design}.svg").write_text(files["bild.svg"], encoding="utf-8")
            print(out / f"bild-{name}-{design}.svg")
    for design in ("graphit", "porzellan"):
        for akzent in AKZENTE:
            (out / f"bild-welle-{design}-{akzent}.svg").write_text(welle_bild(design, akzent), encoding="utf-8")
            print(out / f"bild-welle-{design}-{akzent}.svg")
