"""Startpunkt: `creative-settings [--page netzwerk|vpn|apps|bildschirme|ton|drucker|darstellung|updates|system]`."""

import argparse
import signal
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHELL_DIRS = [HERE.parent.parent / "shell", Path("/usr/lib/creative-shell")]
for d in SHELL_DIRS:
    if (d / "creative_shell").is_dir():
        sys.path.insert(0, str(d))
        break

from PySide6.QtCore import QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QFont, QGuiApplication, QIcon  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402

from creative_shell.network import NetworkModel  # noqa: E402
from creative_shell.vpn import VpnModel  # noqa: E402
from creative_shell.session import SessionModel  # noqa: E402
from creative_shell.region import RegionConsent  # noqa: E402

from .apps import AppsModel  # noqa: E402
from .software_entfernen import SoftwareRemovalModel  # noqa: E402
from .iso_erstellen import IsoMaker  # noqa: E402
from .displays import DisplayModel  # noqa: E402
from .backup import BackupModel  # noqa: E402
from .cleanup import CleanupModel  # noqa: E402
from .ki_updates import KiUpdatesModel  # noqa: E402
from .remote import RemoteModel  # noqa: E402
from .gpu import GpuModel  # noqa: E402
from .luefter import LuefterModel  # noqa: E402
from .nachtlicht import NachtlichtModel  # noqa: E402
from .google_drive import GoogleDriveModel
from .gibeon_server import GibeonServerModel
from .drives import DrivesModel  # noqa: E402
from .server import ServerModel  # noqa: E402
from .sound import SoundModel  # noqa: E402
from .mikro_rgb import MicRgbModel  # noqa: E402
from .users import UsersModel  # noqa: E402
from .system import LookModel, PrinterListModel, SystemModel  # noqa: E402

PAGES = {
    "remote": "remote", "gibeon-remote": "remote", "handy": "remote", "wake-on-lan": "remote",
    "network": "network", "netzwerk": "network", "wlan": "network",
    "vpn": "vpn", "proton": "vpn", "protonvpn": "vpn",
    "displays": "displays", "bildschirme": "displays", "display": "displays",
    "sound": "sound", "ton": "sound",
    "printers": "printers", "drucker": "printers",
    "look": "look", "darstellung": "look", "hintergrund": "look", "wallpaper": "look",
    "google-drive": "google-drive",
    "gibeon-server": "gibeon-server", "freigaben": "gibeon-server",
    "updates": "updates", "system": "system",
    "drives": "drives", "laufwerke": "drives", "festplatten": "drives",
    "server": "server", "meinserver": "server", "mein-server": "server",
    "backup": "backup", "sicherung": "backup", "datensicherung": "backup",
    "cleanup": "cleanup", "bereinigung": "cleanup", "aufraeumen": "cleanup",
    "ki-updates": "ki-updates", "ki": "ki-updates", "ki-update": "ki-updates",
    "gpu": "gpu", "grafikkarte": "gpu", "grafik": "gpu",
    "fans": "fans", "luefter": "fans", "lüfter": "fans", "kuehlung": "fans",
    "apps": "apps", "programme": "apps", "anwendungen": "apps",
    "software-entfernen": "software-entfernen", "deinstallieren": "software-entfernen", "entfernen": "software-entfernen",
    "iso": "iso", "installations-iso": "iso", "usb": "iso", "usb-stick": "iso",
    "users": "users", "benutzer": "users", "konten": "users", "benutzerkonten": "users",
}


def main():
    parser = argparse.ArgumentParser(prog="creative-settings")
    parser.add_argument("--page", default="network")
    parser.add_argument("--neuerungen", action="store_true", help="Update-Center mit „Was ist neu?“ öffnen")
    parser.add_argument("--profilbild", action="store_true", help="System › Dein Konto: gleich die Bildauswahl öffnen")
    args, _rest = parser.parse_known_args()

    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Systemsteuerung")
    app.setOrganizationName("Creative OS")
    app.setDesktopFileName("creative-settings")
    app.setWindowIcon(QIcon.fromTheme("creative-settings", QIcon.fromTheme("preferences-system")))
    app.setFont(QFont("Arial", 10))

    engine = QQmlApplicationEngine()
    qml_root = next((d / "creative_shell" / "qml" for d in SHELL_DIRS if (d / "creative_shell" / "qml").is_dir()), None)
    if qml_root is None:
        print("creative-settings: Gibeon-Design nicht gefunden (Shell installiert?)")
        return 1
    engine.addImportPath(str(qml_root))

    models = {
        "network": NetworkModel(),
        "vpn": VpnModel(),
        "session": SessionModel(),
        "displays": DisplayModel(),
        "sound": SoundModel(),
        "micRgb": MicRgbModel(),
        "system": SystemModel(),
        "regionConsent": RegionConsent(),
        "printerList": PrinterListModel(),
        "server": ServerModel(),
        "drives": DrivesModel(),
        "googleDrive": GoogleDriveModel(),
        "gibeonServer": GibeonServerModel(),
        "backup": BackupModel(),
        "cleanup": CleanupModel(),
        "kiUpdates": KiUpdatesModel(),
        "remote": RemoteModel(),
        "gpu": GpuModel(),
        "luefter": LuefterModel(),
        "nachtlicht": NachtlichtModel(),
        "users": UsersModel(),
        "apps": AppsModel(),
        "softwareRemoval": SoftwareRemovalModel(),
        "iso": IsoMaker(),
        "look": LookModel(qml_root / "Creative" / "wallpapers"),
    }
    ctx = engine.rootContext()
    for name, model in models.items():
        ctx.setContextProperty(name, model)
    from creative_shell.icons import IconFiles
    icon_files = IconFiles()
    ctx.setContextProperty("iconFiles", icon_files)   # App-Symbole (Seite „Apps“) wie im Startmenü
    ctx.setContextProperty("openAvatarPicker", bool(args.profilbild))
    ctx.setContextProperty("startPage", "updates" if args.neuerungen else PAGES.get(args.page.lower(), "network"))
    ctx.setContextProperty("showNews", args.neuerungen)

    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    if not engine.rootObjects():
        return 1

    signal.signal(signal.SIGINT, lambda *_: app.quit())
    ticker = QTimer()
    ticker.start(300)
    ticker.timeout.connect(lambda: None)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
