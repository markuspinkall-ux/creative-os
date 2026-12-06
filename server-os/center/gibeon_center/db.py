"""Datenbanken: MariaDB verwalten (Datenbanken, Tabellen, Benutzer, SQL, Import und Export)."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
import datetime
import decimal
import os
import subprocess
import tempfile

from .util import DRY, Fehler, pruefe_sql_name, run, zufalls_passwort

SOCKET = "/var/lib/mysql/mysql.sock"
SYSTEM_DBS = {"information_schema", "mysql", "performance_schema", "sys"}
MAX_ZEILEN = 500


def _verbindung(db=None):
    try:
        import pymysql
    except ImportError as e:
        raise Fehler(tr("Die MariaDB-Anbindung (python3-PyMySQL) fehlt."), 500) from e
    try:
        return pymysql.connect(unix_socket=SOCKET, user="root", database=db, charset="utf8mb4",
                               autocommit=True, connect_timeout=5, read_timeout=60)
    except pymysql.err.OperationalError as e:
        raise Fehler(tr("MariaDB antwortet nicht. Läuft der Dienst? (") + str(e.args[-1]) + ")", 503) from e


def _wert(v):
    if v is None:
        return None
    if isinstance(v, (bytes, bytearray)):
        try:
            return v.decode("utf-8")
        except UnicodeDecodeError:
            return f"<{len(v)} Bytes>"
    if isinstance(v, (datetime.date, datetime.datetime, datetime.time, datetime.timedelta, decimal.Decimal)):
        return str(v)
    return v


def _abfrage(sql, args=None, db=None):
    con = _verbindung(db)
    try:
        with con.cursor() as cur:
            cur.execute(sql, args)
            if cur.description is None:
                return [], [], cur.rowcount
            spalten = [d[0] for d in cur.description]
            zeilen = [[_wert(v) for v in z] for z in cur.fetchmany(MAX_ZEILEN)]
            return spalten, zeilen, cur.rowcount
    finally:
        con.close()


def _fehler_text(e):
    return str(e.args[-1]) if getattr(e, "args", None) else str(e)


def status():
    rc, out = run(["systemctl", "is-active", "mariadb"], timeout=10)
    _, ver = run(["mariadb", "--version"], timeout=10)
    return {"laeuft": out.strip() == "active", "version": ver.strip()}


def datenbanken():
    _, zeilen, _ = _abfrage(
        "SELECT s.SCHEMA_NAME, COUNT(t.TABLE_NAME), COALESCE(SUM(t.DATA_LENGTH + t.INDEX_LENGTH), 0) "
        "FROM information_schema.SCHEMATA s LEFT JOIN information_schema.TABLES t ON t.TABLE_SCHEMA = s.SCHEMA_NAME "
        "GROUP BY s.SCHEMA_NAME ORDER BY s.SCHEMA_NAME")
    return [{"name": n, "tabellen": int(t), "groesse": int(g)} for n, t, g in zeilen if n not in SYSTEM_DBS]


def tabellen(db):
    pruefe_sql_name(db, tr("Datenbank"))
    _, zeilen, _ = _abfrage(
        "SELECT TABLE_NAME, TABLE_ROWS, DATA_LENGTH + INDEX_LENGTH FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA = %s ORDER BY TABLE_NAME", (db,))
    return [{"name": n, "zeilen": int(z or 0), "groesse": int(g or 0)} for n, z, g in zeilen]


def daten(db, tabelle, seite=0, pro_seite=50):
    pruefe_sql_name(db, tr("Datenbank"))
    pruefe_sql_name(tabelle, tr("Tabelle"))
    pro_seite = max(1, min(int(pro_seite), 200))
    seite = max(0, int(seite))
    spalten, zeilen, _ = _abfrage(f"SELECT * FROM `{db}`.`{tabelle}` LIMIT %s OFFSET %s", (pro_seite, seite * pro_seite))
    _, anzahl, _ = _abfrage(f"SELECT COUNT(*) FROM `{db}`.`{tabelle}`")
    return {"spalten": spalten, "zeilen": zeilen, "gesamt": int(anzahl[0][0]), "seite": seite, "pro_seite": pro_seite}


def struktur(db, tabelle):
    pruefe_sql_name(db, tr("Datenbank"))
    pruefe_sql_name(tabelle, tr("Tabelle"))
    spalten, zeilen, _ = _abfrage(f"SHOW FULL COLUMNS FROM `{db}`.`{tabelle}`")
    return {"spalten": spalten, "zeilen": zeilen}


def sql(db, befehl):
    if db:
        pruefe_sql_name(db, tr("Datenbank"))
    if not isinstance(befehl, str) or not befehl.strip():
        raise Fehler(tr("Bitte einen SQL-Befehl eingeben."))
    try:
        spalten, zeilen, betroffen = _abfrage(befehl, None, db or None)
    except Fehler:
        raise
    except Exception as e:  # noqa: BLE001 – SQL-Fehler gehen als Meldung zurück
        raise Fehler(tr("SQL-Fehler: ") + _fehler_text(e)) from e
    return {"spalten": spalten, "zeilen": zeilen, "betroffen": betroffen,
            "gekuerzt": len(zeilen) >= MAX_ZEILEN}


def neue_datenbank(name):
    pruefe_sql_name(name, tr("Datenbank"))
    _abfrage(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")


def loesche_datenbank(name):
    pruefe_sql_name(name, tr("Datenbank"))
    if name in SYSTEM_DBS:
        raise Fehler(tr("Systemdatenbanken bleiben."))
    _abfrage(f"DROP DATABASE `{name}`")


def benutzer():
    _, zeilen, _ = _abfrage("SELECT User, Host FROM mysql.user WHERE User NOT IN ('', 'root', 'mysql', 'mariadb.sys', 'PUBLIC') ORDER BY User")
    ergebnis = []
    for name, host in zeilen:
        try:
            _, rechte, _ = _abfrage("SHOW GRANTS FOR %s@%s", (name, host))
            rechte = [r[0] for r in rechte if "USAGE ON *.*" not in r[0]]
        except Exception:  # noqa: BLE001
            rechte = []
        ergebnis.append({"name": name, "host": host, "rechte": rechte})
    return ergebnis


RECHTE = {"alle": "ALL PRIVILEGES", "schreiben": "SELECT, INSERT, UPDATE, DELETE", "lesen": "SELECT"}


def neuer_benutzer(name, passwort, db, rechte="alle"):
    pruefe_sql_name(name, tr("Benutzername"))
    if db:
        pruefe_sql_name(db, tr("Datenbank"))
    if rechte not in RECHTE:
        raise Fehler("Unbekannte Rechte.")
    passwort = passwort or zufalls_passwort()
    if len(passwort) < 8:
        raise Fehler(tr("Das Passwort braucht mindestens 8 Zeichen."))
    try:
        _abfrage("CREATE USER %s@'localhost' IDENTIFIED BY %s", (name, passwort))
        if db:
            _abfrage(f"GRANT {RECHTE[rechte]} ON `{db}`.* TO %s@'localhost'", (name,))
    except Fehler:
        raise
    except Exception as e:  # noqa: BLE001
        raise Fehler(tr("Benutzer konnte nicht angelegt werden: ") + _fehler_text(e)) from e
    return passwort


def loesche_benutzer(name, host="localhost"):
    pruefe_sql_name(name, tr("Benutzername"))
    _abfrage("DROP USER %s@%s", (name, host))


def fuer_webseite(name):
    """Datenbank und gleichnamiger Benutzer für eine neue Webseite."""
    name = name[:32]
    pruefe_sql_name(name, tr("Datenbank"))
    if DRY:
        return {"name": name, "benutzer": name, "passwort": "probelauf"}
    neue_datenbank(name)
    passwort = neuer_benutzer(name, "", name, "alle")
    return {"name": name, "benutzer": name, "passwort": passwort}


def export(db):
    pruefe_sql_name(db, tr("Datenbank"))
    try:
        p = subprocess.run(["mariadb-dump", "--single-transaction", "--routines", "--databases", db],
                           capture_output=True, timeout=600)
    except FileNotFoundError as e:
        raise Fehler("mariadb-dump fehlt.", 500) from e
    if p.returncode != 0:
        raise Fehler(tr("Export fehlgeschlagen: ") + p.stderr.decode(errors="replace")[-400:], 500)
    return p.stdout


def importiere(db, sql_text):
    pruefe_sql_name(db, tr("Datenbank"))
    with tempfile.NamedTemporaryFile("wb", suffix=".sql", delete=False) as f:
        f.write(sql_text)
        pfad = f.name
    try:
        with open(pfad, "rb") as eingabe:
            p = subprocess.run(["mariadb", db], stdin=eingabe, capture_output=True, timeout=1800)
        if p.returncode != 0:
            raise Fehler(tr("Import fehlgeschlagen: ") + p.stderr.decode(errors="replace")[-400:])
    finally:
        os.unlink(pfad)
