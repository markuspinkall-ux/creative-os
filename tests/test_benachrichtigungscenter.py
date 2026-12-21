"""Benachrichtigungscenter: Verlauf, Nicht stören, stumme Quellen, Mail-Prüfung im Hintergrund."""

import importlib
import json
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytest.importorskip("PySide6")
sys.path.insert(0, str(ROOT / "notify"))
sys.path.insert(0, str(ROOT / "shell"))
sys.path.insert(0, str(ROOT / "mail"))

from creative_notify import verlauf as V  # noqa: E402
from creative_notify import mailcheck as M  # noqa: E402


@pytest.fixture
def center(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    main = importlib.import_module("creative_notify.__main__")
    c = main.Center(verlauf=V.Verlauf(tmp_path / "v.json"))
    started = []
    monkeypatch.setattr(main, "starte_app", started.append)
    c.started = started
    return c


def test_quellen_erkennen():
    assert V.quelle("Discord") == "discord"
    assert V.quelle("WhatsApp") == "whatsapp"
    assert V.quelle("Electron", "creative-whatsapp") == "whatsapp"
    assert V.quelle("Mail", "creative-mail") == "mail"
    assert V.quelle("Steam") == ""


def test_meldungen_landen_im_verlauf(center):
    center.notify("Discord", 0, "", "Lena", "Zockst du heute?", [], {}, -1)
    center.notify("WhatsApp", 0, "", "Kathrin", "Milch?", [], {"desktop-entry": "creative-whatsapp"}, -1)
    center.notify("Steam", 0, "", "Fortschritt", "", [], {"transient": True}, -1)      # flüchtig: nicht merken
    e = center.verlauf.data["eintraege"]
    assert [x["quelle"] for x in e] == ["discord", "whatsapp"]
    assert e[1]["desktop"] == "creative-whatsapp.desktop"
    assert len(center._items) == 3                                                       # eingeblendet wurden alle
    data = json.loads((center.verlauf.pfad).read_text())
    assert len(data["eintraege"]) == 2


def test_aktualisierte_meldung_ersetzt_den_eintrag(center):
    nid = center.notify("Firefox", 0, "", "Download 10 %", "", [], {}, -1)
    center.notify("Firefox", nid, "", "Download 90 %", "", [], {}, -1)
    assert [e["summary"] for e in center.verlauf.data["eintraege"]] == ["Download 90 %"]


def test_nicht_stoeren_und_stumm(center):
    center.verlauf.setze_dnd(True)
    center.notify("Discord", 0, "", "Lena", "Hi", [], {}, -1)
    assert not center._items and len(center.verlauf.data["eintraege"]) == 1               # nur ins Center
    center.notify("Akku", 0, "", "Akku fast leer", "5 %", [], {"urgency": 2}, -1)
    assert len(center._items) == 1                                                       # Kritisches kommt durch
    center.verlauf.setze_dnd(False)
    center.verlauf.setze_stumm("whatsapp", True)
    center.notify("WhatsApp", 0, "", "Kathrin", "Hi", [], {}, -1)
    assert all(e["quelle"] != "whatsapp" for e in center.verlauf.data["eintraege"])


def test_oeffnen_startet_die_app_und_entfernt(center):
    center.notify("Discord", 0, "", "Lena", "Hi", [], {}, -1)
    hid = center.verlauf.data["eintraege"][0]["id"]
    center._items = []                       # Einblendung schon weg
    center.oeffnen(hid)
    assert center.started == ["discord.desktop"]
    assert not center.verlauf.data["eintraege"]


def test_gelesen_und_loeschen_nach_quelle(tmp_path):
    v = V.Verlauf(tmp_path / "v.json")
    v.neu("Mail", "A", "", q="mail")
    v.neu("Steam", "B", "")
    v.gelesen()
    assert all(e["gelesen"] for e in v.data["eintraege"])
    v.alle_entfernen("andere")
    assert [e["summary"] for e in v.data["eintraege"]] == ["A"]
    for i in range(V.MAX_EINTRAEGE + 5):
        v.neu("X", str(i), "")
    assert len(v.data["eintraege"]) == V.MAX_EINTRAEGE


# ---- Mail im Hintergrund ---------------------------------------------------------------------
class FakeConn:
    def __init__(self, uidnext, unseen, mails):
        self.uidnext, self.unseen, self.mails = uidnext, unseen, mails

    def status(self, folder, what):
        return "OK", [f'"INBOX" (UIDNEXT {self.uidnext} UIDVALIDITY 7)'.encode()]

    def uid(self, cmd, *args):
        if cmd == "SEARCH":
            return "OK", [" ".join(str(u) for u in self.unseen).encode()]
        uid = int(args[0])
        frm, subj = self.mails[uid]
        return "OK", [(b"x", f"From: {frm}\r\nSubject: {subj}\r\n\r\n".encode())]


class FakeAccount:
    def __init__(self, conn):
        self.address, self._lock, self.conn = "markus@example.org", threading.RLock(), conn

    def _imap(self):
        return self.conn

    def folder_for(self, _f):
        return "INBOX"

    def _select(self, *_a, **_k):
        return self.conn


def test_mail_erster_lauf_meldet_nichts_dann_nur_neue():
    import mailcore
    conn = FakeConn(100, [50, 60], {})
    mails, stand = M.pruefen(FakeAccount(conn), {}, mailcore)
    assert mails == [] and stand["uidnext"] == 100            # alte Ungelesene: keine Flut
    conn.uidnext, conn.unseen = 103, [60, 100, 102]
    conn.mails = {100: ('"DHL" <info@dhl.de>', "Ihre Sendung kommt heute"),
                  102: ("github@noreply.github.com", "=?utf-8?q?Pull_Request_=C3=BCbernommen?=")}
    mails, stand = M.pruefen(FakeAccount(conn), stand, mailcore)
    assert mails == [("DHL", "Ihre Sendung kommt heute"), ("github@noreply.github.com", "Pull Request übernommen")]
    assert stand["uidnext"] == 103
    mails, _ = M.pruefen(FakeAccount(conn), stand, mailcore)
    assert mails == []


def test_mail_viele_auf_einmal_gibt_sammelmeldung():
    import mailcore
    conn = FakeConn(200, list(range(200, 209)), {u: ("a@b.c", str(u)) for u in range(200, 209)})
    stand = {"konto": "markus@example.org", "uidnext": 200, "uidvalidity": 7}
    conn.uidnext = 209
    mails, _ = M.pruefen(FakeAccount(conn), stand, mailcore)
    assert len(mails) == M.MAX_MELDUNGEN + 1 and mails[-1] == ("", "4")


def test_center_in_der_taskleiste(tmp_path):
    """Eigener Prozess: eine Qt-Anwendung hier würde spätere Tests mit QApplication stören."""
    import os
    import subprocess
    code = f"""
import sys
sys.path[:0] = [{str(ROOT / 'notify')!r}, {str(ROOT / 'shell')!r}]
from PySide6.QtCore import QCoreApplication
app = QCoreApplication([])
from creative_notify import verlauf as V
v = V.Verlauf({str(tmp_path / 'gibeon' / 'benachrichtigungen.json')!r})
v.neu("Discord", "Lena", "Hi", q="discord")
v.neu("Steam", "Download fertig", "")
from creative_shell.benachrichtigungen import NoticeCenter
n = NoticeCenter()
assert n.unread == 2, n.unread
assert [i["quelle"] for i in n.items] == ["andere", "discord"]
assert [s["key"] for s in n.sources] == ["mail", "discord", "whatsapp"]
print("ok")
"""
    env = dict(os.environ, XDG_STATE_HOME=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path / "cfg"),
               QT_QPA_PLATFORM="offscreen")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=60)
    assert out.stdout.strip().endswith("ok"), out.stderr


def test_eingebaut():
    tray = (ROOT / "shell/creative_shell/qml/surfaces/TrayIcons.qml").read_text(encoding="utf-8")
    assert "shell.toggleNotices" in tray and "notices.unread" in tray
    main = (ROOT / "shell/creative_shell/__main__.py").read_text(encoding="utf-8")
    assert '"notices": NoticeCenter()' in main and '"NoticeMenu.qml"' in main
    for d in ("icons", "icons-light"):
        for name in ("bell", "bell-off", "mail"):
            assert (ROOT / "shell/creative_shell/qml/Creative" / d / f"{name}.svg").exists()
