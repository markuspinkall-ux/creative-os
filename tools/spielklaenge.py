"""Erzeugt die Geräusche für Billard und Minigolf (synthetisch, keine fremden Aufnahmen).

Aufruf: python3 tools/spielklaenge.py   → billard/…/qml/klang/*.wav und minigolf/…/qml/klang/*.wav
"""
import wave
from pathlib import Path

import numpy as np

RATE = 48000              # PipeWire-Standard
ROOT = Path(__file__).resolve().parents[1]
rng = np.random.default_rng(7)


def t(sek):
    return np.arange(int(RATE * sek)) / RATE


def ton(freqs, sek, zerfall, phase_rand=True):
    x = t(sek)
    out = np.zeros_like(x)
    for f, a in freqs:
        out += a * np.sin(2 * np.pi * f * x + (rng.random() * 6.28 if phase_rand else 0))
    return out * np.exp(-x * zerfall)


def rauschen(sek, zerfall, glatt=1):
    n = rng.standard_normal(int(RATE * sek))
    if glatt > 1:
        n = np.convolve(n, np.ones(glatt) / glatt, mode="same")
    return n * np.exp(-t(sek) * zerfall)


def hochpass(x, staerke=0.97):
    y = np.copy(x)
    y[1:] = x[1:] - staerke * x[:-1]
    return y


def mix(*teile):
    n = max(len(p) for p in teile)
    out = np.zeros(n)
    for p in teile:
        out[:len(p)] += p
    return out


def versatz(x, sek):
    return np.concatenate([np.zeros(int(RATE * sek)), x])


def schreiben(pfad, x, laut=0.8):
    x = x / (np.max(np.abs(x)) or 1) * laut
    ein = min(len(x), 40)
    x[:ein] *= np.linspace(0, 1, ein)            # kein Knacken am Anfang
    aus = min(len(x), 400)
    x[-aus:] *= np.linspace(1, 0, aus)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(pfad), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE)
        mono = (x * 32767).astype("<i2")
        w.writeframes(np.repeat(mono, 2).tobytes())   # Stereo: beide Kanäle gleich


def billard(ordner):
    # Kugel an Kugel: hartes, kurzes Klacken (Phenolharz)
    schreiben(ordner / "kugel.wav", mix(ton([(2890, 1), (4310, .6), (6020, .3)], .09, 70), hochpass(rauschen(.012, 400)) * .8))
    # Bande: dumpfer Gummi-Plopp
    schreiben(ordner / "bande.wav", mix(ton([(150, 1), (230, .5), (420, .2)], .16, 32), rauschen(.05, 90, 30) * .5), .7)
    # Queue trifft die Weiße: Leder-„Tock“
    schreiben(ordner / "stoss.wav", mix(ton([(980, .8), (1650, .4)], .06, 85), hochpass(rauschen(.02, 250), .9) * .6), .7)
    # Tasche: Kugel fällt und rollt im Netz
    fall = mix(ton([(2600, .6), (3900, .3)], .05, 90), versatz(ton([(180, 1), (95, .7)], .3, 14), .02),
               versatz(rauschen(.25, 12, 60) * .25, .05), versatz(ton([(2300, .25)], .04, 120), .16))
    schreiben(ordner / "tasche.wav", fall, .75)


def minigolf(ordner):
    # Putter trifft den Ball: metallisches „Tink“
    schreiben(ordner / "schlag.wav", mix(ton([(1520, 1), (2380, .55), (3900, .25)], .22, 22), hochpass(rauschen(.01, 500)) * .7))
    # Ball an der Holzbande
    schreiben(ordner / "wand.wav", mix(ton([(330, 1), (510, .6), (870, .25)], .1, 45), rauschen(.03, 150, 8) * .4), .7)
    # Ball an Ball
    schreiben(ordner / "ball.wav", mix(ton([(2200, 1), (3300, .5)], .07, 80), hochpass(rauschen(.01, 400)) * .6), .7)
    # Pilz: federndes „Boing“
    x = t(.32)
    boing = np.sin(2 * np.pi * (220 * x + 140 * np.sin(2 * np.pi * 9 * x) / (2 * np.pi * 9))) * np.exp(-x * 9)
    schreiben(ordner / "pilz.wav", boing, .6)
    # Loch: Ball klappert in den Becher
    loch = mix(ton([(1900, .7), (2800, .3)], .05, 90), versatz(ton([(1700, .5)], .05, 90), .07),
               versatz(ton([(1500, .35)], .05, 90), .12), versatz(ton([(620, 1), (930, .4)], .45, 9), .14))
    schreiben(ordner / "loch.wav", loch, .8)
    # Wasser: Platsch
    pl = rauschen(.6, 7, 4) * (1 - np.exp(-t(.6) * 80))
    blub = mix(versatz(ton([(380, .5)], .12, 25), .18), versatz(ton([(520, .35)], .1, 30), .3))
    schreiben(ordner / "wasser.wav", mix(pl, blub), .7)
    # Schwarzes Loch: absteigendes Sausen
    x = t(.7)
    f = 700 * np.exp(-x * 3.2) + 60
    sog = np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-x * 2.5) * .7 + rauschen(.7, 3, 20) * .2
    schreiben(ordner / "sog.wav", sog, .6)
    # Portal: helles Glitzern
    x = t(.4)
    f = 900 + 1400 * x
    schreiben(ordner / "portal.wav", np.sin(2 * np.pi * np.cumsum(f) / RATE) * np.exp(-x * 6) * (0.6 + 0.4 * np.sin(2 * np.pi * 30 * x)), .5)


if __name__ == "__main__":
    billard(ROOT / "billard/gibeon_billard/qml/klang")
    minigolf(ROOT / "minigolf/gibeon_minigolf/qml/klang")
    print("Klänge geschrieben")
