"""Benutzerkonten: anzeigen (ohne Rechte), anlegen/löschen/ändern über /usr/libexec/creative-users-helper (pkexec)."""
try:
    from gibeon_i18n import tr, tr_auto
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

    def tr_auto(text):
        return text

import grp
import json
import os
import pwd
import re
import subprocess
import unicodedata
from pathlib import Path

from PySide6.QtCore import Property, QObject, QProcess, QUrl, Signal, Slot

HELPER = "/usr/libexec/creative-users-helper"
GESICHT_HELPER = "/usr/libexec/gibeon-gesichtsschluessel"
GESICHT_UEBERSICHT = Path("/var/lib/gibeon-gesichtsschluessel/uebersicht.json")
ICONS = Path("/var/lib/AccountsService/icons")
NOPW = Path("/var/lib/creative-os/ohne-passwort")
KIDS = Path("/var/lib/creative-os/kinderkonten")
KINDER_ZEIT = Path("/var/lib/creative-os/kinder-zeit")


def kinder_zeit():
    """Bildschirmzeit je Kinderkonto: {login: {"limit": Minuten, "heute": Minuten}}."""
    import datetime as dt
    try:
        limits = json.loads((KINDER_ZEIT / "limits.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        limits = {}
    out = {}
    for login, limit in (limits.items() if isinstance(limits, dict) else ()):
        try:
            stand = json.loads((KINDER_ZEIT / f"{login}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            stand = {}
        heute = stand.get("minuten", 0) if stand.get("datum") == dt.date.today().isoformat() else 0
        out[login] = {"limit": int(limit or 0), "heute": int(heute or 0)}
    return out
LOGIN_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")


def admins():
    try:
        return set(grp.getgrnam("wheel").gr_mem)
    except KeyError:
        return set()


def logged_in():
    try:
        out = subprocess.run(["loginctl", "list-users", "--no-legend"], capture_output=True, text=True, timeout=3).stdout
        return {line.split()[1] for line in out.splitlines() if len(line.split()) > 1}
    except (OSError, subprocess.SubprocessError):
        return set()


def initials(name):
    parts = [p for p in re.split(r"[\s._-]+", name) if p]
    if not parts:
        return "?"
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()


def gesichter():
    """Gesichtsschlüssel je Konto: {login: {"aktiv": bool, "bilder": n}} (nur Zahlen, keine Merkmale)."""
    try:
        data = json.loads(GESICHT_UEBERSICHT.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def kinderkonten():
    try:
        return set(KIDS.read_text(encoding="utf-8").split())
    except OSError:
        return set()


def accounts():
    fake = os.environ.get("CREATIVE_USERS_FAKE")     # Vorschau-Fotos (Systemsteuerung Vorschau)
    if fake:
        return json.loads(Path(fake).read_text(encoding="utf-8"))
    me = pwd.getpwuid(os.getuid()).pw_name
    kids = kinderkonten()
    zeit = kinder_zeit()
    faces = gesichter()
    adm, active = admins(), logged_in()
    try:
        nopw = set(NOPW.read_text(encoding="utf-8").split())
    except OSError:
        nopw = set()
    out = []
    for p in pwd.getpwall():
        if not 1000 <= p.pw_uid < 60000 or p.pw_shell.endswith(("nologin", "false")):
            continue
        name = p.pw_gecos.split(",")[0].strip() or p.pw_name
        icon = ICONS / p.pw_name
        face = Path(p.pw_dir) / ".face"
        picture = ""
        for f in (icon, face):
            try:
                if f.is_file() and os.access(f, os.R_OK):
                    picture = f.as_uri()
                    break
            except OSError:
                pass
        out.append({"login": p.pw_name, "name": name, "initials": initials(name), "picture": picture,
                    "admin": p.pw_name in adm, "me": p.pw_name == me, "active": p.pw_name in active,
                    "home": p.pw_dir, "nopassword": p.pw_name in nopw, "kind": p.pw_name in kids,
                    "zeitLimit": zeit.get(p.pw_name, {}).get("limit", 0), "zeitHeute": zeit.get(p.pw_name, {}).get("heute", 0),
                    "gesicht": bool(faces.get(p.pw_name, {}).get("aktiv")),
                    "gesichtBilder": int(faces.get(p.pw_name, {}).get("bilder") or 0)})
    out.sort(key=lambda a: (not a["me"], a["name"].lower()))
    return out


def suggest_login(name):
    """„Anna Müller“ → „anna“ (bzw. „annam“, wenn „anna“ schon existiert)."""
    plain = unicodedata.normalize("NFKD", name.replace("ß", "ss").replace("ä", "ae").replace("ö", "oe")
                                  .replace("ü", "ue").replace("Ä", "Ae").replace("Ö", "Oe").replace("Ü", "Ue"))
    plain = "".join(c for c in plain if not unicodedata.combining(c)).lower()
    words = re.findall(r"[a-z0-9]+", plain)
    if not words:
        return ""
    base = words[0] if words[0][0].isalpha() else "u" + words[0]
    taken = {p.pw_name for p in pwd.getpwall()}
    candidates = [base] + ([base + words[-1][0]] if len(words) > 1 else []) + [f"{base}{i}" for i in range(2, 20)]
    return next((c[:32] for c in candidates if c[:32] not in taken), base[:32])


class UsersModel(QObject):
    changed = Signal()
    done = Signal(bool, str)       # Erfolg, Meldung

    def __init__(self, parent=None):
        super().__init__(parent)
        self._accounts = []
        self._busy = False
        self._message = ""
        self._proc = None
        self.refresh()

    @Slot()
    def refresh(self):
        self._accounts = accounts()
        self.changed.emit()

    @Slot(str, result=str)
    def suggest(self, name):
        return suggest_login(name)

    @Slot(str, result=str)
    def check(self, login):
        """Leer = in Ordnung, sonst ein Hinweis zum Benutzernamen."""
        if not login:
            return tr("Bitte einen Benutzernamen eingeben.")
        if not LOGIN_RE.match(login):
            return tr("Nur Kleinbuchstaben, Ziffern, - und _, Anfang mit einem Buchstaben.")
        try:
            pwd.getpwnam(login)
            return tr("Diesen Benutzernamen gibt es schon.")
        except KeyError:
            return ""

    def _helper(self, args, stdin="", ok_text="", helper=HELPER):
        if self._busy:
            return
        if not Path(helper).exists():
            self._finish(False, tr("Die Kontenverwaltung fehlt – bitte Gibeon OS aktualisieren."))
            return
        self._busy = True
        self._message = ""
        self.changed.emit()
        proc = QProcess(self)
        self._proc = proc

        def finished(code, _status):
            out = bytes(proc.readAllStandardOutput()).decode("utf-8", "replace").strip()
            err = bytes(proc.readAllStandardError()).decode("utf-8", "replace").strip()
            self._busy = False
            if code == 0:
                self._finish(True, tr_auto(out.splitlines()[-1]) if out else ok_text)
            elif code in (126, 127):   # pkexec: abgebrochen / nicht berechtigt
                self._finish(False, tr("Abgebrochen – ohne Administrator-Passwort geht es nicht."))
            else:
                self._finish(False, tr_auto(err.splitlines()[-1]) if err else tr("Das hat nicht geklappt."))
        proc.finished.connect(finished)
        proc.start("pkexec", [helper, *args])
        if stdin:
            proc.write((stdin + "\n").encode())
        proc.closeWriteChannel()

    def _finish(self, ok, text):
        self._message = text
        self.refresh()
        self.done.emit(ok, text)

    @Slot(str, str, str, bool)
    def add(self, name, login, password, admin):
        self._helper(["add", login, name.strip() or login, "1" if admin else "0"], password)

    @Slot(str, bool)
    def remove(self, login, keep_files):
        self._helper(["delete", login, "1" if keep_files else "0"])

    @Slot(str, str)
    def setPassword(self, login, password):
        self._helper(["password", login], password)

    @Slot(str, bool)
    def setAdmin(self, login, on):
        self._helper(["admin", login, "1" if on else "0"])

    # ---- Gesichtsschlüssel ----------------------------------------------------------------
    @Slot(str, bool)
    def setChild(self, login, on):
        """Kinderkonto: nach der Anmeldung nur der Kinder-Launcher (YouTube Kids, Steam-Spiele, Ausschalten)."""
        self._helper(["kind", login, "1" if on else "0"])

    @Slot(str, int)
    def setScreenTime(self, login, minutes):
        """Bildschirmzeit pro Tag für ein Kinderkonto (0 = unbegrenzt)."""
        self._helper(["kind-zeit", login, str(max(0, int(minutes)))])

    @Slot(str, str)
    def addFace(self, login, url):
        path = QUrl(url).toLocalFile() if url.startswith("file:") else url
        self._helper(["lernen", login, path], helper=GESICHT_HELPER)

    @Slot(str)
    def captureFace(self, login):
        self._helper(["aufnehmen", login], helper=GESICHT_HELPER)

    @Slot(str, bool)
    def setFace(self, login, on):
        self._helper(["aktiv", login, "1" if on else "0"], helper=GESICHT_HELPER)

    @Slot(str)
    def clearFaces(self, login):
        self._helper(["loeschen", login], helper=GESICHT_HELPER)

    accounts = Property("QVariantList", lambda self: self._accounts, notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    message = Property(str, lambda self: self._message, notify=changed)
    adminCount = Property(int, lambda self: sum(1 for a in self._accounts if a["admin"]), notify=changed)
