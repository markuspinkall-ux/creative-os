"""Einstellungen von Deck: ~/.config/creative-deck/config.json

Ein Profil für alle Stream Decks: Seiten mit Tasten (Nummer → Taste). Jede Taste hat
Beschriftung, Symbol, Hintergrundfarbe und eine Aktion. Der Hintergrunddienst liest die
Datei neu, sobald der Editor sie speichert.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import copy
import json
import os
from pathlib import Path

# Bekannte Modelle: Spalten, Zeilen (für die Vorschau ohne angestecktes Gerät)
MODELS = {
    "Stream Deck MK.2": (5, 3),
    "Stream Deck Original": (5, 3),
    "Stream Deck XL": (8, 4),
    "Stream Deck Mini": (3, 2),
    "Stream Deck +": (4, 2),
    "Stream Deck Neo": (4, 2),
}
DEFAULT_MODEL = "Stream Deck MK.2"


def config_dir():
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "creative-deck"


def config_path():
    return config_dir() / "config.json"


def status_path():
    base = os.environ.get("XDG_RUNTIME_DIR") or str(Path.home() / ".cache")
    return Path(base) / "creative-deck" / "status.json"


def _key(text, symbol, aktion, farbe=""):
    return {"text": text, "symbol": symbol, "farbe": farbe, "aktion": aktion}


def default_config():
    """Erste Einrichtung: sinnvolle Beispiel-Tasten, die man sofort ausprobieren kann."""
    start = {
        "0": _key(tr("Dateien"), "app:creative-files.desktop", {"typ": "app", "app": "creative-files.desktop"}),
        "1": _key("Browser", "app:creative-browser.desktop", {"typ": "app", "app": "creative-browser.desktop"}),
        "2": _key("Terminal", "glyph:terminal", {"typ": "app", "app": "org.kde.konsole.desktop"}),
        "3": _key(tr("Bildschirm-foto"), "glyph:screenshot", {"typ": "tasten", "tasten": "print"}),
        "4": _key("Studio", "glyph:broadcast", {"typ": "seite", "seite": 1}, "#2b3550"),
        "5": _key(tr("Zurück"), "glyph:prev", {"typ": "medien", "was": "zurueck"}),
        "6": _key("", "glyph:play", {"typ": "medien", "was": "play-pause"}),
        "7": _key(tr("Weiter"), "glyph:next", {"typ": "medien", "was": "weiter"}),
        "8": _key(tr("Leiser"), "glyph:speaker", {"typ": "lautstaerke", "was": "leiser"}),
        "9": _key(tr("Lauter"), "glyph:volume", {"typ": "lautstaerke", "was": "lauter"}),
        "10": _key(tr("Ton aus"), "glyph:volume-off", {"typ": "lautstaerke", "was": "stumm"}),
        "11": _key(tr("Mikro aus"), "glyph:mic", {"typ": "mikrofon"}),
        "12": _key(tr("Kopieren"), "glyph:copy", {"typ": "tasten", "tasten": "ctrl+c"}),
        "13": _key(tr("Einfügen"), "glyph:paste", {"typ": "tasten", "tasten": "ctrl+v"}),
        "14": _key(tr("Sperren"), "glyph:lock", {"typ": "tasten", "tasten": "meta+l"}),
    }
    studio = studio_page()
    return {
        "version": 1,
        "helligkeit": 70,
        "aus_nach_min": 0,
        "obs": {"host": "localhost", "port": 4455, "passwort": ""},
        "seiten": [{"name": "Start", "tasten": start}, {"name": "Studio", "tasten": studio}],
        "letztes_geraet": {"modell": DEFAULT_MODEL, "spalten": 5, "zeilen": 3},
    }


def studio_page():
    """Seite für Studio (Gibeon): Live, Aufnahme, Szenen 1–3, nächste Szene, Mikro und Desktop-Ton."""
    return {
        "0": _key(tr("Zurück"), "glyph:back", {"typ": "zurueck"}),
        "1": _key("Live", "glyph:broadcast", {"typ": "studio", "was": "live"}, "#5a2a32"),
        "2": _key(tr("Aufnahme"), "glyph:video", {"typ": "studio", "was": "aufnahme"}, "#2b3550"),
        "3": _key(tr("Mikro"), "glyph:mic", {"typ": "studio", "was": "mikrofon"}),
        "4": _key(tr("Desktop-Ton"), "glyph:volume", {"typ": "studio", "was": "desktop"}),
        "5": _key(tr("Szene 1"), "glyph:screen-tool", {"typ": "studio", "was": "szene", "name": "1"}),
        "6": _key(tr("Szene 2"), "glyph:screen-tool", {"typ": "studio", "was": "szene", "name": "2"}),
        "7": _key(tr("Szene 3"), "glyph:screen-tool", {"typ": "studio", "was": "szene", "name": "3"}),
        "8": _key(tr("Nächste Szene"), "glyph:next", {"typ": "studio", "was": "naechste"}),
    }


def old_obs_page():
    """Die frühere OBS-Beispielseite – unverändert übernommen wird sie zur Studio-Seite."""
    return {
        "0": _key(tr("Zurück"), "glyph:back", {"typ": "zurueck"}),
        "1": _key(tr("Aufnahme"), "glyph:video", {"typ": "obs", "was": "aufnahme"}, "#5a2a32"),
        "2": _key("Stream", "glyph:broadcast", {"typ": "obs", "was": "stream"}, "#2b3550"),
        "3": _key("Replay", "glyph:save", {"typ": "obs", "was": "replay"}),
        "4": _key(tr("Mikro"), "glyph:mic", {"typ": "obs", "was": "stumm", "name": tr("Mikrofon/AUX")}),
        "5": _key(tr("Szene 1"), "glyph:screen-tool", {"typ": "obs", "was": "szene", "name": tr("Szene")}),
    }


def _clean(cfg):
    base = default_config()
    if not isinstance(cfg, dict):
        return base
    out = copy.deepcopy(base)
    for k in ("helligkeit", "aus_nach_min", "letztes_geraet"):
        if k in cfg:
            out[k] = cfg[k]
    if isinstance(cfg.get("obs"), dict):
        out["obs"].update(cfg["obs"])
    seiten = cfg.get("seiten")
    if isinstance(seiten, list) and seiten:
        out["seiten"] = [
            {"name": str(s.get("name") or tr("Seite {v0}", v0=i + 1)),
             "tasten": {str(k): v for k, v in (s.get("tasten") or {}).items() if isinstance(v, dict)}}
            for i, s in enumerate(seiten) if isinstance(s, dict)
        ] or base["seiten"]
    try:
        out["helligkeit"] = max(0, min(100, int(out["helligkeit"])))
        out["aus_nach_min"] = max(0, int(out["aus_nach_min"]))
    except (TypeError, ValueError):
        out["helligkeit"], out["aus_nach_min"] = 70, 0
    return out


def _to_creative_browser(cfg):
    """Tasten, die Brave starten, auf den Browser umstellen (einmalig beim Laden)."""
    for seite in cfg["seiten"]:
        for key in seite["tasten"].values():
            a = key.get("aktion") or {}
            if a.get("typ") == "app" and a.get("app") == "brave-browser.desktop":
                a["app"] = "creative-browser.desktop"
                if key.get("symbol") == "app:brave-browser.desktop":
                    key["symbol"] = "app:creative-browser.desktop"
                if key.get("text") in ("Brave", "Brave Browser"):
                    key["text"] = "Browser"
    return cfg


def _to_studio(cfg):
    """Unveränderte OBS-Beispielseite (aus der ersten Einrichtung) auf Studio umstellen."""
    for i, seite in enumerate(cfg["seiten"]):
        if seite["name"] == "OBS" and seite["tasten"] == old_obs_page():
            seite["name"], seite["tasten"] = "Studio", studio_page()
            for other in cfg["seiten"]:
                for key in other["tasten"].values():
                    a = key.get("aktion") or {}
                    if a.get("typ") == "seite" and a.get("seite") == i and key.get("text") == "OBS":
                        key["text"] = "Studio"
    return cfg


def load():
    try:
        return _to_studio(_to_creative_browser(_clean(json.loads(config_path().read_text(encoding="utf-8")))))
    except (OSError, ValueError):
        return default_config()


def save(cfg):
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def mtime():
    try:
        return config_path().stat().st_mtime_ns
    except OSError:
        return 0


def read_status():
    try:
        return json.loads(status_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_status(status):
    path = status_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass
