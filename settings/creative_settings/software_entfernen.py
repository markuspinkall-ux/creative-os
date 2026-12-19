"""Systemsteuerung › Software entfernen – wie „Programme deinstallieren“ bei Windows.

Zeigt alles, was nachträglich installiert wurde (nicht, was Gibeon OS selbst mitbringt):
  • Flatpak-Apps (aus „Software“ oder als Datei installiert) – nur für dich oder für alle,
  • zusätzliche Systempakete (rpm-ostree, z. B. aus dem Server-Shop oder per Terminal).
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

import json
import os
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
        rows = self._parts["flatpak"] + self._parts["paket"]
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
