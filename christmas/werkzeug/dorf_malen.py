"""Verschneites Weihnachtsdorf bei Nacht – gemalt für drei Monitore (5760 × 1080).

python3 dorf_malen.py ausgabe.png [breite höhe]
Ebenen: Himmel mit Mond und Sternen, Berge im Dunst, Wald, Fachwerkhäuser mit Schneedächern,
Kirche mit Zwiebelturm, Christbaum auf dem Dorfplatz, Laternen, Vordergrund mit Tannen.
Lichter werden in eine eigene Leuchtmaske gemalt und danach weich überstrahlt.
"""
import math
import random
import sys

import cairocffi as cairo
import cv2
import numpy as np

AUS = sys.argv[1] if len(sys.argv) > 1 else "dorf.png"
W = int(sys.argv[2]) if len(sys.argv) > 2 else 5760
H = int(sys.argv[3]) if len(sys.argv) > 3 else 1080
S = H / 1080.0
rnd = random.Random(24)


def hexrgb(h, a=1.0):
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


def neu():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    return surf, cairo.Context(surf)


def als_np(surf):
    a = np.frombuffer(surf.get_data(), np.uint8).reshape(H, W, 4).astype(np.float32) / 255.0
    return a[:, :, [2, 1, 0]], a[:, :, 3:4]          # vormultipliziertes RGB, Alpha


def drauf(bild, surf):
    rgb, a = als_np(surf)
    return bild * (1 - a) + rgb


def weich(img, sigma):
    k = int(sigma * 3) | 1
    return cv2.GaussianBlur(img, (k, k), sigma)


