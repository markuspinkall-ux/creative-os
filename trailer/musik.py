#!/usr/bin/env python3
"""Eigene Musik für den Gibeon-OS-Trailer (komplett synthetisch erzeugt, keine fremden Samples).
Aufruf: python3 trailer/musik.py ausgabe.wav [dauer]
Ruhiges Synth-Pop-Stück in F-Dur, 100 BPM: Fläche im Intro, ab dem Spruch (3,65 s) Beat und Arpeggio,
Schlussakkord genau zum Abspann (Dauer − 5,5 s)."""
import sys
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile

SR = 48000
DAUER = float(sys.argv[2]) if len(sys.argv) > 2 else 42.05
N = int((DAUER + 0.2) * SR)
rng = np.random.default_rng(7)
BEAT = 0.6                     # 100 BPM
START = 3.65                   # Beat setzt mit dem Spruch ein
OUTRO = DAUER - 5.5            # Schlussakkord zum Abspann
TAKT = 4 * BEAT

def hz(m): return 440.0 * 2 ** ((m - 69) / 12)
def lp(x, f, o=2): return sosfilt(butter(o, f, "low", fs=SR, output="sos"), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, "high", fs=SR, output="sos"), x)
def bp(x, a, b): return sosfilt(butter(2, [a, b], "band", fs=SR, output="sos"), x)
def leer(): return np.zeros(N)
def setze(spur, t, sig, g=1.0):
    i = int(t * SR)
    if i >= N: return
    n = min(len(sig), N - i); spur[i:i + n] += sig[:n] * g

def saw(f, n, phase=0.0):
    t = np.arange(n) / SR
    return 2 * ((f * t + phase) % 1.0) - 1

def huelle(n, a, r):
    e = np.ones(n); ai = max(1, int(a * SR)); ri = max(1, int(r * SR))
    e[:ai] = np.linspace(0, 1, ai) ** 2
    if ri < n: e[-ri:] *= np.linspace(1, 0, ri) ** 1.5
    return e

def flaeche(noten, dauer, a=0.8, r=1.2, hell=2200):
    n = int(dauer * SR); s = np.zeros(n)
    for m in noten:
        for d in (-0.09, 0.0, 0.11):
            s += saw(hz(m + d), n, rng.random())
    s = lp(s, hell, 2) / (len(noten) * 3)
    return s * huelle(n, a, r)

def pluck(m, dauer=0.5):
    n = int(dauer * SR); t = np.arange(n) / SR; f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
    return s * np.exp(-t * 7) * huelle(n, 0.003, 0.05)

def bass(m, dauer):
    n = int(dauer * SR); t = np.arange(n) / SR; f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t)
    return np.tanh(1.6 * s) * huelle(n, 0.01, 0.08)

def kick():
    n = int(0.42 * SR); t = np.arange(n) / SR
    f = 45 + 85 * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 8) * huelle(n, 0.001, 0.05)

def clap():
    n = int(0.3 * SR); t = np.arange(n) / SR
    s = bp(rng.standard_normal(n), 900, 4500)
    return s * (np.exp(-t * 18) + 0.4 * np.exp(-((t - 0.012) % 0.011) * 300) * (t < 0.035))

def hat(offen=False):
    n = int((0.22 if offen else 0.06) * SR); t = np.arange(n) / SR
    return hp(rng.standard_normal(n), 7500, 2) * np.exp(-t * (12 if offen else 70))

def hall(x, laenge=2.6, nass=0.28):
    n = int(laenge * SR); t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t * 3.2 / laenge * 2.2)
    ir = lp(ir, 6000); ir /= np.sqrt(np.sum(ir ** 2))
    return x + nass * fftconvolve(x, ir)[:len(x)]

AKKORDE = [  # F-Dur: Fmaj7 – Am7 – Dm9 – Bbmaj9
    ([53, 57, 60, 64], 41, [65, 69, 72, 76]),
    ([52, 57, 60, 64, 67], 45, [64, 69, 72, 76]),
    ([50, 53, 57, 60, 64], 38, [62, 65, 69, 74]),
    ([46, 50, 53, 57, 60], 34, [62, 65, 70, 72]),
]

pad, arp, bs, drums, fx = leer(), leer(), leer(), leer(), leer()

