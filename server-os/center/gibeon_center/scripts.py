"""Skripte: hochladen, starten und zeitgesteuert ausführen (systemd-Timer)."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
import json
import os
import re

from .util import AUFTRAEGE, ETC, STATE, Fehler, lese_json, pruefe_name, run, schreibe_datei, schreibe_json

ORDNER = os.path.join(STATE, "skripte")
DATEI = os.path.join(STATE, "skripte.json")
SYSTEMD_DIR = os.path.join(ETC, "systemd", "system")

SPRACHEN = {
    ".sh": ("Bash", ["/bin/bash"]),
    ".py": ("Python", ["/usr/bin/python3"]),
    ".js": ("Node.js", ["/usr/bin/node"]),
    ".php": ("PHP", ["/usr/bin/php"]),
}
PLAENE = ("manuell", "5min", "stuendlich", "taeglich", "woechentlich")
TAGE = {"mo": "Mon", "di": "Tue", "mi": "Wed", "do": "Thu", "fr": "Fri", "sa": "Sat", "so": "Sun"}
UHR_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
DATEINAME_RE = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")


def lade():
    return lese_json(DATEI, [])


def _speichere(liste):
    schreibe_json(DATEI, liste)


def on_calendar(plan, uhrzeit="03:00", tag="mo"):
    """Zeitplan aus dem Server Center → systemd-OnCalendar."""
    if plan == "5min":
        return "*:0/5"
    if plan == "stuendlich":
        return "hourly"
    if not UHR_RE.match(uhrzeit or ""):
        raise Fehler(tr("Uhrzeit bitte als HH:MM angeben."))
    if plan == "taeglich":
        return f"*-*-* {uhrzeit}:00"
    if plan == "woechentlich":
        if tag not in TAGE:
            raise Fehler("Unbekannter Wochentag.")
        return f"{TAGE[tag]} *-*-* {uhrzeit}:00"
    return None


def _units(s):
    return f"gibeon-skript-{s['name']}.service", f"gibeon-skript-{s['name']}.timer"


def _pfad(s):
    return os.path.join(ORDNER, s["name"], s["datei"])


def service_unit(s):
    sprache = SPRACHEN[os.path.splitext(s["datei"])[1]][1]
    return (
        "[Unit]\n"
        f"Description=Gibeon Skript {s['datei']}\n"
        "After=network-online.target mariadb.service\nWants=network-online.target\n\n"
        "[Service]\nType=oneshot\n"
        f"WorkingDirectory={os.path.join(ORDNER, s['name'])}\n"
        f"ExecStart={' '.join(sprache)} {_pfad(s)}\n"
        "TimeoutStartSec=6h\n"
    )


def timer_unit(s, kalender):
    return (
        "[Unit]\n"
        f"Description=Zeitplan für {s['datei']}\n\n"
        "[Timer]\n"
        f"OnCalendar={kalender}\nPersistent=true\n\n"
        "[Install]\nWantedBy=timers.target\n"
    )


def _schreibe_units(s):
    dienst, timer = _units(s)
    schreibe_datei(os.path.join(SYSTEMD_DIR, dienst), service_unit(s), 0o644)
    kalender = on_calendar(s["plan"], s.get("uhrzeit", "03:00"), s.get("tag", "mo"))
    if kalender:
        schreibe_datei(os.path.join(SYSTEMD_DIR, timer), timer_unit(s, kalender), 0o644)
        run(["systemctl", "daemon-reload"])
        run(["systemctl", "enable", "--now", timer])
    else:
        run(["systemctl", "disable", "--now", timer])
        try:
            os.unlink(os.path.join(SYSTEMD_DIR, timer))
        except FileNotFoundError:
            pass
        run(["systemctl", "daemon-reload"])


def speichern(daten):
    """Neues Skript anlegen oder ein vorhandenes ändern (Inhalt und Zeitplan)."""
    liste = lade()
    datei = daten.get("datei", "")
    if not DATEINAME_RE.match(datei) or os.path.splitext(datei)[1] not in SPRACHEN:
        raise Fehler(tr("Dateiname bitte mit Endung .sh, .py, .js oder .php (ohne Leerzeichen)."))
    name = daten.get("name") or re.sub(r"[^a-z0-9-]+", "-", os.path.splitext(datei)[0].lower()).strip("-")
    pruefe_name(name, "Kurzname")
    plan = daten.get("plan", "manuell")
    if plan not in PLAENE:
        raise Fehler("Unbekannter Zeitplan.")
    s = next((x for x in liste if x["name"] == name), None)
    neu = s is None
    if neu:
        s = {"name": name}
        liste.append(s)
    alte_datei = s.get("datei")
    s.update({"datei": datei, "plan": plan, "uhrzeit": daten.get("uhrzeit", s.get("uhrzeit", "03:00")),
              "tag": daten.get("tag", s.get("tag", "mo"))})
    on_calendar(s["plan"], s["uhrzeit"], s["tag"])   # prüft die Angaben vor dem Schreiben
    inhalt = daten.get("inhalt")
    if inhalt is None and neu:
        raise Fehler(tr("Das Skript ist leer."))
    if inhalt is not None:
        if len(inhalt) > 2_000_000:
            raise Fehler(tr("Das Skript ist zu groß (höchstens 2 MB)."))
        schreibe_datei(_pfad(s), inhalt.replace("\r\n", "\n"), 0o700)
        if alte_datei and alte_datei != datei:
            try:
                os.unlink(os.path.join(ORDNER, name, alte_datei))
            except FileNotFoundError:
                pass
    _schreibe_units(s)
    _speichere(liste)
    return s


def inhalt(name):
    s = _finde(name)
    try:
        with open(_pfad(s), encoding="utf-8", errors="replace") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def _finde(name):
    s = next((x for x in lade() if x["name"] == name), None)
    if not s:
        raise Fehler(tr("Skript nicht gefunden."), 404)
    return s


def starten(name):
    s = _finde(name)
    dienst, _ = _units(s)
    return AUFTRAEGE.starte(f"{s['datei']} starten", [["systemctl", "start", "--no-block", dienst]])


def loeschen(name):
    liste = lade()
    s = _finde(name)
    dienst, timer = _units(s)
    run(["systemctl", "disable", "--now", timer])
    for unit in (dienst, timer):
        try:
            os.unlink(os.path.join(SYSTEMD_DIR, unit))
        except FileNotFoundError:
            pass
    run(["systemctl", "daemon-reload"])
    liste = [x for x in liste if x["name"] != name]
    _speichere(liste)
    for wurzel, ordner, dateien in os.walk(os.path.join(ORDNER, name), topdown=False):
        for d in dateien:
            os.unlink(os.path.join(wurzel, d))
        for o in ordner:
            os.rmdir(os.path.join(wurzel, o))
    try:
        os.rmdir(os.path.join(ORDNER, name))
    except OSError:
        pass


def _zustand(s):
    dienst, timer = _units(s)
    _, out = run(["systemctl", "show", dienst, "-p", "ActiveState,Result,ExecMainExitTimestamp,ExecMainStatus", "--timestamp=unix"], timeout=10)
    werte = dict(z.split("=", 1) for z in out.splitlines() if "=" in z)
    ergebnis = tr("noch nie")
    zuletzt = ""
    ts = werte.get("ExecMainExitTimestamp", "").lstrip("@").strip()
    if ts.isdigit() and int(ts) > 0:
        zuletzt = int(ts)
        ergebnis = "erfolgreich" if werte.get("Result") == "success" and werte.get("ExecMainStatus", "0") == "0" else "fehler"
    if werte.get("ActiveState") in ("activating", "active"):
        ergebnis = "laeuft"
    naechster = ""
    if s["plan"] != "manuell":
        _, out = run(["systemctl", "show", timer, "-p", "NextElapseUSecRealtime", "--timestamp=unix"], timeout=10)
        wert = out.strip().split("=", 1)[-1].lstrip("@")
        naechster = int(wert) if wert.isdigit() else ""
    return {"ergebnis": ergebnis, "zuletzt": zuletzt, "naechster": naechster}


def status():
    ergebnis = []
    for s in lade():
        e = dict(s)
        e["sprache"] = SPRACHEN.get(os.path.splitext(s["datei"])[1], ("?",))[0]
        e.update(_zustand(s))
        ergebnis.append(e)
    return ergebnis


def protokoll(name):
    s = _finde(name)
    dienst, _ = _units(s)
    _, out = run(["journalctl", "-u", dienst, "-n", "200", "--no-pager", "-o", "short-iso"], timeout=20)
    return out.strip() or tr("Noch kein Lauf.")


def export_json():
    return json.dumps(lade(), ensure_ascii=False)
