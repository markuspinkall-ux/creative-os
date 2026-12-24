"""Mini-Player: ein YouTube-Video oder einen Twitch-Stream klein nebenher schauen.

Ein schwebendes Fenster über allen anderen (anheftbar), frei verschieb- und skalierbar.
Ein- und ausgeschaltet wird er wie jedes Widget unter „Widgets“ (Schalter „Mini-Player“): Die Shell
startet ihn dann (auch nach jeder Anmeldung), und er beendet sich von selbst, sobald der Schalter
aus ist. Das Schließen-Kreuz schaltet das Widget aus. Es läuft immer nur ein Mini-Player.
Design und Akzentfarbe folgen der Systemsteuerung sofort (look.conf wird beobachtet).
    creative-miniplayer [Link oder Twitch-Kanal]
    creative-miniplayer --selftest
Das Video läuft im offiziellen eingebetteten Player von YouTube bzw. Twitch (nichts wird
heruntergeladen). Damit beide Player die Einbettung erlauben, bekommt die Seite die Adresse der
Gibeon-OS-Webseite als Herkunft (YouTube verlangt einen Referer, Twitch einen passenden „parent“).
"""
import fcntl
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

HERE = Path(__file__).resolve().parent
HERKUNFT = "https://markuspinkall-ux.github.io/"
PARENT = urlparse(HERKUNFT).hostname
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "creative-os" / "miniplayer.json"

# Chat läuft als normale Webseite (twitch.tv / youtube.com) – mit einer üblichen Browser-Kennung,
# sonst lehnen die Anmeldeseiten den eingebauten Browser ab.
BROWSER_KENNUNG = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/130.0.0.0 Safari/537.36")

_YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_KANAL = re.compile(r"^[A-Za-z0-9_]{2,25}$")


