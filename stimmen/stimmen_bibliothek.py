"""Stimmenklon: eigene Stimmen verwalten – ohne Qt und ohne Grafikkarte (auch für die Tests).

Jede Stimme ist ein Ordner unter ~/.local/share/gibeon-stimmen/stimmen/<kennung>/ mit
  referenz.wav   die Aufnahme (mono, 24 kHz, Stille am Anfang entfernt, Lautstärke angeglichen, höchstens 30 s)
  info.json      {"name": …, "erstellt": <Zeitstempel>, "sprache": "de"}
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import os
import shutil
import subprocess
import time
import wave
from pathlib import Path

DATA = Path(os.environ.get("STIMMEN_HOME") or Path.home() / ".local/share/gibeon-stimmen")
MIN_SEKUNDEN = 5          # darunter klingt die geklonte Stimme kaum nach der echten
GUT_SEKUNDEN = 10         # ab hier ist die Ähnlichkeit gut
MAX_SEKUNDEN = 30         # mehr nutzt Chatterbox nicht – längere Aufnahmen werden gekürzt
RATE = 24000

# Sprachen von Chatterbox Multilingual: Kennung → Anzeigename (übersetzt erst bei der Anzeige)
SPRACHEN = [("de", "Deutsch"), ("en", "Englisch"), ("fr", "Französisch"), ("es", "Spanisch"), ("it", "Italienisch"),
            ("nl", "Niederländisch"), ("pl", "Polnisch"), ("pt", "Portugiesisch"), ("da", "Dänisch"),
            ("sv", "Schwedisch"), ("no", "Norwegisch"), ("fi", "Finnisch"), ("el", "Griechisch"),
            ("tr", "Türkisch"), ("ru", "Russisch"), ("ar", "Arabisch"), ("he", "Hebräisch"), ("hi", "Hindi"),
            ("ja", "Japanisch"), ("ko", "Koreanisch"), ("zh", "Chinesisch"), ("ms", "Malaiisch"), ("sw", "Suaheli")]

# Text zum Vorlesen beim Aufnehmen – deckt viele Laute ab und dauert gesprochen etwa 20 Sekunden
LESETEXT = {
    "de": "Heute ist ein schöner Tag. Ich sitze am Fenster, trinke einen Kaffee und schaue den Vögeln zu. "
          "Später fahre ich mit dem Fahrrad zum Markt, kaufe frisches Gemüse und treffe vielleicht ein paar "
          "Freunde. Abends koche ich etwas Leckeres und lese noch ein spannendes Buch.",
    "en": "Today is a lovely day. I am sitting by the window, drinking a coffee and watching the birds. "
          "Later I will ride my bike to the market, buy some fresh vegetables and maybe meet a few friends. "
          "In the evening I will cook something tasty and read an exciting book.",
}


def stimmen_dir():
    return DATA / "stimmen"


def kennung(name):
    s = "".join(c if c.isalnum() else "-" for c in (name or "").strip().lower())
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    s = "-".join(p for p in s.split("-") if p)
    s = "".join(c for c in s if c.isascii())[:40]
    return s or "stimme"


def wav_sekunden(path):
    try:
        with wave.open(str(path), "rb") as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except (OSError, EOFError, wave.Error):
        return 0.0


def alle():
    """Alle gespeicherten Stimmen, die neueste zuerst."""
    result = []
    base = stimmen_dir()
    if not base.is_dir():
        return result
    for folder in base.iterdir():
        ref = folder / "referenz.wav"
        if not ref.is_file():
            continue
        try:
            info = json.loads((folder / "info.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            info = {}
        result.append({"id": folder.name, "name": info.get("name") or folder.name, "pfad": ref,
                       "erstellt": float(info.get("erstellt", ref.stat().st_mtime)),
                       "sprache": info.get("sprache", "de"), "sekunden": wav_sekunden(ref)})
    result.sort(key=lambda v: v["erstellt"], reverse=True)
    return result


def finden(voice_id):
    return next((v for v in alle() if v["id"] == voice_id), None)


def _freie_kennung(name):
    base = kennung(name)
    cand, n = base, 2
    while (stimmen_dir() / cand).exists():
        cand, n = f"{base}-{n}", n + 1
    return cand


def aufbereiten(src, target, ffmpeg="ffmpeg"):
    """Aufnahme oder Datei (WAV, MP3, OGG, M4A …) als saubere Referenz schreiben."""
    filt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1,"
            "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.2,areverse,"
            "highpass=f=70,loudnorm=I=-18:TP=-2:LRA=11")
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(src), "-vn", "-ac", "1", "-af", filt,
           "-ar", str(RATE), "-t", str(MAX_SEKUNDEN), "-c:a", "pcm_s16le", str(target)]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=180)
    except FileNotFoundError as error:
        raise ValueError(tr("ffmpeg fehlt – bitte Gibeon OS aktualisieren.")) from error
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or b"").decode(errors="replace").strip().splitlines()
        raise ValueError(tr("Die Datei ließ sich nicht als Ton lesen.") + (f" ({detail[-1]})" if detail else "")) from error
    except subprocess.TimeoutExpired as error:
        raise ValueError(tr("Die Datei ließ sich nicht als Ton lesen.")) from error


def anlegen(src, name, sprache="de", ffmpeg="ffmpeg"):
    """Neue Stimme aus einer Ton-Datei. Gibt die Stimme (dict) zurück oder wirft ValueError."""
    name = (name or "").strip()
    if not name:
        raise ValueError(tr("Bitte gib der Stimme einen Namen."))
    folder = stimmen_dir() / _freie_kennung(name)
    folder.mkdir(parents=True)
    try:
        aufbereiten(src, folder / "referenz.wav", ffmpeg)
        secs = wav_sekunden(folder / "referenz.wav")
        if secs < MIN_SEKUNDEN:
            raise ValueError(tr("Die Aufnahme ist zu kurz ({secs} s ohne Stille). Bitte mindestens 10 Sekunden sprechen.",
                                secs=int(round(secs))))
        (folder / "info.json").write_text(json.dumps({"name": name, "erstellt": time.time(), "sprache": sprache},
                                                     ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return finden(folder.name)


def umbenennen(voice_id, name):
    name = (name or "").strip()
    info_file = stimmen_dir() / voice_id / "info.json"
    if not name or not info_file.parent.is_dir():
        return False
    try:
        info = json.loads(info_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        info = {"erstellt": time.time()}
    info["name"] = name
    info_file.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    return True


def loeschen(voice_id):
    folder = stimmen_dir() / voice_id
    if voice_id and folder.is_dir() and folder.parent == stimmen_dir():
        shutil.rmtree(folder)
        return True
    return False


def qualitaet(secs):
    """Kurze Einschätzung der Aufnahmelänge für die Anzeige."""
    if secs < MIN_SEKUNDEN:
        return tr("zu kurz")
    if secs < GUT_SEKUNDEN:
        return tr("kurz – länger klingt ähnlicher")
    return tr("gut")

