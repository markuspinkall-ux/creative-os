"""Stimmenklon: Stimmen-Bibliothek und Satz-Zerlegung des Rechenteils – ohne Qt und ohne Grafikkarte.

    python3 -m pytest -q tests/test_stimmen.py
"""
import importlib.util
import math
import shutil
import struct
import sys
import wave
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "stimmen"))

import stimmen_bibliothek as sb  # noqa: E402

spec = importlib.util.spec_from_file_location("stimmen_run", ROOT / "stimmen" / "container" / "run.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def probe(path, seconds, lead=1.0, rate=16000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = bytearray()
        for i in range(int(rate * (seconds + lead))):
            t = i / rate
            amp = 0.0 if t < lead else 0.4
            frames += struct.pack("<h", int(amp * 32767 * math.sin(2 * math.pi * 200 * t)))
        w.writeframes(bytes(frames))


def test_kennung():
    assert sb.kennung("Meine Stimme") == "meine-stimme"
    assert sb.kennung("Größe Ölüber") == "groesse-oelueber"
    assert sb.kennung("!!!") == "stimme"


def test_saetze_zerlegen():
    teile = run.stuecke("Hallo. Wie geht es dir? Gut!\n\nNeuer Absatz hier.")
    texte = [t for t, _ in teile]
    assert "".join(texte).replace(" ", "") == "Hallo.Wiegehtesdir?Gut!NeuerAbsatzhier."
    assert teile[-1][1] == 0.0                       # nach dem letzten Stück keine Pause
    assert any(p == run.PAUSE_ABSATZ for _, p in teile[:-1])
    lang = "Das ist ein sehr langer Satz, " * 30
    for t, _ in run.stuecke(lang):
        assert len(t) <= run.MAX_TEIL
    assert run.stuecke("   \n \n ") == []


def test_alle_sprachen_bekannt():
    assert {c for c, _ in sb.SPRACHEN} == set(run.SPRACHEN)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg fehlt")
def test_stimme_anlegen_und_loeschen(tmp_path, monkeypatch):
    monkeypatch.setattr(sb, "DATA", tmp_path / "daten")
    src = tmp_path / "a.wav"
    probe(src, 40)
    v = sb.anlegen(src, "Oma Erna", "de")
    assert v["name"] == "Oma Erna" and v["sprache"] == "de"
    assert 29 <= v["sekunden"] <= 30.1                # auf 30 s gekürzt, Stille vorn entfernt
    with wave.open(str(v["pfad"]), "rb") as w:
        assert w.getframerate() == sb.RATE and w.getnchannels() == 1
    v2 = sb.anlegen(src, "Oma Erna")                  # gleicher Name → eigener Ordner
    assert v2["id"] != v["id"] and len(sb.alle()) == 2
    assert sb.umbenennen(v["id"], "Erna") and sb.finden(v["id"])["name"] == "Erna"
    assert sb.loeschen(v["id"]) and sb.loeschen(v2["id"]) and sb.alle() == []
    assert not sb.loeschen("../etwas")


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg fehlt")
def test_zu_kurz_und_kaputt(tmp_path, monkeypatch):
    monkeypatch.setattr(sb, "DATA", tmp_path / "daten")
    kurz = tmp_path / "k.wav"
    probe(kurz, 3)
    with pytest.raises(ValueError):
        sb.anlegen(kurz, "Kurz")
    kaputt = tmp_path / "x.mp3"
    kaputt.write_bytes(b"kein ton")
    with pytest.raises(ValueError):
        sb.anlegen(kaputt, "Kaputt")
    with pytest.raises(ValueError):
        sb.anlegen(kurz, "  ")
    assert sb.alle() == [] and not any(sb.stimmen_dir().iterdir())


def test_qualitaet():
    assert sb.qualitaet(3) != sb.qualitaet(8) != sb.qualitaet(20)
