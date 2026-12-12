"""Dateien: einfache Dateiverwaltung für Webseiten und Skripte (hochladen, bearbeiten, löschen)."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
import base64
import os
import re
import shutil
import stat

from .util import SITES_ROOT, STATE, Fehler, web_kennzeichnen

WURZELN = {
    "webseiten": SITES_ROOT,
    "skripte": os.path.join(STATE, "skripte"),
}
MAX_TEXT = 2_000_000
MAX_UPLOAD = 200 * 1024 * 1024


def _pfad(wurzel, rel):
    basis = WURZELN.get(wurzel)
    if not basis:
        raise Fehler(tr("Unbekannter Bereich."))
    rel = (rel or "").strip("/")
    voll = os.path.realpath(os.path.join(basis, rel))
    if voll != os.path.realpath(basis) and not voll.startswith(os.path.realpath(basis) + os.sep):
        raise Fehler(tr("Dieser Pfad ist nicht erlaubt."))
    return basis, voll


def _nach_schreiben(wurzel, pfad):
    if wurzel == "webseiten":
        try:
            import pwd
            pw = pwd.getpwnam("gibeon-web")
            os.chown(pfad, pw.pw_uid, pw.pw_gid)
        except (KeyError, PermissionError):
            pass
        web_kennzeichnen(pfad)


def liste(wurzel, rel=""):
    basis, voll = _pfad(wurzel, rel)
    os.makedirs(basis, exist_ok=True)
    if not os.path.isdir(voll):
        raise Fehler(tr("Ordner nicht gefunden."), 404)
    eintraege = []
    for name in sorted(os.listdir(voll), key=str.lower):
        p = os.path.join(voll, name)
        try:
            st = os.lstat(p)
        except OSError:
            continue
        eintraege.append({"name": name, "ordner": stat.S_ISDIR(st.st_mode), "groesse": st.st_size,
                          "geaendert": int(st.st_mtime), "modus": "%03o" % (st.st_mode & 0o777)})
    eintraege.sort(key=lambda e: (not e["ordner"], e["name"].lower()))
    echte_basis = os.path.realpath(basis)
    return {"pfad": "" if voll == echte_basis else os.path.relpath(voll, echte_basis), "eintraege": eintraege}


def lesen(wurzel, rel):
    _, voll = _pfad(wurzel, rel)
    if not os.path.isfile(voll):
        raise Fehler(tr("Datei nicht gefunden."), 404)
    if os.path.getsize(voll) > MAX_TEXT:
        raise Fehler(tr("Die Datei ist zu groß zum Bearbeiten – bitte herunterladen."))
    with open(voll, "rb") as f:
        roh = f.read()
    try:
        return roh.decode("utf-8")
    except UnicodeDecodeError as e:
        raise Fehler(tr("Keine Textdatei – bitte herunterladen.")) from e


def roh(wurzel, rel):
    _, voll = _pfad(wurzel, rel)
    if not os.path.isfile(voll):
        raise Fehler(tr("Datei nicht gefunden."), 404)
    return voll


def schreiben(wurzel, rel, text=None, b64=None):
    basis, voll = _pfad(wurzel, rel)
    if voll == os.path.realpath(basis):
        raise Fehler(tr("Bitte einen Dateinamen angeben."))
    os.makedirs(os.path.dirname(voll), exist_ok=True)
    if b64 is not None:
        daten = base64.b64decode(b64)
        if len(daten) > MAX_UPLOAD:
            raise Fehler(tr("Die Datei ist zu groß (höchstens 200 MB)."))
    else:
        if text is None or len(text) > MAX_TEXT:
            raise Fehler(tr("Kein oder zu viel Text."))
        daten = text.encode("utf-8")
    with open(voll, "wb") as f:
        f.write(daten)
    _nach_schreiben(wurzel, voll)


def neuer_ordner(wurzel, rel):
    _, voll = _pfad(wurzel, rel)
    os.makedirs(voll, exist_ok=True)
    _nach_schreiben(wurzel, voll)


MODUS_RE = re.compile(r"^0?[0-7]{3}$")


def rechte(wurzel, rel, modus, rekursiv=False):
    """Rechte setzen wie bei FTP-Programmen (z. B. 644, 755, 777). Nur die üblichen drei Ziffern –
    Sonderbits (setuid/setgid/sticky) gibt es hier bewusst nicht. rekursiv: bei einem Ordner auch
    alles darin (Ordner und Dateien bekommen dieselben Rechte)."""
    modus = str(modus or "").strip()
    if not MODUS_RE.match(modus):
        raise Fehler(tr("Bitte drei Ziffern von 0 bis 7 angeben, z. B. 755."))
    m = int(modus, 8)
    basis, voll = _pfad(wurzel, rel)
    if voll == os.path.realpath(basis):
        raise Fehler(tr("Der Hauptordner behält seine Rechte."))
    if os.path.islink(voll) or not os.path.exists(voll):
        raise Fehler(tr("Nicht gefunden."), 404)
    # Webseiten-Ordner behalten setgid, damit neue Dateien zur Gruppe gibeon-web gehören
    halten = stat.S_ISGID if wurzel == "webseiten" else 0

    def setze(p):
        if os.path.islink(p):
            return
        alt = os.lstat(p).st_mode
        os.chmod(p, m | (alt & halten if stat.S_ISDIR(alt) else 0))

    setze(voll)
    if rekursiv and os.path.isdir(voll):
        for wurzel_dir, ordner, dateien in os.walk(voll):
            for n in ordner + dateien:
                setze(os.path.join(wurzel_dir, n))


def loeschen(wurzel, rel):
    basis, voll = _pfad(wurzel, rel)
    if voll == os.path.realpath(basis):
        raise Fehler(tr("Der Hauptordner bleibt."))
    if os.path.isdir(voll) and not os.path.islink(voll):
        shutil.rmtree(voll)
    elif os.path.exists(voll) or os.path.islink(voll):
        os.unlink(voll)
    else:
        raise Fehler(tr("Nicht gefunden."), 404)
