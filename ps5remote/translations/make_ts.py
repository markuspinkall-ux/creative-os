#!/usr/bin/env python3
"""Erzeugt aus de.json und den QML-Dateien von chiaki-ng die Qt-Übersetzung ps5remote_de.ts.
Aufruf: make_ts.py <chiaki-ng-Quelltext> <ziel.ts>"""
import glob, json, os, re, sys
from xml.sax.saxutils import escape

QSTR = re.compile(r'qsTr\(\s*"((?:[^"\\]|\\.)*)"\s*[,)]')


def unesc(s):
    return s.encode("latin-1", "backslashreplace").decode("unicode_escape") if "\\" in s else s


def main(src, out):
    de = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "de.json"), encoding="utf-8"))
    kontexte = {}
    for f in sorted(glob.glob(os.path.join(src, "gui/src/qml/**/*.qml"), recursive=True)):
        name = os.path.basename(f)[:-4]
        for m in QSTR.finditer(open(f, encoding="utf-8").read()):
            if m.group(1) in de:
                kontexte.setdefault(name, {})[m.group(1)] = de[m.group(1)]
    zeilen = ['<?xml version="1.0" encoding="utf-8"?>', '<!DOCTYPE TS>', '<TS version="2.1" language="de_DE">']
    n = 0
    for name, eintraege in sorted(kontexte.items()):
        zeilen.append(f"<context><name>{escape(name)}</name>")
        for quelle, ziel in sorted(eintraege.items()):
            zeilen.append(f"<message><source>{escape(unesc(quelle))}</source>"
                          f"<translation>{escape(unesc(ziel))}</translation></message>")
            n += 1
        zeilen.append("</context>")
    zeilen.append("</TS>")
    open(out, "w", encoding="utf-8").write("\n".join(zeilen) + "\n")
    print(f"{n} Übersetzungen in {len(kontexte)} Bereichen")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
