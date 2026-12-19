"""Anmelde-Ton „Aurora-Schimmer“ (sanft): weicher, aufsteigender Glas-Akkord in D-Dur mit warmem Hall
(≈ 4 s). Komplett synthetisch – keine fremden Aufnahmen.

  python3 tools/klang/aurora-schimmer.py
  ffmpeg -i /tmp/klang/aurora-sanft.wav -c:a libvorbis -q:a 5 shell/creative_shell/klaenge/anmelden.oga
"""
import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve, butter, sosfilt

SR = 48000
DUR = 4.0
t = np.arange(int(SR * DUR)) / SR
rng = np.random.default_rng(7)


def note(freq, start, length, amp, pan, bright=1.0):
    """Glaston: Grundton + leicht unharmonische Obertöne (Glas/Celesta), weicher Anschlag."""
    out = np.zeros((len(t), 2))
    n0 = int(start * SR)
    tt = t[: len(t) - n0]
    env_att = 1 - np.exp(-tt / 0.09)
    partials = [(1.0, 1.0, 1.8), (2.0, 0.18 * bright, 1.0), (3.01, 0.05 * bright, 0.6)]
    sig = np.zeros_like(tt)
    for ratio, a, decay in partials:
        f = freq * ratio
        if f > SR / 2.2:
            continue
        # Schimmern: zwei minimal verstimmte Stimmen (± 2 Cent) statt Tonhöhen-Schwanken
        d = 2 ** (2 / 1200)
        wave = 0.75 * np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * f * d * tt + 0.7 * ratio)
        sig += a * wave * np.exp(-tt / (decay * length))
    sig *= env_att * amp
    l, r = np.cos(pan * np.pi / 2), np.sin(pan * np.pi / 2)
    out[n0:, 0] += sig * l
    out[n0:, 1] += sig * r
    return out


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


mix = np.zeros((len(t), 2))
# Aufsteigend: D-Dur mit Sexte und None (D, A, D, F#, B, E) – hell, offen, freundlich
folge = [(57, 0.00, 0.35), (62, 0.18, 0.42), (66, 0.36, 0.58), (69, 0.54, 0.65),
         (74, 0.74, 0.50)]
for i, (m, start, pan) in enumerate(folge):
    mix += note(hz(m), start, 1.7 + 0.15 * i, 0.20, pan, bright=0.7)
# Glitzern ganz oben, sehr leise
for k, m in enumerate((86, 90)):
    mix += note(hz(m), 1.0 + 0.2 * k, 0.8, 0.018, 0.35 + 0.3 * k, bright=0.2)
# Weiches Fundament (Sinus D2/D3), schwillt an
pad_env = np.clip(t / 0.9, 0, 1) ** 2 * np.exp(-np.clip(t - 0.9, 0, None) / 1.4)
pad = 0.08 * (np.sin(2 * np.pi * hz(50) * t) + 0.5 * np.sin(2 * np.pi * hz(57) * t)) * pad_env
mix[:, 0] += pad
mix[:, 1] += pad

# Hall: abklingendes, gefiltertes Rauschen als Raum (Stereo, ≈ 1,8 s)
ir_len = int(SR * 2.2)
ir_t = np.arange(ir_len) / SR
sos = butter(2, [250, 4500], btype="band", fs=SR, output="sos")
ir = np.stack([sosfilt(sos, rng.standard_normal(ir_len)) * np.exp(-ir_t / 0.6) for _ in range(2)], 1)
ir /= np.abs(ir).sum(0).max() / 6
wet = np.stack([fftconvolve(mix[:, c], ir[:, c])[: len(t)] for c in range(2)], 1)
out = 0.72 * mix + 0.38 * wet
# alles Spitze abrunden: Tiefpass
out = sosfilt(butter(2, 4200, fs=SR, output='sos'), out, axis=0)

# sanft ausblenden, normalisieren
fade = np.clip((DUR - t) / 1.0, 0, 1) ** 2
out *= fade[:, None]
out /= np.abs(out).max() / 0.5
import os
os.makedirs("/tmp/klang", exist_ok=True)
wavfile.write("/tmp/klang/aurora-sanft.wav", SR, (out * 32767).astype(np.int16))
print("ok", out.shape)
