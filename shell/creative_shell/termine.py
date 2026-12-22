"""Eigene Termine (lokal, ohne Konto) – trägt Gibeon per Sprache ein, das Kalender-Widget zeigt sie
zusammen mit den Terminen aus iCal-Adressen.

Datei: ~/.local/share/gibeon/termine.json  → [{"id", "titel", "start": "YYYY-MM-DDTHH:MM", "ganztag": bool}]
"""
import datetime as dt
import json
import os
import secrets
from pathlib import Path


def datei():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "gibeon" / "termine.json"


def alle():
    try:
        daten = json.loads(datei().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [t for t in daten if isinstance(t, dict) and isinstance(t.get("start"), str) and isinstance(t.get("titel"), str)]


def _speichern(liste):
    p = datei()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".neu")
    tmp.write_text(json.dumps(sorted(liste, key=lambda t: t["start"]), ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def neu(titel, datum, zeit=None):
    """zeit: (stunde, minute) oder None (ganzer Tag) → der neue Termin."""
    start = dt.datetime.combine(datum, dt.time(*zeit)) if zeit else dt.datetime.combine(datum, dt.time(0, 0))
    t = {"id": secrets.token_hex(6), "titel": str(titel)[:120], "start": start.strftime("%Y-%m-%dT%H:%M"),
         "ganztag": zeit is None}
    _speichern(alle() + [t])
    return t


def am(datum):
    tag = datum.strftime("%Y-%m-%d")
    return [t for t in alle() if t["start"].startswith(tag)]


def passend(datum=None, titel="", zeit=None):
    """Termine, die zur Beschreibung passen (Tag, Teil des Titels, Uhrzeit)."""
    kand = am(datum) if datum else [t for t in alle() if t["start"] >= dt.date.today().isoformat()]
    if titel:
        klein = titel.lower()
        kand = [t for t in kand if klein in t["titel"].lower() or t["titel"].lower() in klein]
    if zeit:
        kand = [t for t in kand if not t.get("ganztag") and t["start"][11:16] == f"{zeit[0]:02d}:{zeit[1]:02d}"]
    return kand


def loeschen(ids):
    ids = set(ids)
    vorher = alle()
    _speichern([t for t in vorher if t.get("id") not in ids])
    return len(vorher) - len(alle())


def kommende(tage=45, jetzt=None):
    """Im Format des Kalender-Widgets: {"title", "start", "allDay", "lokal": True}."""
    jetzt = jetzt or dt.datetime.now()
    von = jetzt.date().isoformat()
    bis = (jetzt.date() + dt.timedelta(days=tage)).isoformat()
    return [{"title": t["titel"], "start": t["start"], "allDay": bool(t.get("ganztag")), "lokal": True}
            for t in alle() if von <= t["start"][:10] < bis]
