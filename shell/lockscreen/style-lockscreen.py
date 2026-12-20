#!/usr/bin/python3
"""Apply visual-only additions to the installed KDE lock screen."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
import re
import sys
from pathlib import Path

START = '    // BEGIN CREATIVE LOCKSCREEN STYLE\n'
END = '    // END CREATIVE LOCKSCREEN STYLE\n'
STYLE = '''    // BEGIN CREATIVE LOCKSCREEN STYLE
    // Aurora-Design (seit Dez. 2026 fest): hell, Akzent Indigo – wie Anmeldung und Schreibtisch
    readonly property bool creativeLight: true
    Kirigami.Theme.textColor: "#1b1f3a"
    Kirigami.Theme.backgroundColor: "#ffffff"
    Kirigami.Theme.highlightColor: "#4f5be3"
    Kirigami.Theme.highlightedTextColor: "#ffffff"
    Kirigami.Theme.negativeTextColor: "#d23c45"

    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 28
        text: "Gibeon OS · gesperrt"
        color: "#5c6283"
        font.family: "Arial"
        font.pixelSize: 13
    }
    // END CREATIVE LOCKSCREEN STYLE
'''


def style(text):
    if START in text:
        start = text.index(START)
        end = text.index(END, start) + len(END)
        text = text[:start] + text[end:]
    lines = text.splitlines(keepends=True)
    matches = [i for i, line in enumerate(lines) if line.strip() == 'Kirigami.Theme.colorSet: Kirigami.Theme.Complementary']
    if len(matches) != 1:
        raise ValueError(tr("KDE-Sperrbildschirm hat eine unbekannte Struktur; keine Änderung vorgenommen."))
    lines.insert(matches[0] + 1, STYLE)
    text = ''.join(lines)
    if "import QtCore as QtCore" not in text:   # für die Design-Einstellung (Settings, StandardPaths)
        first = text.index("import ")
        text = text[:first] + "import QtCore as QtCore\n" + text[first:]
    return text


# Passwortfeld und Entsperr-Knopf (MainBlock.qml): Plasma zeichnet sie sonst mit dem dunklen
# „Complementary“-Look des Plasma-Themes – im Aurora-Design weiß mit Indigo wie bei der Anmeldung.
FIELD = '''
        // CREATIVE AURORA FIELD – wie das Passwortfeld der Anmeldung: 50 px hoch, rund, 16 px Schrift,
        // der Entsperr-Knopf sitzt rechts im Feld
        color: "#1b1f3a"
        placeholderTextColor: Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.62)
        selectionColor: "#4f5be3"
        selectedTextColor: "#ffffff"
        font.family: "Arial"
        font.pixelSize: 16
        leftPadding: 22
        rightPadding: 56
        rightActions: []        // kein Auge-Symbol rechts – dort sitzt der Entsperr-Knopf (wie bei der Anmeldung)
        Layout.preferredHeight: 50
        background: Rectangle {
            radius: 25
            color: Qt.rgba(1, 1, 1, 0.8)
            border.width: passwordBox.activeFocus ? 2 : 1
            border.color: passwordBox.activeFocus ? "#4f5be3" : Qt.rgba(27 / 255, 31 / 255, 58 / 255, 0.12)
        }
'''
BUTTON = '''
        // CREATIVE AURORA BUTTON – runder Indigo-Knopf (38 px) rechts im Passwortfeld
        Layout.preferredWidth: 38
        Layout.preferredHeight: 38
        Layout.alignment: Qt.AlignVCenter
        Layout.leftMargin: -(44 + passwordLayout.spacing)
        icon.color: "#ffffff"
        background: Rectangle {
            radius: 19
            color: loginButton.pressed ? "#3b47c4" : (loginButton.hovered ? "#4250d6" : "#4f5be3")
        }
'''
# Diese KDE-Zeilen weichen unseren Maßen (sonst stünden Größe/Schrift doppelt da)
WEG = {"id: passwordBox": ("font.pointSize:",),
       "id: loginButton": ("Layout.preferredHeight:", "Layout.preferredWidth:")}


def _vorhandene(lines, start):
    """Eigenschaften, die das Element (ab Zeile start, Tiefe 1) schon selbst setzt."""
    depth, names = 1, set()
    for line in lines[start:]:
        stripped = line.strip()
        if depth == 1:
            m = re.match(r"([A-Za-z_][\w.]*)\s*[:{]", stripped)
            if m:
                names.add(m.group(1))
        depth += line.count("{") - line.count("}")
        if depth <= 0:
            break
    return names


def _bloecke(block):
    """Unseren Zusatz in Einträge zerlegen (mehrzeilige wie background: Rectangle { … } am Stück)."""
    out, cur, depth = [], [], 0
    for line in block.strip("\n").splitlines(keepends=True):
        cur.append(line)
        depth += line.count("{") - line.count("}")
        if depth == 0:
            out.append("".join(cur))
            cur = []
    return out


def style_mainblock(text):
    """Idempotent: Feld und Knopf nach ihrer id ergänzen. Was KDE dort schon selbst setzt, bleibt
    (doppelte Eigenschaften wären ein QML-Fehler). Unbekannte Struktur → unverändert lassen."""
    if "CREATIVE AURORA FIELD" in text:
        return text
    for ident, block in (("id: passwordBox", FIELD), ("id: loginButton", BUTTON)):
        lines = text.splitlines(keepends=True)
        hits = [i for i, line in enumerate(lines) if line.strip() == ident]
        if len(hits) != 1:
            return None
        # KDE-Zeilen entfernen, die wir ersetzen (nur auf oberster Ebene des Elements)
        depth, i = 1, hits[0]
        while i < len(lines):
            stripped = lines[i].strip()
            if depth == 1 and any(stripped.startswith(w) for w in WEG.get(ident, ())):
                del lines[i]
                continue
            depth += lines[i].count("{") - lines[i].count("}")
            if depth <= 0:
                break
            i += 1
        da = _vorhandene(lines, hits[0])
        keep = []
        for eintrag in _bloecke(block):
            m = re.match(r"\s*([A-Za-z_][\w.]*)\s*:", eintrag)
            if eintrag.strip().startswith("//") or not m or m.group(1) not in da:
                keep.append(eintrag)
        zusatz = "".join(keep)
        lines.insert(hits[0] + 1, "\n" + zusatz + ("" if zusatz.endswith("\n") else "\n"))
        text = "".join(lines)
    return text


def apply(path, fn):
    original = path.read_text()
    updated = fn(original)
    if updated is None:
        print(tr("KDE-Sperrbildschirm: {datei} hat eine unbekannte Struktur – bleibt unverändert.", datei=path.name))
        return
    backup = path.with_name(path.name + '.creative-original')
    if not backup.exists():
        backup.write_text(original)
    path.write_text(updated)


if __name__ == '__main__':
    path = Path(sys.argv[1])
    apply(path, style)
    block = path.with_name("MainBlock.qml")
    if block.exists():
        apply(block, style_mainblock)