# Intro: Fläche schwillt an, Glitzern, Anlauf in den Einsatz
setze(pad, 0.0, flaeche([53, 60, 64, 69], START + 0.6, a=2.4, r=0.8, hell=1500), 0.9)
for i, m in enumerate([77, 81, 84, 88, 84, 81]):
    setze(arp, 0.6 + i * 0.45, pluck(m, 1.2), 0.18)
n = int(1.6 * SR); t = np.arange(n) / SR
anlauf = rng.standard_normal(n) * (t / t[-1]) ** 3
setze(fx, START - 1.6, bp(anlauf, 1500, 7000), 0.25)

# Hauptteil
takt = 0; zeit = START
while zeit < OUTRO - 0.01:
    noten, grund, arpn = AKKORDE[takt % 4]
    lang = min(TAKT, OUTRO - zeit)
    setze(pad, zeit, flaeche(noten, lang + 0.4, a=0.25, r=0.45, hell=2600 if takt >= 2 else 1800), 0.75)
    for s in range(8):                       # Achtel-Arpeggio
        ts = zeit + s * BEAT / 2
        if ts >= OUTRO: break
        setze(arp, ts, pluck(arpn[[0, 1, 2, 3, 2, 1, 3, 2][s]] + (12 if takt % 4 == 3 and s > 5 else 0)), 0.22)
    for ts, d in [(0, 0.55), (0.75, 0.25), (1.5, 0.5), (2.5, 0.25), (3, 0.55)]:   # Bass synkopiert
        if zeit + ts * BEAT < OUTRO:
            setze(bs, zeit + ts * BEAT, bass(grund, d * BEAT * 1.6), 0.55)
    letzter = zeit + TAKT >= OUTRO - 0.01
    for b in range(4):
        tb = zeit + b * BEAT
        if tb >= OUTRO: break
        setze(drums, tb, kick(), 0.9 if b in (0, 2) or takt >= 2 else 0.6)
        if takt >= 2 and b in (1, 3): setze(drums, tb, clap(), 0.28)
        setze(drums, tb + BEAT / 2, hat(offen=(b == 3 and takt % 2 == 1)), 0.11)
        if takt >= 1: setze(drums, tb, hat(), 0.08)
    if letzter:   # kleiner Wirbel vor dem Abspann
        for k in range(4):
            setze(drums, OUTRO - BEAT + k * BEAT / 4, clap(), 0.18 + 0.06 * k)
    takt += 1; zeit += TAKT

# Abspann: großer Schlussakkord + Aufschlag
end = DAUER + 0.2 - OUTRO
setze(pad, OUTRO, flaeche([41, 53, 57, 60, 64, 67, 72], end, a=0.05, r=end * 0.65, hell=3000), 1.3)
setze(bs, OUTRO, bass(29, 2.5), 0.6)
setze(drums, OUTRO, kick(), 1.0)
for i, m in enumerate([72, 76, 79, 84, 88]):
    setze(arp, OUTRO + 0.15 + i * 0.12, pluck(m, 2.0), 0.16)

# Pumpen der Fläche mit der Bassdrum (Sidechain)
duck = np.ones(N)
zeit = START
while zeit < OUTRO:
    i = int(zeit * SR); n = int(0.35 * SR); t = np.arange(n) / SR
    duck[i:i + n] = np.minimum(duck[i:i + n], 1 - 0.45 * np.exp(-t * 9))
    zeit += BEAT
pad *= duck

# Echo fürs Arpeggio (punktierte Achtel)
d = int(0.75 * BEAT * SR); echo = arp.copy()
for k in range(1, 4): echo[d * k:] += arp[:-d * k] * (0.35 ** k)

mix = hall(pad, 3.0, 0.35) + hall(lp(echo, 5000), 2.4, 0.4) + bs * 0.9 + hall(drums, 1.2, 0.12) + hall(fx, 2.0, 0.5)
mix = hp(mix, 30)
mix /= np.max(np.abs(mix)) + 1e-9
mix = np.tanh(mix * 1.6) / np.tanh(1.6)
n = int(1.5 * SR); mix[-n:] *= np.linspace(1, 0, n) ** 2       # Ausblenden
mix[:int(0.02 * SR)] *= np.linspace(0, 1, int(0.02 * SR))
mix *= 0.89 / np.max(np.abs(mix))
stereo = np.stack([mix, np.roll(mix, int(0.00035 * SR)) * 0.98 + 0.02 * mix], 1)
wavfile.write(sys.argv[1], SR, (stereo * 32767).astype(np.int16))
print("fertig", sys.argv[1], round(len(mix) / SR, 2), "s")
