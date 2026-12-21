"""Entwickler-Widget „jetzt online“: Zustimmung, Nachfrage, Meldung „PC läuft“, Anzeige, Sammelstelle."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))

from creative_shell import entwickler as E  # noqa: E402
from creative_shell import region as R  # noqa: E402


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


def test_neue_zustimmung_umfasst_online(cfg):
    R.set_consent(True)
    assert R.consent() is True and R.online_consent()
    assert not R.online_question_due()
    R.set_consent(False)
    assert not R.online_consent()


def test_bisherige_zustimmung_wird_einmal_gefragt(cfg):
    R.save({"melden": True, "gemeldet": "2026-11"})           # Zustimmung von vor „jetzt online“
    assert not R.online_consent() and R.online_question_due()
    for _ in range(R.ONLINE_FRAGEN):
        R.online_asked()
    assert not R.online_question_due()                       # höchstens dreimal fragen
    R.save({"melden": True})
    R.set_online_consent(False)                              # „Nein danke“
    assert not R.online_question_due() and R.consent() is True   # Monatsmeldung bleibt
    R.save({"melden": False})
    assert not R.online_question_due()                       # wer nie zugestimmt hat, wird nicht gefragt


def test_antwort_erkennen():
    ja = "/org/freedesktop/Notifications: org.freedesktop.Notifications.ActionInvoked (uint32 7, 'online-ja')"
    nein = "/org/freedesktop/Notifications: org.freedesktop.Notifications.ActionInvoked (uint32 7, 'online-nein')"
    zu = "/org/freedesktop/Notifications: org.freedesktop.Notifications.NotificationClosed (uint32 7, uint32 2)"
    assert R.antwort_aus_monitor(ja, 7) == "ja"
    assert R.antwort_aus_monitor(nein, 7) == "nein"
    assert R.antwort_aus_monitor(zu, 7) == "zu"
    assert R.antwort_aus_monitor(ja.replace("uint32 7", "uint32 17"), 7) is None    # andere Mitteilung


def test_ping_nur_mit_zustimmung(cfg, monkeypatch):
    sent = []

    class Antwort:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(R.urllib.request, "urlopen", lambda req, timeout: (sent.append(req), Antwort())[1])
    monkeypatch.setattr(R, "endpoint", lambda: "https://sammel.example")
    monkeypatch.setattr(R, "country", lambda: "DE")
    R.save({"melden": True})
    assert not R.ping_online() and not sent                  # nur Monatsmeldung erlaubt
    R.set_online_consent(True)
    assert R.ping_online()
    assert sent[0].full_url == "https://sammel.example/online"
    assert json.loads(sent[0].data) == {"land": "DE"}        # nur das Land


def test_widget_zahlen():
    data = {"monat": "2026-12", "installationen": {"DE": 10, "AT": 2}, "aktiv": {"DE": 8},
            "online": {"jetzt": {"DE": 3, "CH": 1}, "verlauf": [[0, 1], [1, 4], [2, 4]]}}
    n, laender, verlauf = E.online_stand(data)
    assert n == 4 and laender == "DE 3 · CH 1" and verlauf == [1, 4, 4]
    rows = {r["code"]: r for r in E.regionen_rows(data)}
    assert rows["DE"]["online"] == 3 and rows["CH"]["online"] == 1 and rows["AT"]["online"] == 0
    assert E.online_stand({"installationen": {}})[0] == -1   # alte Sammelstelle ohne „online“


@pytest.mark.skipif(shutil.which("node") is None, reason="Node fehlt")
def test_sammelstelle():
    out = subprocess.run(["node", str(ROOT / "tests/regionen_worker_probe.mjs")], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stdout + out.stderr


def test_einwilligungstexte_nennen_online():
    for f in ("settings/creative_settings/qml/pages/SystemPage.qml", "welcome/creative_welcome/qml/Main.qml"):
        assert "alle 15 Minuten „PC läuft“" in (ROOT / f).read_text(encoding="utf-8"), f
    toml = (ROOT / "tools/regionen-worker/wrangler.toml").read_text()
    assert 'new_sqlite_classes = ["Online"]' in toml
