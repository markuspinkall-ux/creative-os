"""Einstellungen der Shell.

Gelesen wird ~/.config/creative-os/shell.json. Fehlt die Datei oder ist sie
kaputt, gelten die Standardwerte – die Shell startet also immer.
"""

import json
import os
from pathlib import Path

# Jede angeheftete App ist eine Liste von Kandidaten: die erste .desktop-Datei,
# die auf dem System existiert, wird verwendet. So funktioniert die Taskleiste
# auch, solange z. B. der eigene Dateimanager noch nicht installiert ist.
DEFAULTS = {
    # Eigenes Hintergrundbild: Pfad zu einer Bild-Datei oder „szene:<name>“, leer = Standard „Welle“
    "wallpaper": "",
    "wallpaperAnimated": True,     # mitgelieferte Hintergründe bewegen sich (Lichtbänder, Rakete, Sterne)
    # Leistungsanzeige (CPU, Speicher …) oben rechts auf dem Schreibtisch
    "desktopStats": True,
    "desktopWidgetRSS": {},
    "desktopWidgetWeather": {},
    # Aurora-Widgets: Kalender (eigene iCal-Adressen) und Börse (Kürzel wie ^GDAXI, AAPL, BTC-EUR)
    "desktopWidgetCalendar": {},
    "desktopWidgetStocks": {},
    # Kino-Widget: eigener TMDB-API-Schlüssel (value), aktuelle Kinofilme und Filmsuche
    "desktopWidgetMovies": {},
    "desktopStatsPosition": [],
    "desktopExtras": {},
    "desktopWidgetScreens": {},
    "desktopIconScreens": {},
    # Platz der Schreibtisch-Symbole je Monitor: {Monitor: {Pfad: [Spalte, Zeile]}}
    "desktopIconCells": {},
    # Musik-Visualizer hinter der Taskleiste
    "taskbarVisualizer": True,
    "livingWallpaper": True,
    "visualizerOpacity": 0.1,
    # Interpret und Titel des laufenden Liedes mittig in der Taskleiste
    "taskbarNowPlaying": True,
    "trayOffen": False,              # Tray-Kapsel in der Taskleiste aufgeklappt?
    "trayPosition": "taskleiste",    # Systemtray: „taskleiste“ (Standard seit Aurora, vor dem Profilbild) oder „oben“
    "startMenuStyle": "kategorien",  # Startmenü: „kategorien“ (Standard), „alphabet“ (A–Z), „kacheln“
    "startMenuQuick": "symbole",     # Schnellstart unter der Suche: „symbole“, „kacheln“ oder „chips“
    "loginSound": True,
    # Ablage oben mittig auf dem Schreibtisch (Verknüpfungen, wie das Dock bei macOS)
    "desktopShelf": True,
    "shelf": [],
    "hiddenStartApps": [],
    "startMenuLayout": {},      # eigene Ordnung aus dem Startmenü-Editor (startlayout.py)
    # Startmenü › „Angeheftet“ (Rechtsklick › An Start anheften). Solange startPinsSet falsch ist,
    # zeigt es den Schnellstart (Dateien, Terminal …) und die Apps der Taskleiste.
    "startPins": [],
    "startPinsSet": False,
    # Eigene Auswahl der Taskleisten-Programme (Startmenü › Rechtsklick › An Taskleiste anheften).
    # Solange taskbarAppsSet falsch ist, gilt die Grundausstattung aus "pinned".
    "taskbarApps": [],
    "taskbarAppsSet": False,
    # Taskleiste nach Nutzung sortieren: meistgenutzte App vorne. Umsortiert wird nur beim
    # Anmelden (Shell-Start), damit nichts unter der Maus wegspringt.
    "taskbarSortByUse": True,
    # Beschriftung der Schreibtisch-Symbole: "kasten" (abgerundetes, leicht durchsichtiges Kästchen) oder "schatten"
    "desktopLabels": "kasten",
    # Nutzung je App: {"desktop-id": [Punkte, Zeitstempel]} – Punkte verfallen (Halbwertszeit 14 Tage)
    "appUsage": {},
    # Position der Ablage (Anteil der freien Fläche 0…1; -1 = oben mittig)
    "shelfX": -1.0,
    "shelfY": -1.0,
    "pinned": [
        {
            "icon": "files",
            "candidates": [
                "creative-files.desktop",
                "org.kde.dolphin.desktop",
                "org.gnome.Nautilus.desktop",
            ],
        },
        {
            "icon": "browser",
            "candidates": [
                "creative-browser.desktop",
                "firefox.desktop",
                "org.mozilla.firefox.desktop",
            ],
        },
        {
            "icon": "terminal",
            "candidates": [
                "creative-terminal.desktop",
                "org.kde.konsole.desktop",
                "org.gnome.Ptyxis.desktop",
                "foot.desktop",
            ],
        },
        # KI-Assistenten und WhatsApp als eigene Fenster (Web-Apps im Browser).
        # "match": so heißen ihre Fenster bei KWin – damit der Punkt unter
        # dem Symbol erscheint, wenn das Fenster offen ist.
        {
            "icon": "claude",
            "candidates": ["creative-claude.desktop"],
            "match": ["creative-claude", "brave-claude.ai"],
        },
        {
            "icon": "whatsapp",
            "candidates": ["creative-whatsapp.desktop"],
            "match": ["creative-whatsapp", "brave-web.whatsapp.com"],
        },
    ],
}


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "creative-os"


def load() -> dict:
    data = json.loads(json.dumps(DEFAULTS))  # tiefe Kopie
    path = config_dir() / "shell.json"
    try:
        with path.open(encoding="utf-8") as fh:
            user = json.load(fh)
        if isinstance(user, dict):
            for key, value in user.items():
                if key in data and type(value) is type(data[key]):
                    data[key] = value
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as exc:
        print(f"creative-shell: {path} wird ignoriert ({exc})")
    return data


def set_value(key, value):
    """Einen Wert in shell.json ändern, ohne den Rest anzufassen."""
    path = config_dir() / "shell.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data[key] = value
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
        return True
    except OSError as exc:
        print(f"creative-shell: {path} nicht gespeichert ({exc})")
        return False
