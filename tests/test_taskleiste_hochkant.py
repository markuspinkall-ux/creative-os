"""Schmale Taskleiste (Monitor hochkant): Vorschlag „C · Mittig“ mit „⋯“-Überlauf."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QML = ROOT / "shell" / "creative_shell" / "qml"


def test_taskleiste_schaltet_unter_1300_px_um():
    bar = (QML / "surfaces" / "Taskbar.qml").read_text(encoding="utf-8")
    assert "readonly property bool schmal: width > 0 && width < 1300" in bar
    assert "x: root.schmal ? Math.round((parent.width - width) / 2) : 12" in bar          # Programme mittig
    assert "visible: index < root.sichtbarAnzahl" in bar                                 # was nicht passt, versteckt
    assert "shell.toggleUeberlauf(root.screenName, root.restItems" in bar                # … hinter „⋯“
    assert "visible: jahreszeit.snowSeason && !root.schmal" in bar and "kompakt: true" in bar
    assert 'root.schmal ? Qt.formatTime(now, "HH:mm")' in bar                            # nur Uhrzeit
    assert "schmal: root.schmal" in bar
    assert "40 + abstand" in bar                                                         # Ziehen passt zum Abstand


def test_kapsel_hat_eigenen_zustand_und_korb_im_ueberlauf():
    k = (QML / "surfaces" / "TrayKapsel.qml").read_text(encoding="utf-8")
    assert "readonly property bool offen: schmal ? lokalOffen : shell.trayOffen" in k
    assert "visible: !root.schmal" in k
    u = (QML / "surfaces" / "Ueberlauf.qml").read_text(encoding="utf-8")
    assert "tasks.activate(root.screenName, modelData.key, modelData.desktopId)" in u
    assert "shell.toggleTrashMenu(root.screenName)" in u


def test_shell_kennt_ueberlauf():
    main = (ROOT / "shell" / "creative_shell" / "__main__.py").read_text(encoding="utf-8")
    assert '"ueberlauf")' in main and '"Ueberlauf.qml"' in main
    assert "def toggleUeberlauf(self, name, items, x):" in main
    assert "ueberlaufOpenOn = Property" in main and "ueberlauf = Property" in main


def test_sichtbare_anzahl_rechnet_richtig():
    # gleiche Rechnung wie in Taskbar.qml: Platz für die Mitte, ein Platz für „⋯“
    def sichtbar(breite, seiten, n, abstand=8):
        platz = breite - 2 * seiten - 40
        alle = (platz + abstand) // (40 + abstand) - 1
        return n if alle >= n else max(0, alle - 1)
    assert sichtbar(1080, 250, 12) == 9
    assert sichtbar(1080, 250, 6) == 6       # passt alles: kein Programm im Überlauf
    assert sichtbar(800, 250, 12) == 3
