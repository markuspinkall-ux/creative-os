"""Sperrbildschirm im Aurora-Look: Passwortfeld weiß, Entsperr-Knopf Indigo – ohne doppelte Eigenschaften."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sperre", ROOT / "shell/lockscreen/style-lockscreen.py")
sperre = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sperre)

BEISPIEL = """RowLayout {
    PlasmaExtras.PasswordField {
        id: passwordBox
        font.pointSize: 10
        leftPadding: 4
        Keys.onPressed: event => {
            if (event.key === Qt.Key_Space) { wake() }
        }
    }
    PlasmaComponents3.Button {
        id: loginButton
        icon.name: "go-next"
        onClicked: sessionManager.startLogin()
    }
}
"""


def test_feld_und_knopf():
    out = sperre.style_mainblock(BEISPIEL)
    assert "CREATIVE AURORA FIELD" in out and "CREATIVE AURORA BUTTON" in out
    assert out.count("leftPadding") == 1                  # KDE setzt es schon – nicht doppelt
    assert 'color: "#ffffff"' in out and '"#4f5be3"' in out
    assert sperre.style_mainblock(out) == out              # zweimal anwenden ändert nichts


def test_unbekannte_struktur_bleibt():
    assert sperre.style_mainblock("Item { }") is None


def test_feld_wie_anmeldung():
    beispiel = (
        "RowLayout {\n    id: passwordLayout\n    PlasmaExtras.PasswordField {\n        id: passwordBox\n"
        "        font.pointSize: Kirigami.Theme.defaultFont.pointSize + 1\n        Layout.fillWidth: true\n    }\n"
        "    PlasmaComponents3.Button {\n        id: loginButton\n"
        "        Layout.preferredHeight: passwordBox.implicitHeight\n"
        "        Layout.preferredWidth: loginButton.Layout.preferredHeight\n    }\n}\n")
    out = sperre.style_mainblock(beispiel)
    assert "font.pointSize" not in out and "font.pixelSize: 16" in out and "Layout.preferredHeight: 50" in out
    assert "passwordBox.implicitHeight" not in out and "Layout.preferredWidth: 38" in out
    assert "Layout.leftMargin: -(44" in out and "rightActions: []" in out
    assert sperre.style_mainblock(out) == out
