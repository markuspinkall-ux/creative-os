"""Mini-Player: ein YouTube-Video oder einen Twitch-Stream klein nebenher schauen.

Ein schwebendes Fenster über allen anderen (anheftbar), frei verschieb- und skalierbar.
Start: Rechtsklick auf den Schreibtisch › „Mini-Player“, oder
    creative-miniplayer [Link oder Twitch-Kanal]
    creative-miniplayer --selftest
Das Video läuft im offiziellen eingebetteten Player von YouTube bzw. Twitch (nichts wird
heruntergeladen). Damit beide Player die Einbettung erlauben, bekommt die Seite die Adresse der
Gibeon-OS-Webseite als Herkunft (YouTube verlangt einen Referer, Twitch einen passenden „parent“).
"""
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
    """Adresse des offiziellen eingebetteten Players."""
    if q["art"] == "youtube":
        if q.get("video"):
            extra = f"&list={q['liste']}" if q.get("liste") else ""
            return f"https://www.youtube-nocookie.com/embed/{q['video']}?autoplay=1&rel=0&playsinline=1{extra}"
        return f"https://www.youtube-nocookie.com/embed/videoseries?list={q['liste']}&autoplay=1&rel=0"
    base = f"https://player.twitch.tv/?parent={PARENT}&autoplay=true&muted=false"
    return base + (f"&video=v{q['vod']}" if q.get("vod") else f"&channel={q['kanal']}")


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


def kwin_oben(an):
    """KWin bitten, das Fenster über allen anderen zu halten (unter Wayland darf ein Programm das
    nicht selbst) und es aus Taskleiste/Fensterwechsel herauszuhalten, solange es angeheftet ist."""
    code = (
        "for (const w of workspace.windowList()) {\n"
        f"    if (w.pid !== {os.getpid()} || !w.normalWindow) continue;\n"
        f"    w.keepAbove = {'true' if an else 'false'};\n"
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
    from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
    from PySide6.QtGui import QGuiApplication, QIcon
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle
    try:
        from PySide6.QtWebEngineQuick import QtWebEngineQuick
        QtWebEngineQuick.initialize()
    except Exception as exc:  # noqa: BLE001
        print(f"Mini-Player: kein eingebauter Browser ({exc})")
        return 1

    class Player(QObject):
        changed = Signal()

        def __init__(self):
            super().__init__()
            self._cfg = lade_einstellungen()
            self._html = ""
            self._titel = ""
            start = next((a for a in sys.argv[1:] if not a.startswith("-")), "") or self._cfg.get("zuletzt", "")
            if start:
                self.oeffnen(start)

        html = Property(str, lambda self: self._html, notify=changed)
        titel = Property(str, lambda self: self._titel, notify=changed)
        herkunft = Property(str, lambda self: HERKUNFT, constant=True)
        angeheftet = Property(bool, lambda self: self._cfg.get("angeheftet", True), notify=changed)
        breite = Property(int, lambda self: int(self._cfg.get("w", 480)), constant=True)
        hoehe = Property(int, lambda self: int(self._cfg.get("h", 300)), constant=True)

        @Slot(str, result=bool)
        def oeffnen(self, text):
            q = quelle(text)
            if not q:
                return False
            self._html = seite(q)
            self._titel = ("YouTube" if q["art"] == "youtube"
                           else "Twitch · " + q.get("kanal", tr("Video")))
            self._cfg["zuletzt"] = text.strip()
            speichere_einstellungen(self._cfg)
            self.changed.emit()
            return True

        @Slot(bool)
        def anheften(self, an):
            self._cfg["angeheftet"] = bool(an)
            speichere_einstellungen(self._cfg)
            kwin_oben(an)
            self.changed.emit()

        @Slot()
        def fensterBereit(self):
            QTimer.singleShot(300, lambda: kwin_oben(self._cfg.get("angeheftet", True)))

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
    engine.rootContext().setContextProperty("player", player)
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "MiniPlayer.qml")))
    if not engine.rootObjects():
        return 1
    if "--selftest" in sys.argv:
        app.processEvents()
        return 0
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
