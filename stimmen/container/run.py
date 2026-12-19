"""Rechenteil des Stimmenklons (läuft im Container).

  run.py --prepare                                   Chatterbox Multilingual einmalig laden (MIT, ≈ 3 GB)
  run.py --sprechen --text-file /out/text.txt --out /out [--stimme /stimme/referenz.wav]
         [--sprache de] [--ausdruck 0.5] [--ruhe 0.5] [--seed -1] [--name vorlesen]

Chatterbox Multilingual (Resemble AI, MIT-Lizenz) spricht 23 Sprachen und übernimmt eine Stimme aus
etwa 10–30 Sekunden Aufnahme – ohne Training. Lange Texte werden in Sätze zerlegt, einzeln gesprochen
und mit kurzen Pausen wieder zusammengesetzt. Ergebnis: 16-Bit-WAV (mono).
Ausgabe für die App, eine Zeile je Meldung:
  P <prozent> <text> · AUDIO <datei> <seed> · OK <json> · ERR <text>
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import argparse
import json
import os
import random
import re
import sys
import time
from pathlib import Path

CACHE = Path(os.environ.get("STIMMEN_CACHE", "/cache"))
READY = CACHE / "chatterbox-bereit"
SPRACHEN = ("ar", "da", "de", "el", "en", "es", "fi", "fr", "he", "hi", "it", "ja", "ko", "ms", "nl", "no",
            "pl", "pt", "ru", "sv", "sw", "tr", "zh")
MAX_TEIL = 220            # Zeichen je Stück – längere Stücke werden bei Chatterbox unruhig
PAUSE_SATZ = 0.28         # Sekunden zwischen Sätzen
PAUSE_ABSATZ = 0.7        # Sekunden zwischen Absätzen


def say(kind, text=""):
    print(f"{kind} {text}".rstrip(), flush=True)


def stuecke(text):
    """Text in sprechbare Stücke teilen: (stück, pause_danach). Absätze bekommen längere Pausen."""
    result = []
    for absatz in re.split(r"\n\s*\n", text.strip()):
        absatz = " ".join(absatz.split())
        if not absatz:
            continue
        saetze = re.split(r"(?<=[.!?…。！？])\s+", absatz)
        teile = []
        for satz in saetze:
            while len(satz) > MAX_TEIL:                       # sehr lange Sätze an Komma/Leerzeichen trennen
                cut = max(satz.rfind(", ", 0, MAX_TEIL), satz.rfind("; ", 0, MAX_TEIL))
                if cut < MAX_TEIL // 3:
                    cut = satz.rfind(" ", 0, MAX_TEIL)
                if cut <= 0:
                    cut = MAX_TEIL
                teile.append(satz[:cut + 1].strip())
                satz = satz[cut + 1:].strip()
            if satz:
                teile.append(satz)
        # kurze Sätze zusammenfassen, damit der Sprachfluss natürlich bleibt
        merged = []
        for t in teile:
            if merged and len(merged[-1]) + len(t) + 1 <= MAX_TEIL // 2:
                merged[-1] += " " + t
            else:
                merged.append(t)
        for i, t in enumerate(merged):
            result.append((t, PAUSE_ABSATZ if i == len(merged) - 1 else PAUSE_SATZ))
    if result:
        result[-1] = (result[-1][0], 0.0)
    return result


def prepare():
    CACHE.mkdir(parents=True, exist_ok=True)
    if READY.is_file():
        say("OK", '{"stimmen": true}')
        return 0
    say("P", tr("5 Lade Chatterbox Multilingual (≈ 3 GB, einmalig) …"))
    # Einmal laden: holt genau die Dateien, die das Modell braucht, in den Cache – und prüft, dass es startet
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    ChatterboxMultilingualTTS.from_pretrained(device="cuda" if torch.cuda.is_available() else "cpu")
    READY.write_text(str(int(time.time())))
    say("OK", '{"stimmen": true}')
    return 0


def sprechen(args, out):
    if not READY.is_file():
        say("ERR", tr("Die Stimmen-KI ist noch nicht eingerichtet."))
        return 1
    text = Path(args.text_file).read_text(encoding="utf-8").strip()
    teile = stuecke(text)
    if not teile:
        say("ERR", tr("Bitte gib zuerst einen Text ein."))
        return 1
    import numpy as np
    import soundfile as sf
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS

    if not torch.cuda.is_available():
        say("ERR", tr("Keine NVIDIA-Grafikkarte im Container gefunden."))
        return 1
    say("P", tr("3 Lade die Stimmen-KI auf die Grafikkarte …"))
    model = ChatterboxMultilingualTTS.from_pretrained(device="cuda")
    stimme = args.stimme if args.stimme and Path(args.stimme).is_file() else None
    sprache = args.sprache if args.sprache in SPRACHEN else "de"
    seed = args.seed if args.seed >= 0 else random.randrange(2 ** 31)
    rate = model.sr
    stuecke_audio = []
    for i, (teil, pause) in enumerate(teile):
        say("P", tr("{v0} Spreche Satz {v1} von {n} …", v0=8 + int(88 * i / len(teile)), v1=i + 1, n=len(teile)))
        torch.manual_seed(seed + i)
        kwargs = {"language_id": sprache, "exaggeration": args.ausdruck, "cfg_weight": args.ruhe}
        if stimme:
            kwargs["audio_prompt_path"] = stimme
        wav = model.generate(teil, **kwargs)
        data = wav.squeeze().float().cpu().numpy().astype(np.float32)
        stuecke_audio.append(data)
        if pause > 0:
            stuecke_audio.append(np.zeros(int(pause * rate), np.float32))
    audio = np.concatenate(stuecke_audio) if stuecke_audio else np.zeros(1, np.float32)
    peak = float(np.abs(audio).max()) or 1.0
    if peak > 0.97:
        audio = audio * (0.97 / peak)
    target = out / f"{args.name}.wav"
    sf.write(str(target), audio.clip(-1, 1), rate, subtype="PCM_16")
    say("AUDIO", f"{target.name} {seed}")
    return [{"file": target.name, "seed": seed, "seconds": round(len(audio) / rate, 1)}]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare", action="store_true")
    ap.add_argument("--sprechen", action="store_true")
    ap.add_argument("--text-file", default="")
    ap.add_argument("--stimme", default="")
    ap.add_argument("--sprache", default="de")
    ap.add_argument("--ausdruck", type=float, default=0.5)
    ap.add_argument("--ruhe", type=float, default=0.5)
    ap.add_argument("--seed", type=int, default=-1)
    ap.add_argument("--out", default="/out")
    ap.add_argument("--name", default="vorlesen")
    args = ap.parse_args()
    args.ausdruck = max(0.25, min(2.0, args.ausdruck))
    args.ruhe = max(0.0, min(1.0, args.ruhe))
    try:
        if args.prepare:
            return prepare()
        if not args.sprechen or not args.text_file:
            say("ERR", tr("Bitte gib zuerst einen Text ein."))
            return 1
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        started = time.time()
        import torch
        try:
            files = sprechen(args, out)
        except torch.cuda.OutOfMemoryError:
            say("ERR", tr("Der Grafikspeicher reicht nicht. Bitte Spiele und andere KI-Programme schließen."))
            return 1
        if isinstance(files, int):
            return files
        say("P", tr("100 Fertig"))
        say("OK", json.dumps({"files": files, "seconds": int(time.time() - started)}))
        return 0
    except Exception as error:  # noqa: BLE001
        say("ERR", f"{type(error).__name__}: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