def rauschen(w, h, zelle, seed):
    r = np.random.default_rng(seed).random((max(2, h // zelle), max(2, w // zelle))).astype(np.float32)
    return cv2.resize(r, (w, h), interpolation=cv2.INTER_CUBIC)


# ---------------------------------------------------------------- Himmel
y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
oben, mitte, unten = np.array(hexrgb("#050a22")[:3]), np.array(hexrgb("#152153")[:3]), np.array(hexrgb("#41508a")[:3])
t1 = np.clip(y / 0.55, 0, 1)
t2 = np.clip((y - 0.55) / 0.25, 0, 1)
himmel = (oben * (1 - t1) + mitte * t1) * (1 - t2) + unten * t2
bild = np.broadcast_to(himmel[:, None, :] if himmel.ndim == 2 else himmel, (H, 1, 3)).repeat(W, 1).astype(np.float32).copy()
# warmer Schein über dem Dorf
xx = np.linspace(0, 1, W, dtype=np.float32)[None, :]
schein = np.exp(-((xx - 0.5) / 0.28) ** 2) * np.exp(-((y - 0.72) / 0.12) ** 2)
bild += schein[:, :, None] * np.array([0.16, 0.10, 0.08], np.float32)
# Wolkenschleier
wolke = rauschen(W, H, int(90 * S), 3) * rauschen(W, H, int(30 * S), 4)
wolke = np.clip((wolke - 0.35) * 2.2, 0, 1) * np.clip(1 - y / 0.6, 0, 1) * 0.16
bild = bild * (1 - wolke[:, :, None]) + wolke[:, :, None] * np.array([0.45, 0.5, 0.7], np.float32)

leucht = np.zeros((H, W, 3), np.float32)             # Leuchtmaske (wird überstrahlt)

surf, c = neu()
for _ in range(int(900 * W / 5760)):
    sx, sy = rnd.random() * W, (rnd.random() ** 1.6) * H * 0.6
    g = rnd.random()
    c.set_source_rgba(1, 0.97, 0.9, 0.35 + 0.6 * g)
    c.arc(sx, sy, (0.6 + 1.6 * g ** 3) * S, 0, 2 * math.pi)
    c.fill()
mond = (W * 0.855, 175 * S, 62 * S)
c.set_source_rgba(*hexrgb("#fff3d6"))
c.arc(*mond, 0, 2 * math.pi)
c.fill()
for dx, dy, r in ((-18, -10, 14), (14, 18, 10), (20, -22, 7), (-8, 26, 6)):
    c.set_source_rgba(0.85, 0.8, 0.7, 0.35)
    c.arc(mond[0] + dx * S, mond[1] + dy * S, r * S, 0, 2 * math.pi)
    c.fill()
bild = drauf(bild, surf)
cv2.circle(leucht, (int(mond[0]), int(mond[1])), int(mond[2] * 1.1), (0.55, 0.5, 0.42), -1)


# ---------------------------------------------------------------- Berge, Wald, Dunst
def kamm(basis, hoch, wellen, seed):
    """Fraktaler Bergkamm (mehrere Oktaven Rauschen) – wirkt wie eine echte Silhouette."""
    rng = np.random.default_rng(seed)
    xs = np.arange(0, W + 4, 4)
    ys = np.zeros(len(xs), np.float32)
    amp, zellen = 1.0, 3
    for _ in range(wellen + 3):
        pkt = rng.random(zellen + 2).astype(np.float32)
        ys += amp * np.interp(np.linspace(0, zellen, len(xs)), np.arange(zellen + 2), pkt)
        amp *= 0.5
        zellen *= 2
    ys = (ys - ys.min()) / max(1e-6, ys.max() - ys.min())
    return xs, basis - ys * hoch


def flaeche(xs, ys, farbe_oben, farbe_unten, bis):
    surf, c = neu()
    c.move_to(0, H)
    for x, yy in zip(xs, ys):
        c.line_to(x, yy)
    c.line_to(W, H)
    c.close_path()
    g = cairo.LinearGradient(0, min(ys), 0, bis)
    g.add_color_stop_rgba(0, *farbe_oben)
    g.add_color_stop_rgba(1, *farbe_unten)
    c.set_source(g)
    c.fill()
    return surf


def dunst(von, bis, staerke, farbe=(0.55, 0.62, 0.85)):
    global bild
    yy = np.linspace(0, 1, H, dtype=np.float32)
    m = np.clip((yy * H - von) / max(1, bis - von), 0, 1)
    m = np.sin(m * math.pi) * staerke
    bild = bild * (1 - m[:, None, None]) + m[:, None, None] * np.array(farbe, np.float32)


xs, ys = kamm(600 * S, 300 * S, 5, 11)
bild = drauf(bild, flaeche(xs, ys, hexrgb("#6d7cb0"), hexrgb("#33406e"), 700 * S))
# Mondlicht auf dem Kamm: hellere Grate, weiche Schatten in den Mulden
licht = np.zeros((H, W), np.float32)
for x0, y0 in zip(xs, ys):
    licht[int(max(0, y0)):int(min(H, y0 + 26 * S)), int(x0):int(x0) + 4] = 1
licht = weich(licht, 6 * S)
mulden = (rauschen(W, H, int(60 * S), 23) - 0.5) * 0.18
unter = np.zeros((H, W), np.float32)
for x0, y0 in zip(xs, ys):
    unter[int(max(0, y0)):int(min(H, 720 * S)), int(x0):int(x0) + 4] = 1
bild += (licht * 0.16 + unter * mulden)[:, :, None] * np.array([0.8, 0.86, 1.0], np.float32)
dunst(430 * S, 760 * S, 0.30, (0.42, 0.5, 0.78))
xs, ys = kamm(680 * S, 150 * S, 6, 12)
bild = drauf(bild, flaeche(xs, ys, hexrgb("#8392c4"), hexrgb("#4a5888"), 760 * S))


def tanne(c, x, boden, hoehe, farbe, schnee=0.0, stufen=5):
    """Tanne mit gezackten Astetagen und Schneeklumpen auf jeder Etage."""
    r = random.Random(int(x * 7 + hoehe))
    breite = hoehe * 0.46
    for i in range(stufen):
        t = (i + 1) / stufen
        spitze = boden - hoehe + hoehe * (i / stufen) * 0.78
        unten_y = spitze + hoehe * (0.30 + 0.12 * t)
        b = breite * (0.25 + 0.75 * t) * 0.5
        zacken = 5 + i
        c.move_to(x, spitze)
        for z in range(zacken + 1):
            f = z / zacken
            c.line_to(x + b * f, spitze + (unten_y - spitze) * f + (r.uniform(-3, 3) * S if z < zacken else 0))
            if z < zacken:
                c.line_to(x + b * (f + 0.5 / zacken) * 0.86, spitze + (unten_y - spitze) * (f + 0.5 / zacken) - 3 * S)
        for z in range(zacken, -1, -1):
            f = z / zacken
            c.line_to(x - b * f, spitze + (unten_y - spitze) * f + (r.uniform(-3, 3) * S if z < zacken else 0))
            if z > 0:
                c.line_to(x - b * (f - 0.5 / zacken) * 0.86, spitze + (unten_y - spitze) * (f - 0.5 / zacken) - 3 * S)
        c.close_path()
        c.set_source_rgba(*farbe)
        c.fill()
        if schnee:
            c.set_source_rgba(0.82, 0.87, 0.98, schnee)
            for z in range(zacken):
                f = (z + 0.5) / zacken
                for sgn in (-1, 1):
                    if r.random() < 0.7:
                        cx_ = x + sgn * b * f * 0.9
                        cy_ = spitze + (unten_y - spitze) * f - 2 * S
                        c.save()
                        c.translate(cx_, cy_)
                        c.scale(max(2.0, b / zacken * 0.9), max(1.2, 2.4 * S))
                        c.arc(0, 0, 1, math.pi, 2 * math.pi)
                        c.restore()
                        c.fill()
    c.set_source_rgba(0.86, 0.9, 1, schnee * 0.9)
    c.move_to(x, boden - hoehe)
    c.line_to(x + breite * 0.08, boden - hoehe * 0.9)
    c.line_to(x - breite * 0.08, boden - hoehe * 0.9)
    c.fill()


# Wald dicht an den Hängen (vorne größer, hinten im Dunst) – in Flecken mit Lichtungen
WALD = np.clip((rauschen(W, H, int(140 * S), 31) - 0.42) * 3.2, 0, 1) ** 1.3
for lage in range(3):
    surf, c = neu()
    for x in np.arange(-20, W + 20, (7 - lage) * S):
        i = min(len(xs) - 1, max(0, int(x / 4)))
        boden = ys[i] + rnd.uniform(0, 70 + lage * 25) * S + lage * 22 * S
        dichte = WALD[min(H - 1, max(0, int(boden))), min(W - 1, max(0, int(x)))]
        if rnd.random() < dichte:
            tanne(c, x, boden, rnd.uniform(18, 34) * S * (1 + lage * 0.35), hexrgb(["#26325c", "#202b50", "#1a2444"][lage]), 0.28, 4)
    bild = drauf(bild, surf)
    dunst(560 * S, 860 * S, 0.12, (0.45, 0.52, 0.8))
# verschneite Senke vor dem Dorf
xs2, ys2 = kamm(800 * S, 36 * S, 3, 13)
bild = drauf(bild, flaeche(xs2, ys2, hexrgb("#8f9dcc"), hexrgb("#6a77a8"), 900 * S))


# ---------------------------------------------------------------- Häuser
WAENDE = ["#e8dcc6", "#e2d2b8", "#ead8c8", "#d9cdb8", "#efe2cf", "#dccbb4"]
BALKEN = ["#4a2e22", "#5a3826", "#3d2a22"]
ZIEGEL = ["#6b2f2a", "#5a2f2c", "#4a3a3a", "#704030"]


def fenster(c, lm, x, y, w, h, an=True, T=None):
    T = S if T is None else T
    c.set_source_rgba(*hexrgb("#3a2418"))
    c.rectangle(x - 2.5 * T, y - 2.5 * T, w + 5 * T, h + 5 * T)
    c.fill()
    if an:
        g = cairo.RadialGradient(x + w / 2, y + h / 2, 1, x + w / 2, y + h / 2, max(w, h) * 0.8)
        g.add_color_stop_rgba(0, *hexrgb("#ffe7a8"))
        g.add_color_stop_rgba(1, *hexrgb("#f29a3c"))
        c.set_source(g)
    else:
        c.set_source_rgba(*hexrgb("#2b3150"))
    c.rectangle(x, y, w, h)
    c.fill()
    c.set_source_rgba(*hexrgb("#3a2418"))
    c.set_line_width(2.2 * T)
    c.move_to(x + w / 2, y)
    c.line_to(x + w / 2, y + h)
    c.move_to(x, y + h * 0.45)
    c.line_to(x + w, y + h * 0.45)
    c.stroke()
    c.set_source_rgba(0.95, 0.97, 1, 1)                # Schnee auf dem Sims
    c.rectangle(x - 4 * T, y + h + 1.5 * T, w + 8 * T, 3.5 * T)
    c.fill()
    if an:
        cv2.rectangle(lm, (int(x), int(y)), (int(x + w), int(y + h)), (1.0, 0.72, 0.38), -1)


def haus(c, lm, x, boden, w, h, rh, tiefe, seite, k, m=1.0):
    T = S * m
    r = random.Random(k)
    wand, balken, ziegel = hexrgb(r.choice(WAENDE)), hexrgb(r.choice(BALKEN)), hexrgb(r.choice(ZIEGEL))
    wand = (wand[0] * 0.52, wand[1] * 0.52, wand[2] * 0.66, 1)
    dx, dy = tiefe * seite, -tiefe * 0.38
    first = (x + w / 2, boden - h - rh)
    links, rechts = (x, boden - h), (x + w, boden - h)
    # Seitenwand und Dach in die Tiefe
    kante = rechts if seite > 0 else links
    unten = (x + w, boden) if seite > 0 else (x, boden)
    c.move_to(*unten)
    c.line_to(*kante)
    c.line_to(kante[0] + dx, kante[1] + dy)
    c.line_to(unten[0] + dx, unten[1] + dy)
    c.close_path()
    c.set_source_rgba(wand[0] * 0.62, wand[1] * 0.64, wand[2] * 0.78, 1)
    c.fill()
    for i in range(1, 3):                                # Fenster an der Seite
        fx = kante[0] + dx * (i / 3) - 7 * T
        fy = kante[1] + dy * (i / 3) + h * 0.35
        if r.random() < 0.7:
            fenster(c, lm, fx, fy, 13 * T, 18 * T, r.random() < 0.8, T=T)
    c.move_to(*first)
    c.line_to(*kante)
    c.line_to(kante[0] + dx, kante[1] + dy)
    c.line_to(first[0] + dx, first[1] + dy)
    c.close_path()
    c.set_source_rgba(*hexrgb("#b9c4e8"))                # Schnee auf der Dachfläche
    c.fill_preserve()
    g = cairo.LinearGradient(first[0], first[1], kante[0], kante[1])
    g.add_color_stop_rgba(0, 1, 1, 1, 0)
    g.add_color_stop_rgba(1, 0.55, 0.62, 0.85, 0.35)
    c.set_source(g)
    c.fill()
    # Kamin mit Rauch
    if r.random() < 0.75:
        kx = first[0] + dx * 0.6 + (kante[0] - first[0]) * 0.45
        ky = first[1] + dy * 0.6 + (kante[1] - first[1]) * 0.45
        c.set_source_rgba(*hexrgb("#6a4438"))
        c.rectangle(kx - 6 * T, ky - 26 * T, 12 * T, 30 * T)
        c.fill()
        c.set_source_rgba(0.95, 0.97, 1, 1)
        c.rectangle(kx - 8 * T, ky - 30 * T, 16 * T, 6 * T)
        c.fill()
        RAUCH.append((kx, ky - 30 * T))
    # Giebelwand
    c.move_to(x, boden)
    c.line_to(*links)
    c.line_to(*first)
    c.line_to(*rechts)
    c.line_to(x + w, boden)
    c.close_path()
    c.set_source_rgba(*wand)
    c.fill()
    # Fachwerk
    c.set_source_rgba(*balken)
    c.set_line_width(3.2 * T)
    c.rectangle(x, boden - h, w, h)
    for yy in (boden - h * 0.5,):
        c.move_to(x, yy)
        c.line_to(x + w, yy)
    felder = 3 if w > 80 * T else 2
    for i in range(1, felder):
        c.move_to(x + w * i / felder, boden - h)
        c.line_to(x + w * i / felder, boden)
    c.move_to(x + w * 0.25, boden - h)
    c.line_to(first[0], first[1] + rh * 0.25)
    c.line_to(x + w * 0.75, boden - h)
    c.move_to(x + w * 0.18, boden - h)
    c.line_to(x + w * 0.5, boden - h - rh * 0.45)
    c.line_to(x + w * 0.82, boden - h)
    c.stroke()
    # Fenster in der Giebelwand
    fw, fh = min(16 * T, w / (felder * 2.2)), 20 * T
    for i in range(felder):
        mx = x + w * (i + 0.5) / felder
        for reihe in (0, 1):
            fy = boden - h * (0.5 if reihe == 0 else 1.0) + h * 0.12
            if reihe == 0 and i == felder // 2 and felder > 2:
                continue
            fenster(c, lm, mx - fw / 2, fy, fw, fh, r.random() < 0.85, T=T)
    fenster(c, lm, first[0] - 6 * T, first[1] + rh * 0.42, 12 * T, 14 * T, r.random() < 0.6, T=T)
    # Tür mit Kranz
    tx = x + w * (0.5 if felder > 2 else r.choice((0.28, 0.72)))
    c.set_source_rgba(*hexrgb("#3b2219"))
    c.rectangle(tx - 9 * T, boden - 30 * T, 18 * T, 30 * T)
    c.fill()
    c.set_source_rgba(*hexrgb("#1f5a36"))
    c.set_line_width(3.5 * T)
    c.arc(tx, boden - 21 * T, 5 * T, 0, 2 * math.pi)
    c.stroke()
    c.set_source_rgba(*hexrgb("#c3282d"))
    c.arc(tx, boden - 15 * T, 2.2 * T, 0, 2 * math.pi)
    c.fill()
    cv2.circle(lm, (int(tx), int(boden - 33 * T)), int(3 * T), (1.0, 0.75, 0.4), -1)
    # dicke Schneekappe auf den Giebelkanten mit Überhang
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_source_rgba(*hexrgb("#d6def6"))
    c.set_line_width(9 * T)
    c.move_to(links[0] - 8 * T, links[1] + 3 * T)
    c.line_to(*first)
    c.line_to(rechts[0] + 8 * T, rechts[1] + 3 * T)
    c.stroke()
    c.set_source_rgba(0.62, 0.68, 0.9, 0.55)
    c.set_line_width(2 * T)
    c.move_to(links[0] - 8 * T, links[1] + 7 * T)
    c.line_to(first[0], first[1] + 5 * T)
    c.line_to(rechts[0] + 8 * T, rechts[1] + 7 * T)
    c.stroke()
    for i in range(int(w / (7 * T))):                   # Eiszapfen
        ex = links[0] + (i + 0.5) * 7 * T
        if r.random() < 0.55:
            c.move_to(ex - 1.5 * T, boden - h + 2 * T)
            c.line_to(ex + 1.5 * T, boden - h + 2 * T)
            c.line_to(ex, boden - h + r.uniform(5, 13) * T)
            c.set_source_rgba(0.85, 0.92, 1, 0.8)
            c.fill()
    LICHTPFUETZEN.append((x + w / 2, boden + 6 * T, w * 0.7))


RAUCH, LICHTPFUETZEN = [], []
mitte = W / 2
kirche_x = mitte + 40 * S

# hintere Häuserreihen: ganz hinten klein im Dunst, davor mittelgroß, dazwischen Tannen
for reihe, (sk_lo, sk_hi, b_lo, b_hi, abst, dunst_st) in enumerate(((0.42, 0.52, 786, 800, (10, 60), 0.18), (0.62, 0.74, 838, 856, (20, 110), 0.10))):
    surf, c = neu()
    lm_r = np.zeros_like(leucht)
    x = -40 * S + reihe * 50 * S
    while x < W:
        if abs(x - kirche_x - 150 * S) < (300 if reihe else 260) * S:
            x += 40 * S
            continue
        sk = rnd.uniform(sk_lo, sk_hi)
        w = rnd.uniform(100, 150) * S * sk
        boden = rnd.uniform(b_lo, b_hi) * S
        if rnd.random() < 0.35:
            tanne(c, x - rnd.uniform(8, 20) * S, boden + 4 * S, rnd.uniform(60, 110) * S * sk, hexrgb("#1b2a45"), 0.6, 6)
        haus(c, lm_r, x, boden, w, rnd.uniform(80, 100) * S * sk, rnd.uniform(62, 84) * S * sk,
             rnd.uniform(36, 56) * S * sk, 1 if x < mitte else -1, int(x) + reihe * 991, sk)
        x += w + rnd.uniform(*abst) * S * sk * 2
    bild = drauf(bild, surf)
    leucht += lm_r * (0.55 if reihe == 0 else 0.8)
    dunst(700 * S, 900 * S, dunst_st, (0.45, 0.52, 0.8))

# Kirche mit Zwiebelturm
surf, c = neu()
kb, kx = 842 * S, kirche_x
c.set_source_rgba(*hexrgb("#8a8496"))
c.rectangle(kx - 30 * S, kb - 320 * S, 60 * S, 320 * S)          # Turm
c.fill()
c.set_source_rgba(*hexrgb("#6a667c"))
c.rectangle(kx + 30 * S, kb - 320 * S, 14 * S, 320 * S)
c.fill()
# Zwiebelhaube
by = kb - 320 * S
c.move_to(kx - 34 * S, by)
c.curve_to(kx - 46 * S, by - 30 * S, kx - 10 * S, by - 40 * S, kx - 30 * S, by - 62 * S)
c.curve_to(kx - 44 * S, by - 80 * S, kx - 6 * S, by - 96 * S, kx, by - 120 * S)
c.curve_to(kx + 6 * S, by - 96 * S, kx + 44 * S, by - 80 * S, kx + 30 * S, by - 62 * S)
c.curve_to(kx + 10 * S, by - 40 * S, kx + 46 * S, by - 30 * S, kx + 34 * S, by)
c.close_path()
c.set_source_rgba(*hexrgb("#3d5c52"))
c.fill()
c.set_source_rgba(0.95, 0.97, 1, 0.95)
c.move_to(kx - 30 * S, by - 62 * S)
c.curve_to(kx - 22 * S, by - 70 * S, kx + 22 * S, by - 70 * S, kx + 30 * S, by - 62 * S)
c.curve_to(kx + 14 * S, by - 60 * S, kx - 14 * S, by - 60 * S, kx - 30 * S, by - 62 * S)
c.fill()
c.move_to(kx - 34 * S, by)
c.curve_to(kx - 20 * S, by - 14 * S, kx + 20 * S, by - 14 * S, kx + 34 * S, by)
c.close_path()
c.fill()
c.set_source_rgba(*hexrgb("#e2b85a"))
c.set_line_width(3 * S)
c.move_to(kx, by - 120 * S)
c.line_to(kx, by - 150 * S)
c.move_to(kx - 9 * S, by - 140 * S)
c.line_to(kx + 9 * S, by - 140 * S)
c.stroke()
# Uhr und Schallfenster
c.set_source_rgba(*hexrgb("#fff1cf"))
c.arc(kx, kb - 268 * S, 15 * S, 0, 2 * math.pi)
c.fill()
c.set_source_rgba(*hexrgb("#3a2a20"))
c.set_line_width(2 * S)
c.move_to(kx, kb - 268 * S)
c.line_to(kx, kb - 279 * S)
c.move_to(kx, kb - 268 * S)
c.line_to(kx + 8 * S, kb - 268 * S)
c.stroke()
cv2.circle(leucht, (int(kx), int(kb - 268 * S)), int(15 * S), (0.9, 0.8, 0.55), -1)
for fy in (kb - 215 * S, kb - 150 * S):
    fenster(c, leucht, kx - 8 * S, fy, 16 * S, 28 * S, True)
# Kirchenschiff
c.set_source_rgba(*hexrgb("#857f92"))
c.rectangle(kx + 44 * S, kb - 150 * S, 300 * S, 150 * S)
c.fill()
c.move_to(kx + 30 * S, kb - 150 * S)
c.line_to(kx + 360 * S, kb - 150 * S)
c.line_to(kx + 330 * S, kb - 222 * S)
c.line_to(kx + 44 * S, kb - 222 * S)
c.close_path()
c.set_source_rgba(*hexrgb("#c3cdee"))
c.fill()
c.set_source_rgba(0.6, 0.66, 0.88, 0.5)
c.rectangle(kx + 30 * S, kb - 154 * S, 330 * S, 4 * S)
c.fill()
for i in range(5):
    fx = kx + 74 * S + i * 56 * S
    c.set_source_rgba(*hexrgb("#3a2418"))
    c.move_to(fx - 2 * S, kb - 40 * S)
    c.line_to(fx - 2 * S, kb - 108 * S)
    c.arc(fx + 11 * S, kb - 108 * S, 13 * S, math.pi, 0)
    c.line_to(fx + 24 * S, kb - 40 * S)
    c.close_path()
    c.fill()
    g = cairo.LinearGradient(0, kb - 120 * S, 0, kb - 40 * S)
    g.add_color_stop_rgba(0, *hexrgb("#ffe6a6"))
    g.add_color_stop_rgba(1, *hexrgb("#f08a38"))
    c.set_source(g)
    c.move_to(fx + 1 * S, kb - 43 * S)
    c.line_to(fx + 1 * S, kb - 108 * S)
    c.arc(fx + 11 * S, kb - 108 * S, 10 * S, math.pi, 0)
    c.line_to(fx + 21 * S, kb - 43 * S)
    c.close_path()
    c.fill()
    cv2.rectangle(leucht, (int(fx + 1 * S), int(kb - 116 * S)), (int(fx + 21 * S), int(kb - 43 * S)), (1.0, 0.72, 0.38), -1)
c.set_source_rgba(*hexrgb("#3b2219"))
c.move_to(kx - 14 * S, kb)
c.line_to(kx - 14 * S, kb - 40 * S)
c.arc(kx, kb - 40 * S, 14 * S, math.pi, 0)
c.line_to(kx + 14 * S, kb)
c.fill()
bild = drauf(bild, surf)
LICHTPFUETZEN.append((kx + 190 * S, kb + 8 * S, 300 * S))

# vordere Häuserreihe
surf, c = neu()
x = -60 * S
while x < W:
    if kirche_x - 440 * S < x < kirche_x + 420 * S:
        x = kirche_x + 420 * S
        continue
    w = rnd.uniform(120, 170) * S
    boden = rnd.uniform(905, 925) * S
    if rnd.random() < 0.4:
        tanne(c, x + w + rnd.uniform(14, 30) * S, boden + 4 * S, rnd.uniform(110, 170) * S, hexrgb("#13233a"), 0.7, 7)
    haus(c, leucht, x, boden, w, rnd.uniform(86, 106) * S, rnd.uniform(70, 90) * S,
         rnd.uniform(40, 62) * S, 1 if x < mitte else -1, int(x) + 7)
    x += w + rnd.uniform(60, 140) * S
bild = drauf(bild, surf)

# Rauch aus den Kaminen
rauch = np.zeros((H, W), np.float32)
for rx, ry in RAUCH:
    px, py = rx, ry
    for i in range(18):
        px += rnd.uniform(-2, 6) * S
        py -= rnd.uniform(7, 11) * S
        cv2.circle(rauch, (int(px), int(py)), int((4 + i * 1.3) * S), 0.08 + 0.02 * (18 - i) / 18, -1)
rauch = weich(rauch, 7 * S)[:, :, None]
bild = bild * (1 - rauch) + rauch * np.array([0.62, 0.66, 0.84], np.float32)

# ---------------------------------------------------------------- Dorfplatz: Christbaum, Laternen, Boden
surf, c = neu()
boden_y = 930 * S
c.move_to(0, boden_y)
for xx_ in np.arange(0, W + 40, 40):
    c.line_to(xx_, boden_y + 10 * S * math.sin(xx_ / (300 * S)) + 6 * S * math.sin(xx_ / (97 * S)))
c.line_to(W, H)
c.line_to(0, H)
c.close_path()
g = cairo.LinearGradient(0, boden_y, 0, H)
g.add_color_stop_rgba(0, *hexrgb("#97a5d2"))
g.add_color_stop_rgba(1, *hexrgb("#6f7cad"))
c.set_source(g)
c.fill()
# Spuren auf dem Weg
c.set_source_rgba(0.6, 0.66, 0.86, 0.35)
c.set_line_width(3 * S)
for off in (-6, 6):
    c.move_to(0, 1000 * S + off * S)
    c.curve_to(W * 0.3, 975 * S + off * S, W * 0.7, 1030 * S + off * S, W, 990 * S + off * S)
    c.stroke()
bild = drauf(bild, surf)

# Verwehungen: sanfte Wellen im Schnee
weh = (rauschen(W, H, int(90 * S), 41) - 0.5) * 0.10 + (rauschen(W, H, int(18 * S), 42) - 0.5) * 0.04
weh *= (np.arange(H)[:, None] > 935 * S)
bild += weh[:, :, None] * np.array([0.8, 0.85, 1.0], np.float32)

# warme Lichtpfützen auf dem Schnee
pf = np.zeros((H, W), np.float32)
for px, py, pw in LICHTPFUETZEN:
    cv2.ellipse(pf, (int(px), int(py)), (int(pw * 0.6), int(14 * S)), 0, 0, 360, 0.34, -1)
pf = weich(pf, 14 * S)[:, :, None]
bild += pf * np.array([0.85, 0.48, 0.18], np.float32)

surf, c = neu()
bx, bb, bh = kirche_x - 250 * S, 945 * S, 330 * S
c.set_source_rgba(*hexrgb("#3a2418"))
c.rectangle(bx - 8 * S, bb - 24 * S, 16 * S, 24 * S)
c.fill()
tanne(c, bx, bb - 18 * S, bh, hexrgb("#163a2c"), 0.85, 7)
lichter = [(1.0, 0.35, 0.3), (1.0, 0.82, 0.35), (0.45, 1.0, 0.6), (0.45, 0.7, 1.0)]
for i in range(70):
    t = rnd.random()
    yy_ = bb - 18 * S - bh * (0.08 + 0.85 * t)
    hb = bh * 0.5 * (0.15 + 0.85 * (1 - t)) * 0.5
    xx_ = bx + rnd.uniform(-hb, hb)
    col = lichter[i % 4]
    c.set_source_rgba(*col, 1)
    c.arc(xx_, yy_, 3.2 * S, 0, 2 * math.pi)
    c.fill()
    cv2.circle(leucht, (int(xx_), int(yy_)), int(4 * S), tuple(v * 0.9 for v in col), -1)
sy_ = bb - 18 * S - bh - 6 * S
c.set_source_rgba(*hexrgb("#ffd86b"))
for i in range(10):
    a = -math.pi / 2 + i * math.pi / 5
    rr = (16 if i % 2 == 0 else 7) * S
    (c.move_to if i == 0 else c.line_to)(bx + rr * math.cos(a), sy_ + rr * math.sin(a))
c.close_path()
c.fill()
cv2.circle(leucht, (int(bx), int(sy_)), int(14 * S), (1.0, 0.85, 0.45), -1)

# Laternen
for lx in [W * f for f in (0.06, 0.17, 0.29, 0.405, 0.6, 0.715, 0.83, 0.94)]:
    lb = 965 * S
    c.set_source_rgba(*hexrgb("#1d1f2e"))
    c.rectangle(lx - 3 * S, lb - 150 * S, 6 * S, 150 * S)
    c.fill()
    c.rectangle(lx - 11 * S, lb - 150 * S, 22 * S, 4 * S)
    c.fill()
    c.move_to(lx - 13 * S, lb - 178 * S)
    c.line_to(lx + 13 * S, lb - 178 * S)
    c.line_to(lx, lb - 194 * S)
    c.fill()
    c.set_source_rgba(0.95, 0.97, 1, 1)
    c.move_to(lx - 13 * S, lb - 180 * S)
    c.line_to(lx + 13 * S, lb - 180 * S)
    c.line_to(lx, lb - 192 * S)
    c.fill()
    c.set_source_rgba(*hexrgb("#ffdc96"))
    c.rectangle(lx - 9 * S, lb - 176 * S, 18 * S, 24 * S)
    c.fill()
    cv2.rectangle(leucht, (int(lx - 9 * S), int(lb - 176 * S)), (int(lx + 9 * S), int(lb - 152 * S)), (1.0, 0.82, 0.5), -1)
    pfx = np.zeros((H, W), np.float32)
bild = drauf(bild, surf)
pf = np.zeros((H, W), np.float32)
for lx in [W * f for f in (0.06, 0.17, 0.29, 0.405, 0.6, 0.715, 0.83, 0.94)]:
    cv2.ellipse(pf, (int(lx), int(972 * S)), (int(120 * S), int(22 * S)), 0, 0, 360, 0.32, -1)
pf = weich(pf, 16 * S)[:, :, None]
bild += pf * np.array([0.85, 0.5, 0.2], np.float32)

# Vordergrund: große, weiche Tannen an den Rändern jedes Monitors
surf, c = neu()
for tx_, hh in ((-30, 520), (90, 380), (210, 300), (W / S - 40, 540), (W / S - 170, 400), (W / S - 290, 290)):
    tanne(c, tx_ * S, 1120 * S, hh * S, hexrgb("#0b1b29"), 0.62, 9)
vorne = surf
rgb_v, a_v = als_np(vorne)
rgb_v, a_v = weich(rgb_v, 2.2 * S), weich(a_v, 2.2 * S)[:, :, None]
bild = bild * (1 - a_v) + rgb_v

# ---------------------------------------------------------------- Licht, Dunst, Körnung
glanz = weich(leucht, 5 * S) * 1.0 + weich(leucht, 20 * S) * 1.1 + weich(leucht, 80 * S) * 0.8
bild = 1 - (1 - bild) * (1 - np.clip(glanz, 0, 1))
v = np.exp(-(((xx - 0.5) / 0.9) ** 2)) * np.clip(1.15 - 0.25 * y, 0, 1)
bild *= (0.82 + 0.18 * v)[:, :, None] if v.ndim == 2 else 1
bild += (np.random.default_rng(5).standard_normal((H, W, 1)).astype(np.float32) * 0.012)
out = (np.clip(bild, 0, 1) * 255 + 0.5).astype(np.uint8)
cv2.imwrite(AUS, cv2.cvtColor(out, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_PNG_COMPRESSION, 3] if AUS.endswith(".png") else [cv2.IMWRITE_JPEG_QUALITY, 90])
print("gemalt:", AUS, W, "x", H)
