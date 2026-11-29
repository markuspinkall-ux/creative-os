#!/usr/bin/env python3
"""Deutsche Oberflächentexte in QML-Dateien mit I18n.tr(…) einpacken (Hilfe für die Übersetzung).

  python3 tools/i18n-einpacken.py datei.qml …     ändert die Dateien, gibt die Zahl der Texte aus

Eingepackt werden nur Zeichenketten, die nach Oberflächentext aussehen (Großbuchstabe am Anfang,
Leerzeichen oder Umlaut) und in typischen Anzeige-Eigenschaften stehen. Vergleiche (===, ==, case)
und Kennungen bleiben unberührt. Danach immer selbst durchsehen!
"""
import re
import sys

PROPS = r"(?:text|title|placeholderText|label|subtitle|confirmText|cancelText|acceptText|tip|hint|heading|message|" \
        r"description|desc|caption|info|empty|emptyText|status|name|Accessible\.name|Accessible\.description|" \
        r"ToolTip\.text|tooltip|toolTip|header|sub|detail|question|button|buttonText|okText|placeholder)"
LINE_PROP = re.compile(r"^(\s*(?:[\w]+\.)?" + PROPS + r"\s*:\s*)(.+)$")
OBJ_PROP = re.compile(r"(\b" + PROPS + r"\s*:\s*)(\"(?:[^\"\\]|\\.)*\")")
LIT = re.compile(r"(?<![\w.])\"((?:[^\"\\]|\\.)*)\"")
SKIP_LINE = re.compile(r"===|!==|==|\bcase\b|\bimport\b|objectName|source\s*:|icon|\.svg|\.png|https?:|startsWith|endsWith|indexOf|includes\(")


def ui_text(s):
    if not re.search(r"[A-Za-zÄÖÜäöüß]{2}", s):
        return False
    if re.fullmatch(r"[a-z0-9_\-./:]+", s):           # Kennung, Pfad, Symbolname
        return False
    if s.startswith(("qrc:", "file:", "#", "image://")):
        return False
    return bool(re.search(r"[ ÄÖÜäöüß…]", s) or s[:1].isupper())


def wrap_literals(expr):
    def rep(m):
        start = m.start()
        before = expr[:start]
        if before.rstrip().endswith("I18n.tr("):
            return m.group(0)
        return f"I18n.tr({m.group(0)})" if ui_text(m.group(1)) else m.group(0)
    return LIT.sub(rep, expr)


def process(text):
    out, count = [], 0
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("//") or SKIP_LINE.search(line):
            out.append(line)
            continue
        m = LINE_PROP.match(line)
        if m:
            new = m.group(1) + wrap_literals(m.group(2))
        else:
            new = OBJ_PROP.sub(lambda mm: mm.group(1) + wrap_literals(mm.group(2)), line)
        count += new.count("I18n.tr(") - line.count("I18n.tr(")
        out.append(new)
    return "\n".join(out), count


def main():
    total = 0
    for path in sys.argv[1:]:
        text = open(path, encoding="utf-8").read()
        new, n = process(text)
        if n:
            if "import Creative" not in new:
                new = re.sub(r"(^import QtQuick\s*$)", r"\1\nimport Creative", new, count=1, flags=re.M)
            open(path, "w", encoding="utf-8").write(new)
            print(f"{n:4d}  {path}")
            total += n
    print("zusammen", total)


if __name__ == "__main__":
    main()
