"""Benachrichtigungscenter: Verlauf und Einstellungen (eine JSON-Datei pro Benutzer).

Der Benachrichtigungsdienst (creative-notifyd) schreibt jede Meldung hierher, die Taskleiste liest
die Datei nur mit (Glocke mit Zähler, Liste im Center). Änderungen aus dem Center (löschen,
gelesen, Nicht stören, Quelle stumm) schickt die Taskleiste per D-Bus an den Dienst – so gibt es
nur einen, der schreibt.

Quellen mit eigenem Namen im Center: E-Mail (Mail), Discord, WhatsApp – alles andere unter „Andere“.
"""

import json
import os
import tempfile
import time
from pathlib import Path

MAX_EINTRAEGE = 100

# Quelle → Desktop-Datei (zum Öffnen der App) und Erkennungsmerkmale
QUELLEN = {
    "mail": {"desktop": "creative-mail.desktop", "namen": ("mail", "creative mail", "creative-mail")},
    "discord": {"desktop": "discord.desktop", "namen": ("discord",)},
    "whatsapp": {"desktop": "creative-whatsapp.desktop", "namen": ("whatsapp", "creative-whatsapp")},
}

STANDARD = {"eintraege": [], "next": 1, "dnd": False, "stumm": [], "mailPruefen": True}


def state_dir():
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "gibeon"


def verlauf_datei():
    return state_dir() / "benachrichtigungen.json"


def quelle(app, desktop_entry=""):
    """„mail“, „discord“, „whatsapp“ oder "" für andere Programme."""
    a = (app or "").strip().lower()
    d = (desktop_entry or "").strip().lower().removesuffix(".desktop")
    for key, q in QUELLEN.items():
        if a in q["namen"] or d in q["namen"] or d == q["desktop"].removesuffix(".desktop"):
            return key
    return ""


def lesen(pfad=None):
    pfad = Path(pfad or verlauf_datei())
    try:
        data = json.loads(pfad.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError
    except (OSError, ValueError):
        data = {}
    out = {**STANDARD, **{k: v for k, v in data.items() if k in STANDARD}}
    out["eintraege"] = [e for e in out["eintraege"] if isinstance(e, dict) and "id" in e][-MAX_EINTRAEGE:]
    out["stumm"] = [s for s in out["stumm"] if isinstance(s, str)]
    return out


class Verlauf:
    """Gehört dem Benachrichtigungsdienst – nur er schreibt die Datei."""

    def __init__(self, pfad=None):
        self.pfad = Path(pfad or verlauf_datei())
        self.data = lesen(self.pfad)

    # ---- Abfragen ---------------------------------------------------------------------------
    @property
    def dnd(self):
        return bool(self.data["dnd"])

    @property
    def mail_pruefen(self):
        return bool(self.data["mailPruefen"])

    def stumm(self, q, app=""):
        key = q or ("app:" + (app or "").strip().lower())
        return key in self.data["stumm"]

    def eintrag(self, hid):
        return next((e for e in self.data["eintraege"] if e["id"] == hid), None)

    # ---- Ändern -----------------------------------------------------------------------------
    def neu(self, app, summary, body, icon="", desktop="", q=""):
        hid = "h%d" % self.data["next"]
        self.data["next"] += 1
        self.data["eintraege"].append({
            "id": hid, "app": app, "quelle": q, "summary": summary, "body": body, "icon": icon,
            "desktop": desktop or (QUELLEN[q]["desktop"] if q in QUELLEN else ""),
            "zeit": time.time(), "gelesen": False})
        self.data["eintraege"] = self.data["eintraege"][-MAX_EINTRAEGE:]
        self.speichern()
        return hid

    def entfernen(self, hid):
        vorher = len(self.data["eintraege"])
        self.data["eintraege"] = [e for e in self.data["eintraege"] if e["id"] != hid]
        if len(self.data["eintraege"]) != vorher:
            self.speichern()

    def alle_entfernen(self, q=None):
        """Alles löschen – oder nur eine Quelle („mail“, „discord“, „whatsapp“, „andere“)."""
        if q is None or q == "":
            self.data["eintraege"] = []
        else:
            self.data["eintraege"] = [e for e in self.data["eintraege"]
                                      if (e.get("quelle") or "andere") != q]
        self.speichern()

    def gelesen(self):
        if any(not e.get("gelesen") for e in self.data["eintraege"]):
            for e in self.data["eintraege"]:
                e["gelesen"] = True
            self.speichern()

    def setze_dnd(self, an):
        self.data["dnd"] = bool(an)
        self.speichern()

    def setze_stumm(self, key, an):
        s = [x for x in self.data["stumm"] if x != key]
        if an:
            s.append(key)
        self.data["stumm"] = s
        self.speichern()

    def setze_mail(self, an):
        self.data["mailPruefen"] = bool(an)
        self.speichern()

    def speichern(self):
        self.pfad.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.pfad.parent, prefix=".benachrichtigungen-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False)
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.pfad)
        except OSError:
            try:
                os.unlink(tmp)
            except OSError:
                pass
