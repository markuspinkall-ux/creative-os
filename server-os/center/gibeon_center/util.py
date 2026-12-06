"""Kleine Helfer für das Gibeon Server Center: Befehle, Dateien, Hintergrund-Aufträge."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
import json
import os
import re
import secrets
import subprocess
import tempfile
import threading
import time

STATE = os.environ.get("GIBEON_STATE", "/var/lib/gibeon-server")
SHARE = os.environ.get("GIBEON_SHARE", "/usr/share/gibeon-center")
SITES_ROOT = os.environ.get("GIBEON_SITES", "/var/srv/sites")
ETC = os.environ.get("GIBEON_ETC", "/etc")
DRY = os.environ.get("GIBEON_DRY") == "1"   # Probelauf (Tests, Vorschau): nichts am System ändern

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
SQL_NAME_RE = re.compile(r"^[A-Za-z0-9_]{1,64}$")
DOMAIN_RE = re.compile(r"^[A-Za-z0-9.-]{1,253}(:[0-9]{1,5})?$")


class Fehler(Exception):
    """Fehler mit einer Meldung, die so im Server Center angezeigt werden darf."""

    def __init__(self, meldung, status=400):
        super().__init__(meldung)
        self.meldung = meldung
        self.status = status


def run(cmd, timeout=60, input_text=None, check=False):
    """Startet einen Befehl (Liste, keine Shell) und liefert (Rückgabewert, Ausgabe)."""
    if DRY:
        return 0, ""
    try:
        p = subprocess.run(cmd, input=input_text, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        if check:
            raise Fehler(f"Programm fehlt: {cmd[0]}", 500)
        return 127, f"Programm fehlt: {cmd[0]}"
    except subprocess.TimeoutExpired:
        if check:
            raise Fehler(tr("Zeitüberschreitung: {v0}", v0=' '.join(cmd[:3])), 500)
        return 124, tr("Zeitüberschreitung")
    out = (p.stdout or "") + (p.stderr or "")
    if check and p.returncode != 0:
        raise Fehler(out.strip()[-600:] or tr("{v0} ist fehlgeschlagen", v0=cmd[0]), 500)
    return p.returncode, out


def lese_json(pfad, standard):
    try:
        with open(pfad, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return standard


def schreibe_datei(pfad, inhalt, modus=0o600):
    """Schreibt erst in eine Nachbardatei und tauscht dann – nie halbe Dateien."""
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(pfad), prefix=".neu-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(inhalt)
        os.chmod(tmp, modus)
        os.replace(tmp, pfad)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def schreibe_json(pfad, daten, modus=0o600):
    schreibe_datei(pfad, json.dumps(daten, ensure_ascii=False, indent=2), modus)


def pruefe_name(name, was=tr("Name")):
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise Fehler(tr("{was}: nur Kleinbuchstaben, Ziffern und Bindestriche (höchstens 40 Zeichen).", was=was))
    return name


def pruefe_sql_name(name, was=tr("Name")):
    if not isinstance(name, str) or not SQL_NAME_RE.match(name):
        raise Fehler(tr("{was}: nur Buchstaben, Ziffern und _ (höchstens 64 Zeichen).", was=was))
    return name


def web_kennzeichnen(pfad):
    """SELinux: Caddy und PHP dürfen Webseiten-Ordner lesen und beschreiben."""
    run(["chcon", "-R", "-t", "httpd_sys_rw_content_t", pfad], timeout=120)


def zufalls_passwort(n=20):
    alphabet = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(n))


class Auftraege:
    """Lange Arbeiten (Installationen, Updates) laufen im Hintergrund; die Oberfläche fragt nach."""

    def __init__(self):
        self._lock = threading.Lock()
        self._jobs = {}
        self._paket_lock = threading.Lock()   # rpm-ostree kann nur eins nach dem anderen

    def starte(self, titel, schritte, paket=False):
        """schritte: Liste aus Befehlen (Listen) oder Python-Funktionen(log)."""
        jid = secrets.token_hex(6)
        job = {"id": jid, "titel": titel, "status": "laeuft", "log": "", "start": time.time(), "ende": None}
        with self._lock:
            self._jobs[jid] = job
            # alte, fertige Aufträge vergessen
            fertig = sorted((j for j in self._jobs.values() if j["ende"]), key=lambda j: j["ende"])
            for alt in fertig[:-30]:
                self._jobs.pop(alt["id"], None)

        def log(text):
            with self._lock:
                job["log"] = (job["log"] + text)[-60000:]

        def arbeit():
            sperre = self._paket_lock if paket else threading.Lock()
            with sperre:
                ok = True
                for schritt in schritte:
                    try:
                        if callable(schritt):
                            schritt(log)
                            continue
                        log("$ " + " ".join(schritt) + "\n")
                        if DRY:
                            continue
                        p = subprocess.Popen(schritt, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                        for zeile in p.stdout:
                            log(zeile)
                        if p.wait() != 0:
                            log(f"\nFehlgeschlagen (Rückgabewert {p.returncode}).\n")
                            ok = False
                            break
                    except Fehler as e:
                        log(f"\n{e.meldung}\n")
                        ok = False
                        break
                    except Exception as e:  # noqa: BLE001 – jeder Fehler landet im Protokoll
                        log(f"\nFehler: {e}\n")
                        ok = False
                        break
                with self._lock:
                    job["status"] = "fertig" if ok else "fehler"
                    job["ende"] = time.time()

        threading.Thread(target=arbeit, daemon=True).start()
        return jid

    def hole(self, jid):
        with self._lock:
            job = self._jobs.get(jid)
            return dict(job) if job else None

    def laufende(self):
        with self._lock:
            return [dict(j) for j in self._jobs.values() if j["status"] == "laeuft"]


AUFTRAEGE = Auftraege()