def quelle(text):
    """Link oder Name → {"art": "youtube"|"twitch", ...} oder None.

    YouTube: watch?v=, youtu.be/, /live/, /shorts/, /embed/, Playlists (list=), nackte Video-ID.
    Twitch: twitch.tv/kanal, twitch.tv/videos/123, „twitch:kanal“ oder ein einfacher Kanalname."""
    t = (text or "").strip()
    if not t:
        return None
    if _YT_ID.match(t) and not t.isalpha():
        return {"art": "youtube", "video": t}
    if t.lower().startswith("twitch:"):
        name = t.split(":", 1)[1].strip()
        return {"art": "twitch", "kanal": name.lower()} if _KANAL.match(name) else None
    if _KANAL.match(t):
        return {"art": "twitch", "kanal": t.lower()}
    if "://" not in t:
        t = "https://" + t
    u = urlparse(t)
    host = (u.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    teile = [p for p in u.path.split("/") if p]
    q = parse_qs(u.query)
    if host in ("youtube.com", "music.youtube.com", "youtube-nocookie.com"):
        video = (q.get("v") or [""])[0]
        if not video and len(teile) >= 2 and teile[0] in ("live", "shorts", "embed", "v"):
            video = teile[1]
        liste = (q.get("list") or [""])[0]
        if video and _YT_ID.match(video):
            return {"art": "youtube", "video": video, **({"liste": liste} if liste else {})}
        if liste:
            return {"art": "youtube", "liste": liste}
        return None
    if host == "youtu.be" and teile and _YT_ID.match(teile[0]):
        return {"art": "youtube", "video": teile[0]}
    if host in ("twitch.tv", "player.twitch.tv"):
        if host == "player.twitch.tv":
            kanal = (q.get("channel") or [""])[0]
            return {"art": "twitch", "kanal": kanal.lower()} if _KANAL.match(kanal) else None
        if len(teile) >= 2 and teile[0] == "videos" and teile[1].isdigit():
            return {"art": "twitch", "vod": teile[1]}
        if teile and _KANAL.match(teile[0]):
            return {"art": "twitch", "kanal": teile[0].lower()}
    return None


def einbettung(q):
    """Adresse des offiziellen eingebetteten Players – startet erst, wenn man auf Play drückt."""
    if q["art"] == "youtube":
        if q.get("video"):
            extra = f"&list={q['liste']}" if q.get("liste") else ""
            return f"https://www.youtube-nocookie.com/embed/{q['video']}?autoplay=0&rel=0&playsinline=1{extra}"
        return f"https://www.youtube-nocookie.com/embed/videoseries?list={q['liste']}&autoplay=0&rel=0"
    base = f"https://player.twitch.tv/?parent={PARENT}&autoplay=false&muted=false"
    return base + (f"&video=v{q['vod']}" if q.get("vod") else f"&channel={q['kanal']}")


def chat_adresse(q):
    """Chat zum Video/Stream unter dem Player – oder "" (Twitch-Videos und Playlists haben keinen Live-Chat).
    Twitch: der Pop-out-Chat des Kanals (mit „Anmelden“). YouTube: der Live-Chat; bei Videos ohne
    Livestream zeigt YouTube dort selbst, dass es keinen Chat gibt."""
    if not q:
        return ""
    if q["art"] == "twitch":
        return f"https://www.twitch.tv/popout/{q['kanal']}/chat?popout=" if q.get("kanal") else ""
    return f"https://www.youtube.com/live_chat?is_popout=1&v={q['video']}" if q.get("video") else ""


def seite(q):
    """HTML für die Web-Ansicht: der Player füllt das ganze Fenster."""
    src = html.escape(einbettung(q), quote=True)
    return ("<!doctype html><html><head><meta charset='utf-8'>"
            "<meta name='referrer' content='strict-origin-when-cross-origin'>"
            "<style>html,body{margin:0;height:100%;background:#000;overflow:hidden}"
            "iframe{border:0;width:100%;height:100%;display:block}</style></head><body>"
            f"<iframe src='{src}' allow='autoplay; encrypted-media; picture-in-picture; fullscreen' "
            "allowfullscreen></iframe></body></html>")


def lade_einstellungen():
    try:
        d = json.loads(CONFIG.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def speichere_einstellungen(d):
    try:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        tmp = CONFIG.with_suffix(".neu")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(CONFIG)
    except OSError:
        pass


def widget_an():
    """Schalter „Mini-Player“ unter Widgets (shell.json › desktopExtras › miniplayerEnabled)."""
    try:
        from . import config
        return bool(config.load()["desktopExtras"].get("miniplayerEnabled", False))
    except Exception:  # noqa: BLE001
        return False


def widget_aus():
    """Schließen-Kreuz: das Widget ausschalten – über die Shell (damit „Widgets“ es gleich zeigt),
    sonst direkt in shell.json."""
    try:
        from PySide6.QtDBus import QDBusConnection, QDBusInterface
        from .dbus_service import PATH, SERVICE
        bus = QDBusInterface(SERVICE, PATH, SERVICE, QDBusConnection.sessionBus())
        bus.setTimeout(1500)
        if bus.isValid():
            reply = bus.call("setWidgetEnabled", "miniplayer", False)
            if reply.arguments() and reply.arguments()[0] == "":
                return
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import config
        extras = {**config.load()["desktopExtras"], "miniplayerEnabled": False}
        config.set_value("desktopExtras", extras)
    except Exception:  # noqa: BLE001
        pass


_SPERRE = None


def einzige_instanz():
    """True, wenn noch kein Mini-Player läuft (Sperrdatei bleibt bis zum Ende offen)."""
    global _SPERRE
    runtime = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
    try:
        _SPERRE = open(Path(runtime) / f"gibeon-miniplayer-{os.getuid()}.lock", "w")
        fcntl.flock(_SPERRE, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def kwin_widget():
    """Wie die übrigen Widgets: KWin hält das Fenster auf dem Schreibtisch – unter allen anderen
    Fenstern, nicht in Taskleiste und Fensterwechsel (unter Wayland darf ein Programm das nicht selbst)."""
    code = (
        "for (const w of workspace.windowList()) {\n"
        f"    if (w.pid !== {os.getpid()} || !w.normalWindow) continue;\n"
        "    w.keepAbove = false;\n"
        "    w.keepBelow = true;\n"
        "    w.skipTaskbar = true;\n"
        "    w.skipSwitcher = true;\n"
        "    w.skipPager = true;\n"
        "}\n"
    )
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, prefix="gibeon-miniplayer-") as fh:
            fh.write(code)
            pfad = fh.name
        call = ["gdbus", "call", "--session", "--dest", "org.kde.KWin"]
        out = subprocess.run(call + ["--object-path", "/Scripting", "--method",
                                     "org.kde.kwin.Scripting.loadScript", pfad, f"gibeon-miniplayer-{os.getpid()}"],
                             capture_output=True, text=True, timeout=3).stdout
        m = re.search(r"\((\d+),?\)", out)
        if m:
            subprocess.run(call + ["--object-path", f"/Scripting/Script{m.group(1)}", "--method",
                                   "org.kde.kwin.Script.run"], capture_output=True, timeout=3)
            subprocess.run(call + ["--object-path", "/Scripting", "--method",
                                   "org.kde.kwin.Scripting.unloadScript", f"gibeon-miniplayer-{os.getpid()}"],
                           capture_output=True, timeout=3)
        os.unlink(pfad)
    except (OSError, subprocess.SubprocessError):
        pass


def main():
    test = "--selftest" in sys.argv
    if not test and not einzige_instanz():
        return 0                                  # läuft schon (z. B. nach einem Neustart der Shell)
    from PySide6.QtCore import QFileSystemWatcher, QObject, Property, QTimer, QUrl, Signal, Slot
    from PySide6.QtGui import QGuiApplication, QIcon
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle
    try:
        from PySide6.QtWebEngineQuick import QtWebEngineQuick
        QtWebEngineQuick.initialize()
    except Exception as exc:  # noqa: BLE001
        print(f"Mini-Player: kein eingebauter Browser ({exc})")
        return 1

    from . import look as _look

    class Player(QObject):
        changed = Signal()
        lookChanged = Signal()
        beenden = Signal()

        def __init__(self):
            super().__init__()
            self._cfg = lade_einstellungen()
            self._html = ""
            self._titel = ""
            self._chat = ""
            self._look = _look.read()
            self._an = widget_an()
            # Akzentfarbe/Design geändert oder Widget ausgeschaltet? (Systemsteuerung, Widgets)
            cfg_dir = Path(CONFIG).parent
            cfg_dir.mkdir(parents=True, exist_ok=True)
            self._watch = QFileSystemWatcher([str(cfg_dir)], self)
            self._watch.directoryChanged.connect(lambda _p: self._pruefen.start())
            self._pruefen = QTimer(self)
            self._pruefen.setSingleShot(True)
            self._pruefen.setInterval(200)
            self._pruefen.timeout.connect(self.einstellungen_pruefen)
            start = next((a for a in sys.argv[1:] if not a.startswith("-")), "") or self._cfg.get("zuletzt", "")
            if start:
                self.oeffnen(start)

        def einstellungen_pruefen(self):
            neu = _look.read()
            if neu != self._look:
                self._look = neu
                self.lookChanged.emit()
            an = widget_an()
            if self._an and not an:               # unter „Widgets“ ausgeschaltet
                self.beenden.emit()
            self._an = an

        design = Property(str, lambda self: self._look[0], notify=lookChanged)
        akzent = Property(str, lambda self: self._look[1], notify=lookChanged)
        html = Property(str, lambda self: self._html, notify=changed)
        titel = Property(str, lambda self: self._titel, notify=changed)
        herkunft = Property(str, lambda self: HERKUNFT, constant=True)
        breite = Property(int, lambda self: int(self._cfg.get("w", 540)), constant=True)
        hoehe = Property(int, lambda self: int(self._cfg.get("h", 360)), constant=True)
        chatUrl = Property(str, lambda self: self._chat, notify=changed)
        chatAn = Property(bool, lambda self: bool(self._cfg.get("chat", True)), notify=changed)
        browserKennung = Property(str, lambda self: BROWSER_KENNUNG, constant=True)

        @Slot()
        def chatUmschalten(self):
            self._cfg["chat"] = not bool(self._cfg.get("chat", True))
            speichere_einstellungen(self._cfg)
            self.changed.emit()

        @Slot(str, result=bool)
        def oeffnen(self, text):
            q = quelle(text)
            if not q:
                return False
            self._html = seite(q)
            self._chat = chat_adresse(q)
            self._titel = ("YouTube" if q["art"] == "youtube"
                           else "Twitch · " + q.get("kanal", tr("Video")))
            self._cfg["zuletzt"] = text.strip()
            speichere_einstellungen(self._cfg)
            self.changed.emit()
            return True

        @Slot()
        def fensterBereit(self):
            QTimer.singleShot(300, kwin_widget)
            QTimer.singleShot(1500, kwin_widget)     # falls KWin das Fenster erst später kennt

        @Slot()
        def schliessen(self):
            self._an = False
            widget_aus()
            self.beenden.emit()

        @Slot(int, int)
        def groesse(self, w, h):
            self._cfg["w"], self._cfg["h"] = int(w), int(h)
            speichere_einstellungen(self._cfg)

    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Mini-Player")
    app.setOrganizationName("Creative OS")
    app.setDesktopFileName("creative-miniplayer")
    app.setWindowIcon(QIcon.fromTheme("multimedia-player"))
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(HERE / "qml"))
    player = Player()
    player.beenden.connect(app.quit)
    engine.rootContext().setContextProperty("player", player)
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "MiniPlayer.qml")))
    if not engine.rootObjects():
        return 1
    if test:
        app.processEvents()
        return 0
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
