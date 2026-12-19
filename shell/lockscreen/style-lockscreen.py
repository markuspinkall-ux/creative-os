#!/usr/bin/python3
"""Apply visual-only additions to the installed KDE lock screen."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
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


if __name__ == '__main__':
    path = Path(sys.argv[1])
    original = path.read_text()
    updated = style(original)
    backup = path.with_name(path.name + '.creative-original')
    if not backup.exists():
        backup.write_text(original)
    path.write_text(updated)
