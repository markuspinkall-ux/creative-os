"""FTP-Zugang (SFTP) für die Webseiten: ein eigenes Konto „www“, das nur Dateien im www-Ordner
hoch- und herunterladen darf – mit einem Passwort, das das Server Center anzeigt.

Das Konto kann sich nicht am Server anmelden (keine Kommandozeile): sshd schickt es per
ForceCommand in internal-sftp und sperrt es in /var/srv ein (Start im Ordner „sites“ = www).
Das Passwort liegt zum Nachschauen in einer Datei, die nur root lesen kann (wie bei den Freigaben).
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
import os
import pwd
import secrets

from .util import DRY, ETC, SITES_ROOT, STATE, Fehler, lese_json, run, schreibe_datei, schreibe_json

BENUTZER = "www"
GRUPPE = "gibeon-web"
PORT = 22
DATEI = os.path.join(STATE, "ftp-zugang.json")
SSHD_CONF = os.path.join(ETC, "ssh", "sshd_config.d", "50-gibeon-ftp.conf")
# ohne leicht verwechselbare Zeichen (0/O, 1/l/I) – das Passwort wird oft abgetippt
ZEICHEN = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _chroot():
    return os.path.dirname(SITES_ROOT.rstrip("/")) or "/"


def sshd_conf():
    start = "/" + os.path.basename(SITES_ROOT.rstrip("/"))
    return (
        "# Vom Gibeon Server Center geschrieben – FTP-Zugang (SFTP) für die Webseiten.\n"
        f"Match User {BENUTZER}\n"
        f"    ChrootDirectory {_chroot()}\n"
        f"    ForceCommand internal-sftp -d {start} -u 0002\n"
        "    PasswordAuthentication yes\n"
        "    AllowTcpForwarding no\n"
        "    AllowAgentForwarding no\n"
        "    X11Forwarding no\n"
        "    PermitTTY no\n"
        "Match all\n"
    )


def neues_passwort(laenge=16):
    return "".join(secrets.choice(ZEICHEN) for _ in range(laenge))


def _konto_da():
    try:
        p = pwd.getpwnam(BENUTZER)
    except KeyError:
        return False
    return os.path.realpath(p.pw_dir) == os.path.realpath(SITES_ROOT)


def eingerichtet():
    gespeichert = lese_json(DATEI, {})
    return isinstance(gespeichert.get("passwort"), str) and (DRY or _konto_da())


def status():
    _, ssh = run(["systemctl", "is-active", "sshd"], timeout=10)
    daten = {"benutzer": BENUTZER, "port": PORT, "protokoll": "SFTP", "ordner": "/" + os.path.basename(SITES_ROOT.rstrip("/")),
             "eingerichtet": eingerichtet(), "ssh": DRY or ssh.strip() == "active"}
    return daten


def passwort():
    if not eingerichtet():
        raise Fehler(tr("Der FTP-Zugang ist noch nicht eingerichtet."), 404)
    return {"benutzer": BENUTZER, "passwort": lese_json(DATEI, {}).get("passwort")}


def selinux_freigeben():
    """SELinux: internal-sftp läuft als sftpd_t und darf ohne diesen Schalter nicht in die Webseiten
    (httpd_sys_content_t) schreiben – das FTP-Programm meldete „[Errno 13] Permission denied“."""
    if DRY:
        return
    code, out = run(["getsebool", "sftpd_full_access"], timeout=15)
    if code == 0 and out.strip().endswith("off"):
        run(["setsebool", "-P", "sftpd_full_access", "on"], timeout=300)


def pruefen():
    """Beim Start des Server Centers: einen schon eingerichteten Zugang nachziehen."""
    try:
        if eingerichtet():
            selinux_freigeben()
    except Exception:  # noqa: BLE001 – der Start darf daran nicht scheitern
        pass


def _sshd_schreiben():
    schreibe_datei(SSHD_CONF, sshd_conf(), 0o600)
    if DRY:
        return
    code, out = run(["sshd", "-t"], timeout=30)
    if code != 0:
        os.unlink(SSHD_CONF)
        raise Fehler(tr("Die Einstellung für den Fernzugang ist fehlerhaft: {grund}", grund=out.strip()[-300:]), 500)
    run(["systemctl", "try-reload-or-restart", "sshd"], timeout=60)


def einrichten(kennwort=None):
    """Konto anlegen (falls nötig), Passwort setzen, sshd einstellen. Ohne Passwort: ein zufälliges."""
    if kennwort is None:
        kennwort = neues_passwort()
    if not isinstance(kennwort, str) or len(kennwort) < 8 or any(c in kennwort for c in ":\n\r"):
        raise Fehler(tr("Das Passwort braucht mindestens 8 Zeichen (ohne Doppelpunkt)."))
    if not DRY:
        try:
            p = pwd.getpwnam(BENUTZER)
            if os.path.realpath(p.pw_dir) != os.path.realpath(SITES_ROOT):
                raise Fehler(tr("Es gibt schon ein Konto „{name}“, das nicht zum Server Center gehört.", name=BENUTZER), 409)
        except KeyError:
            run(["useradd", "--system", "--no-create-home", "--home-dir", SITES_ROOT, "--gid", GRUPPE,
                 "--shell", "/usr/sbin/nologin", "--comment", "Gibeon FTP (Webseiten)", BENUTZER], check=True)
        # sshd verlangt für das Einsperren: Ordner gehört root und ist nur für root beschreibbar
        wurzel = _chroot()
        st = os.stat(wurzel)
        if st.st_uid != 0:
            os.chown(wurzel, 0, 0)
        if st.st_mode & 0o022:
            os.chmod(wurzel, 0o755)
        run(["chpasswd"], input_text=f"{BENUTZER}:{kennwort}\n", check=True)
        run(["usermod", "-U", BENUTZER], timeout=30)
    schreibe_json(DATEI, {"passwort": kennwort})
    selinux_freigeben()
    _sshd_schreiben()
    return status()
