"""Was eine Taste tut. Seitenwechsel und Helligkeit erledigt der Dienst selbst (deck_actions)."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import os
import shutil
import subprocess

from . import apps, obs, studio
from .keys import Keyboard, german

# Typ → (Name im Editor, Beschreibung)
TYPES = [
    ("app", tr("Programm starten")),
    ("befehl", tr("Befehl ausführen")),
    ("webseite", tr("Webseite öffnen")),
    ("tasten", tr("Tastenkürzel")),
    ("text", tr("Text einfügen")),
    ("medien", tr("Musik & Video")),
    ("lautstaerke", tr("Lautstärke")),
    ("mikrofon", tr("Mikrofon stumm")),
    ("studio", tr("Studio (Gibeon)")),
    ("sound", tr("Ton abspielen")),
    ("seite", tr("Seite öffnen")),
    ("zurueck", tr("Zurück")),
    ("helligkeit", tr("Helligkeit")),
    ("keine", tr("Nichts")),
]
# „OBS Studio“ (obs-websocket) gibt es nicht mehr zur Auswahl – vorhandene Tasten funktionieren weiter
TYPE_NAMES = dict(TYPES + [("obs", "OBS Studio")])
DECK_ACTIONS = ("seite", "zurueck", "helligkeit")

MEDIA = {"play-pause": "playpause", "weiter": "next", "zurueck": "previous", "stopp": "stop"}
MEDIA_NAMES = {"play-pause": tr("Abspielen/Pause"), "weiter": tr("Nächster Titel"), "zurueck": tr("Voriger Titel"),
               "stopp": tr("Stopp")}
VOLUME_NAMES = {"lauter": tr("Lauter"), "leiser": tr("Leiser"), "stumm": tr("Ton aus/an")}
OBS_NAMES = {"aufnahme": tr("Aufnahme starten/stoppen"), "stream": tr("Stream starten/stoppen"),
             "pause": tr("Aufnahme pausieren"), "replay": tr("Replay speichern"), "replay-an": tr("Replay-Puffer an/aus"),
             "szene": tr("Szene wechseln"), "stumm": tr("Quelle stumm/laut")}
BRIGHT_NAMES = {"hoch": tr("Heller"), "runter": tr("Dunkler")}


def describe(action, pages=()):
    """Kurze Beschreibung für den Editor."""
    a = action or {}
    t = a.get("typ", "keine")
    if t == "app":
        return tr("Startet ") + apps.name_of(a.get("app", "")) if a.get("app") else tr("Programm wählen")
    if t == "befehl":
        return a.get("befehl") or tr("Befehl eintragen")
    if t == "webseite":
        return a.get("url") or tr("Adresse eintragen")
    if t == "tasten":
        return german(a.get("tasten", "")) or tr("Kürzel aufnehmen")
    if t == "text":
        return (a.get("text") or tr("Text eintragen"))[:40]
    if t == "medien":
        return MEDIA_NAMES.get(a.get("was"), "")
    if t == "lautstaerke":
        return VOLUME_NAMES.get(a.get("was"), "")
    if t == "mikrofon":
        return tr("Mikrofon stumm/an")
    if t == "studio":
        extra = f" „{a.get('name')}“" if a.get("name") and a.get("was") == "szene" else ""
        return studio.NAMES.get(a.get("was"), "Studio") + extra
    if t == "obs":
        extra = f" „{a.get('name')}“" if a.get("name") and a.get("was") in ("szene", "stumm") else ""
        return OBS_NAMES.get(a.get("was"), "OBS") + extra
    if t == "sound":
        return (a.get("datei") or "Ton wählen").rsplit("/", 1)[-1]
    if t == "seite":
        i = a.get("seite", 0)
        return tr("Öffnet „") + pages[i] + "“" if isinstance(i, int) and 0 <= i < len(pages) else tr("Seite wählen")
    if t == "zurueck":
        return tr("Zur vorigen Seite")
    if t == "helligkeit":
        return BRIGHT_NAMES.get(a.get("was"), "")
    return tr("Keine Aktion")


def _clean_env():
    """Umgebung für gestartete Programme: nichts vom unsichtbaren Dienst weitergeben."""
    env = dict(os.environ)
    if env.get("QT_QPA_PLATFORM") == "offscreen":
        env.pop("QT_QPA_PLATFORM")
    for key in ("PYTHONPATH", "QT_QUICK_BACKEND"):
        env.pop(key, None)
    return env


def _spawn(argv):
    try:
        subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True, env=_clean_env())
        return True
    except OSError:
        return False


class Runner:
    """Führt Aktionen aus (im Dienst und für „Taste testen“ im Editor)."""

    def __init__(self):
        self.keyboard = Keyboard()

    def run(self, action, cfg):
        """Gibt "" (ok) oder eine Fehlermeldung zurück."""
        a = action or {}
        t = a.get("typ", "keine")
        try:
            if t == "app":
                path, _entry = apps.find(a.get("app", ""))
                if not path:
                    return tr("Programm nicht gefunden")
                return "" if _spawn(["gio", "launch", str(path)]) else tr("Programm ließ sich nicht starten")
            if t == "befehl":
                cmd = (a.get("befehl") or "").strip()
                return "" if cmd and _spawn(["sh", "-c", cmd]) else tr("Kein Befehl")
            if t == "webseite":
                url = (a.get("url") or "").strip()
                if url and "://" not in url:
                    url = "https://" + url
                # im Browser öffnen (sonst im eingestellten Standardbrowser)
                opener = ["creative-browser", url] if shutil.which("creative-browser") else ["xdg-open", url]
                return "" if url and _spawn(opener) else tr("Keine Adresse")
            if t == "tasten":
                return "" if self.keyboard.press(a.get("tasten", "")) else self.keyboard.error
            if t == "text":
                return "" if self.keyboard.paste_text(a.get("text", "")) else self.keyboard.error
            if t == "medien":
                return "" if self.keyboard.press(MEDIA.get(a.get("was"), "playpause")) else self.keyboard.error
            if t == "lautstaerke":
                return self._volume(a.get("was"))
            if t == "mikrofon":
                return "" if _spawn(["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle"]) else "wpctl fehlt"
            if t == "studio":
                studio.run(a.get("was", "live"), a.get("name", ""))
                return ""
            if t == "obs":
                obs.run(cfg.get("obs") or {}, a.get("was", "aufnahme"), a.get("name", ""))
                return ""
            if t == "sound":
                player = shutil.which("pw-play") or shutil.which("paplay")
                if not player or not a.get("datei"):
                    return tr("Kein Ton gewählt")
                return "" if _spawn([player, a["datei"]]) else tr("Ton ließ sich nicht abspielen")
        except (obs.ObsError, studio.StudioError) as exc:
            return str(exc)
        except (OSError, KeyError, ValueError) as exc:
            return str(exc)
        return ""

    def _volume(self, was):
        # Lautstärketasten: KDE zeigt dabei die gewohnte Anzeige; ohne virtuelle Tastatur über wpctl
        key = {"lauter": "volumeup", "leiser": "volumedown", "stumm": "mute"}.get(was)
        if key and self.keyboard.press(key):
            return ""
        args = {"lauter": ["set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "5%+"],
                "leiser": ["set-volume", "@DEFAULT_AUDIO_SINK@", "5%-"],
                "stumm": ["set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"]}.get(was)
        return "" if args and _spawn(["wpctl"] + args) else tr("Lautstärke ließ sich nicht ändern")
