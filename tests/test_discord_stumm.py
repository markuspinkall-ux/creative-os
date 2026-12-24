"""Discord komplett stumm: gemeinsame Datei, Schalter im Benachrichtigungscenter, Tray-Menü der App."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))


def test_stumm_datei(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from creative_shell import benachrichtigungen as b
    assert b.discord_stumm() is False                        # ohne Datei: Ton an
    b.discord_stumm_setzen(True)
    assert (tmp_path / "creative-os" / "discord.conf").read_text() == "stumm=1\n" and b.discord_stumm()
    b.discord_stumm_setzen(False)
    assert b.discord_stumm() is False


def test_center_schalter(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    from PySide6.QtCore import QCoreApplication
    QCoreApplication.instance() or QCoreApplication([])
    from creative_shell import benachrichtigungen as b
    c = b.NoticeCenter()
    dc = next(q for q in c.sources if q["key"] == "discord")
    assert dc["tonAus"] is False
    c.setTonAus("discord", True)
    assert next(q for q in c.sources if q["key"] == "discord")["tonAus"] is True
    assert all(not q["tonAus"] for q in c.sources if q["key"] != "discord")
    c.setTonAus("whatsapp", True)                            # nur Discord
    assert not (tmp_path / "creative-os" / "whatsapp.conf").exists()


def test_app_und_menue():
    js = (ROOT / "webbrowser" / "app" / "discord" / "main.js").read_text(encoding="utf-8")
    assert "wc.setAudioMuted(stumm)" in js and "win.webContents.setAudioMuted(stumm)" in js
    assert "fs.watchFile(stummFile()" in js and "'creative-os', 'discord.conf'" in js
    assert "T('Stumm (kein Ton, auch kein Sprachchat)'), type: 'checkbox', checked: stumm" in js
    qml = (ROOT / "shell" / "creative_shell" / "qml" / "surfaces" / "NoticeMenu.qml").read_text(encoding="utf-8")
    assert 'notices.setTonAus("discord", v)' in qml
