"""Systemsteuerung › Software entfernen – wie „Programme deinstallieren“ bei Windows.

Zeigt alles, was nachträglich installiert wurde (nicht, was Gibeon OS selbst mitbringt):
  • Flatpak-Apps (aus „Software“ oder als Datei installiert) – nur für dich oder für alle,
  • zusätzliche Systempakete (rpm-ostree, z. B. aus dem Server-Shop oder per Terminal),
  • eigene Programme mit Startmenü-Eintrag im persönlichen Ordner (~/.local/share/applications):
    AppImages, selbst eingerichtete Programme, installierte Web-Apps. Entfernt werden der Eintrag
    und – wenn es im persönlichen Ordner liegt – das Programm selbst (AppImage-Datei bzw. sein Ordner).
Gibeon OS selbst bringt keine Flatpak-Apps mit; seine eigenen Programme stecken im Abbild und
tauchen hier deshalb gar nicht erst auf.
Entfernen: Flatpak fragt für systemweite Apps selbst nach dem Passwort; Systempakete entfernt
rpm-ostree (Passwortabfrage über polkit) – sie sind nach dem nächsten Neustart weg.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import configparser
import json
import os
import shlex
import shutil
from pathlib import Path

from PySide6.QtCore import Property, QObject, QProcess, QUrl, Signal, Slot

ICON_DIRS = {
    "user": Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "flatpak/exports/share/icons/hicolor",
    "system": Path("/var/lib/flatpak/exports/share/icons/hicolor"),
}


def icon_for(app_id, scope):
    base = ICON_DIRS.get(scope)
    if base is None:
        return ""
    for sub in ("scalable/apps/{}.svg", "256x256/apps/{}.png", "128x128/apps/{}.png", "64x64/apps/{}.png",
                "48x48/apps/{}.png"):
        p = base / sub.format(app_id)
        if p.is_file():
            return QUrl.fromLocalFile(str(p)).toString()
    return ""


def flatpak_rows(text):
    """Ausgabe von „flatpak list --app --columns=application,name,version,installation,size“."""
    rows = []
    for line in text.splitlines():
        teile = line.split("\t")
        if len(teile) < 4 or not teile[0].strip():
            continue
        app_id, name, version, scope = (t.strip() for t in teile[:4])
        groesse = teile[4].strip() if len(teile) > 4 else ""
        scope = "system" if scope == "system" else "user"
        rows.append({"id": app_id, "name": name or app_id, "version": version, "size": groesse, "kind": "flatpak",
                     "scope": scope, "icon": icon_for(app_id, scope),
                     "source": tr("App – nur für dich") if scope == "user" else tr("App – für alle Konten")})
    return rows


def paket_rows(status_json):
    """Zusätzlich installierte Systempakete aus „rpm-ostree status --json“ (gebootete Version)."""
    try:
        data = json.loads(status_json)
    except ValueError:
        return []
    booted = next((d for d in data.get("deployments", []) if d.get("booted")), None) or {}
    pending = next((d for d in data.get("deployments", []) if not d.get("booted")
                    and d.get("timestamp", 0) > booted.get("timestamp", 0)), None)
    wanted = set((pending or booted).get("requested-packages") or []) | set((pending or booted).get("requested-local-packages") or [])
    rows = []
    for pkg in sorted(wanted):
        rows.append({"id": pkg, "name": pkg, "version": "", "size": "", "kind": "paket", "scope": "system",
                     "icon": "", "source": tr("Systempaket – weg nach dem nächsten Neustart")})
    return rows


HOME = Path.home()
APPS_DIR = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share") / "applications"
SYSTEM_APPS = [Path("/usr/share/applications"), Path("/usr/local/share/applications"),
               Path("/var/lib/flatpak/exports/share/applications"),
               Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share") / "flatpak/exports/share/applications"]
# Nur in diesen Bereichen wird außer dem Eintrag auch das Programm selbst gelöscht (der eigene
# Ordner des Programms darin, nie der Bereich selbst); sonst bleibt alles außer dem Eintrag liegen
APP_BEREICHE = (".local/share", "Apps", "Applications", "Programme", ".local/opt", "opt", ".local/bin")


def _exec_ziel(exec_line):
    """Programmdatei aus der Exec-Zeile (ohne env und %-Platzhalter) oder None."""
    try:
        args = shlex.split(exec_line or "")
    except ValueError:
        return None
    while args and (args[0] == "env" or ("=" in args[0] and not args[0].startswith("/"))):
        args = args[1:]
    if not args:
        return None
    prog = os.path.expanduser(args[0])
    return Path(prog) if prog.startswith("/") else None


def programm_dateien(exec_line, home=None):
    """Was beim Entfernen außer dem Startmenü-Eintrag gelöscht wird: nur Dinge im persönlichen Ordner –
    eine AppImage-Datei oder der eigene Ordner des Programms (z. B. ~/.local/share/creative-converter)."""
    home = Path(home or HOME)
    ziel = _exec_ziel(exec_line)
    if ziel is None:
        return None
    try:
        ziel.resolve().relative_to(home.resolve())
    except ValueError:
        return None                       # liegt im System (z. B. /usr/bin/flatpak, Browser) – nicht anfassen
    bereiche = {home / b for b in APP_BEREICHE}
    if ziel.suffix.lower() == ".appimage" or ziel.parent in bereiche:
        return ziel                       # einzelne Datei (AppImage, Skript in ~/.local/bin …)
    ordner = ziel.parent
    while ordner.parent not in bereiche:
        if ordner.parent in (home, ordner):
            return None                   # nicht in einem Programm-Bereich – nur den Eintrag entfernen
        ordner = ordner.parent
    return ordner                         # eigener Ordner des Programms, z. B. ~/.local/share/creative-converter


def eigene_rows(apps_dir=None, system_dirs=None, home=None):
    """Startmenü-Einträge im persönlichen Ordner, die kein Systemprogramm überdecken."""
    apps_dir = Path(apps_dir or APPS_DIR)
    system_dirs = SYSTEM_APPS if system_dirs is None else system_dirs
    rows = []
    try:
        dateien = sorted(apps_dir.glob("*.desktop"))
    except OSError:
        return rows
    for datei in dateien:
        if any((Path(d) / datei.name).exists() for d in system_dirs):
            continue                      # eigene Anpassung eines Systemprogramms
        cp = configparser.RawConfigParser(strict=False, interpolation=None)
        try:
            cp.read(datei, encoding="utf-8")
            e = cp["Desktop Entry"]
        except (configparser.Error, KeyError, OSError, UnicodeDecodeError):
            continue
        if e.get("Type", "Application") != "Application" or e.get("NoDisplay", "").lower() == "true" \
                or e.get("Hidden", "").lower() == "true":
            continue
        name = e.get("Name[de]") or e.get("Name") or datei.stem
        teile = programm_dateien(e.get("Exec", ""), home)
        icon = e.get("Icon", "")
        icon_url = QUrl.fromLocalFile(icon).toString() if icon.startswith("/") and os.path.isfile(icon) else ""
        rows.append({"id": str(datei), "name": name, "version": "", "size": "", "kind": "eigen", "scope": "user",
                     "icon": icon_url, "iconName": "" if icon_url else icon, "files": str(teile or ""),
                     "source": tr("Eigenes Programm – nur für dich") if teile else tr("Verknüpfung – nur für dich")})
    return rows


def eigen_entfernen(desktop_file, home=None):
    """Startmenü-Eintrag löschen und (falls im persönlichen Ordner) das Programm selbst."""
    datei = Path(desktop_file)
    if datei.parent.resolve() != APPS_DIR.resolve() or datei.suffix != ".desktop":
        raise ValueError(tr("Das ist kein eigener Startmenü-Eintrag."))
    cp = configparser.RawConfigParser(strict=False, interpolation=None)
    cp.read(datei, encoding="utf-8")
    teile = programm_dateien(cp["Desktop Entry"].get("Exec", "") if cp.has_section("Desktop Entry") else "", home)
    if teile and teile.exists():
        if teile.is_dir() and not teile.is_symlink():
            shutil.rmtree(teile)
        else:
            teile.unlink()
    datei.unlink(missing_ok=True)


class SoftwareRemovalModel(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []
        self._busy = ""
        self._loading = False
        self._message = ""
        self._parts = {}
        self._proc = None
        fake = os.environ.get("CREATIVE_SOFTWARE_FAKE")       # Vorschau-Fotos
        if fake:
            self._items = json.loads(Path(fake).read_text(encoding="utf-8"))

    def _run(self, program, args, done):
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)

        def fertig(code, _status=None):
            out = bytes(proc.readAllStandardOutput()).decode("utf-8", "replace")
            done(code, out)
        proc.finished.connect(fertig)
        proc.errorOccurred.connect(lambda _e: done(-1, ""))
        proc.start(program, args)
        return proc

    @Slot()
    def refresh(self):
        if os.environ.get("CREATIVE_SOFTWARE_FAKE") or self._loading:
            return
        self._loading = True
        self._parts = {}
        self.changed.emit()

        def flat(code, out):
            self._parts["flatpak"] = flatpak_rows(out) if code == 0 else []
            self._fertig()

        def pakete(code, out):
            self._parts["paket"] = paket_rows(out) if code == 0 else []
            self._fertig()
        self._p1 = self._run("flatpak", ["list", "--app", "--columns=application,name,version,installation,size"], flat)
        self._p2 = self._run("rpm-ostree", ["status", "--json"], pakete)

    def _fertig(self):
        if len(self._parts) < 2:
            return
        rows = self._parts["flatpak"] + self._parts["paket"] + eigene_rows()
        rows.sort(key=lambda r: r["name"].lower())
        self._items = rows
        self._loading = False
        self.changed.emit()

    @Slot(str, str, str, str)
    def remove(self, kind, app_id, scope, name):
        if self._busy:
            return
        self._busy = app_id
        self._message = tr("{name} wird entfernt …", name=name)
        self.changed.emit()
        if kind == "eigen":
            try:
                eigen_entfernen(app_id)
                self._message = tr("{name} wurde entfernt.", name=name)
            except (OSError, ValueError, configparser.Error) as e:
                self._message = tr("{name} ließ sich nicht entfernen. {grund}", name=name, grund=str(e)[:160])
            self._busy = ""
            self.changed.emit()
            self.refresh()
            return
        if kind == "flatpak":
            args = ["uninstall", "--system" if scope == "system" else "--user", "--noninteractive", "--assumeyes", app_id]
            program = "flatpak"
        else:
            program, args = "rpm-ostree", ["uninstall", "--idempotent", app_id]

        def fertig(code, out):
            self._busy = ""
            if code == 0:
                self._message = (tr("{name} wurde entfernt.", name=name) if kind == "flatpak"
                                 else tr("{name} wird beim nächsten Neustart entfernt.", name=name))
            else:
                letzte = [z for z in out.strip().splitlines() if z.strip()][-1:] or [""]
                self._message = tr("{name} ließ sich nicht entfernen. {grund}", name=name, grund=letzte[0][:160])
            self.changed.emit()
            self.refresh()
        self._proc = self._run(program, args, fertig)

    items = Property("QVariantList", lambda self: self._items, notify=changed)
    busy = Property(str, lambda self: self._busy, notify=changed)
    loading = Property(bool, lambda self: self._loading, notify=changed)
    message = Property(str, lambda self: self._message, notify=changed)
