"""Neue E-Mails im Hintergrund melden – auch wenn Mail geschlossen ist.

Nutzt das Konto, das in Mail angemeldet ist (Einstellungen von Mail, Passwort im Schlüsselbund),
und fragt alle zwei Minuten nur den Posteingang ab: STATUS (UIDNEXT) und bei Bedarf die Kopfzeilen
der neuen, ungelesenen Mails. Beim allerersten Durchlauf wird nur der Stand gemerkt – es gibt also
keine Flut für alte, ungelesene Mails.
"""

import email.utils
import json
import re
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, QTimer, Signal

from .verlauf import state_dir

INTERVALL_MS = 120_000
MAX_MELDUNGEN = 5          # mehr auf einmal: eine Sammelmeldung


def _mailcore():
    for base in (Path(__file__).resolve().parents[2] / "mail", Path("/usr/lib/creative-mail")):
        if (base / "mailcore.py").exists():
            if str(base) not in sys.path:
                sys.path.insert(0, str(base))
            import mailcore
            return mailcore
    return None


def konto_einstellungen():
    """Das Konto aus Mail (dict) oder None."""
    s = QSettings("Creative OS", "Creative Mail")
    raw = s.value("account", "", type=str)
    if not raw:
        return None
    try:
        cfg = json.loads(raw)
    except (ValueError, TypeError):
        return None
    return cfg if isinstance(cfg, dict) and cfg.get("address") and cfg.get("imap_host") else None


def _stand_datei():
    return state_dir() / "mail-stand.json"


def stand_lesen():
    try:
        return json.loads(_stand_datei().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def stand_schreiben(stand):
    try:
        _stand_datei().parent.mkdir(parents=True, exist_ok=True)
        _stand_datei().write_text(json.dumps(stand), encoding="utf-8")
    except OSError:
        pass


def status_werte(text):
    """„INBOX (UIDNEXT 120 UIDVALIDITY 5)“ → {"UIDNEXT": 120, "UIDVALIDITY": 5}"""
    return {k.upper(): int(v) for k, v in re.findall(r"(UIDNEXT|UIDVALIDITY)\s+(\d+)", text, re.I)}


def absender(value, header_text):
    name, addr = email.utils.parseaddr(header_text(value or ""))
    return name or addr or ""


def pruefen(account, stand, mailcore):
    """Neue ungelesene Mails seit dem letzten Mal: ([(absender, betreff)], neuer Stand)."""
    with account._lock:
        conn = account._imap()
        folder = account.folder_for("INBOX") or "INBOX"
        typ, data = conn.status(mailcore.quote(folder), "(UIDNEXT UIDVALIDITY)")
        if typ != "OK" or not data:
            return [], stand
        werte = status_werte(data[0].decode(errors="replace") if isinstance(data[0], bytes) else str(data[0]))
        nxt, valid = werte.get("UIDNEXT"), werte.get("UIDVALIDITY")
        if not nxt:
            return [], stand
        neu_stand = {"konto": account.address, "uidnext": nxt, "uidvalidity": valid}
        if (stand.get("konto") != account.address or stand.get("uidvalidity") != valid
                or not stand.get("uidnext")):
            return [], neu_stand                         # erster Durchlauf: nur merken
        alt = int(stand["uidnext"])
        if nxt <= alt:
            return [], neu_stand
        account._select(folder, readonly=True)
        typ, data = conn.uid("SEARCH", None, "UID", f"{alt}:*", "UNSEEN")
        uids = [int(u) for u in (data[0] or b"").split()] if typ == "OK" and data else []
        uids = [u for u in uids if u >= alt]
        mails = []
        for uid in uids[-MAX_MELDUNGEN:]:
            typ, d = conn.uid("FETCH", str(uid), "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
            if typ != "OK" or not d or not isinstance(d[0], tuple):
                continue
            msg = email.message_from_bytes(d[0][1])
            mails.append((absender(msg.get("From"), mailcore.header_text),
                          mailcore.header_text(msg.get("Subject") or "")))
        mehr = max(0, len(uids) - MAX_MELDUNGEN)
        if mehr:
            mails.append(("", str(mehr)))
        return mails, neu_stand


class MailCheck(QObject):
    """Läuft im Benachrichtigungsdienst; meldet neue Mails über das Signal neueMail."""
    neueMail = Signal(str, str)           # Absender, Betreff  (Absender "" = Sammelmeldung, Betreff = Anzahl)

    def __init__(self, darf_pruefen, parent=None):
        super().__init__(parent)
        self._darf = darf_pruefen          # Funktion → bool (Schalter im Center)
        self._account = None
        self._konto = None
        self._busy = False
        self._fehler = 0          # Fehler hintereinander: dann länger warten (2, 4, 8 … bis 30 Minuten)
        self._pause = 0
        self._timer = QTimer(self, interval=INTERVALL_MS)
        self._timer.timeout.connect(self.jetzt)
        self._timer.start()
        QTimer.singleShot(20_000, self.jetzt)       # kurz nach dem Anmelden das erste Mal

    def jetzt(self, sofort=False):
        if self._busy or not self._darf():
            return
        if self._pause > 0 and not sofort:
            self._pause -= 1
            return
        cfg = konto_einstellungen()
        if not cfg:
            self._account = None
            return
        mailcore = _mailcore()
        if mailcore is None:
            return
        if self._account is None or cfg != self._konto:
            self._account, self._konto = mailcore.MailAccount(cfg), cfg
        self._busy = True
        threading.Thread(target=self._lauf, args=(self._account, mailcore), daemon=True).start()

    def _lauf(self, account, mailcore):
        try:
            mails, stand = pruefen(account, stand_lesen(), mailcore)
            stand_schreiben(stand)
            self._fehler = 0
            for von, betreff in mails:
                self.neueMail.emit(von, betreff)
        except Exception as exc:                      # Netz weg, Passwort fehlt … später wieder
            print("Mail-Prüfung:", exc)
            account._conn = None
            self._fehler += 1
            self._pause = min(15, 2 ** (self._fehler - 1) - 1)
        finally:
            self._busy = False
