"""Startmenü im Aurora-Design: Startseite mit „Angeheftet“ und „Zuletzt geöffnet“, Suche fragt auf Wunsch die KI."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QML = (ROOT / "shell/creative_shell/qml/surfaces/StartMenu.qml").read_text(encoding="utf-8")
APPS = (ROOT / "shell/creative_shell/apps.py").read_text(encoding="utf-8")


def test_startseite():
    for teil in ('objectName: "startHome"', "model: apps.startPins", "model: apps.recent",
                 'objectName: "allAppsButton"', 'objectName: "startPinRow"', "apps.pinStart(", "apps.unpinStart("):
        assert teil in QML, teil
    for teil in ("startPins = Property", "recent = Property", "def pinStart", "def unpinStart", "def isStartPinned"):
        assert teil in APPS, teil


def test_ki_aus_der_suche():
    assert 'I18n.tr("In Gibeon OS suchen oder AI fragen…")' in QML
    assert "kiHelper.openChat(root.screenName" in QML
    ki = (ROOT / "shell/creative_shell/ki.py").read_text(encoding="utf-8")
    assert "chatRequested = Signal(str, str)" in ki
    wall = (ROOT / "shell/creative_shell/qml/surfaces/Wallpaper.qml").read_text(encoding="utf-8")
    assert "function onChatRequested(screen, text)" in wall


def test_grundausstattung_der_startseite():
    cfg = (ROOT / "shell/creative_shell/config.py").read_text(encoding="utf-8")
    assert '"startPins": []' in cfg and '"startPinsSet": False' in cfg
