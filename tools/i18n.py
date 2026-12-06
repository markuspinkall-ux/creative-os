#!/usr/bin/env python3
"""Übersetzungen von Gibeon OS pflegen.

  python3 tools/i18n.py --js        i18n/*.json → shell/creative_shell/qml/Creative/I18nData.js
  python3 tools/i18n.py --fehlend   übersetzbare Texte ohne Übersetzung auflisten (je Sprache)
  python3 tools/i18n.py --neu       fehlende Texte als JSON-Gerüst ausgeben (zum Übersetzen)

Übersetzbar ist jeder Text in I18n.tr("…") (QML) und tr("…") aus gibeon_i18n (Python).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "i18n"
JS = ROOT / "shell/creative_shell/qml/Creative/I18nData.js"
LANGS = ["en"]          # Gibeon OS gibt es auf Deutsch und Englisch
QML_TR = re.compile(r'I18n\.tr\(\s*"((?:[^"\\]|\\.)*)"\s*\)')
PY_TR = re.compile(r'\b(?:tr|N_)\(\s*"((?:[^"\\]|\\.)*)"')
SKIP = {".git", "node_modules", "__pycache__"}


SH_MARK = "# i18n: Meldungen"
SH_MSG = re.compile(r'(?:^|[;{(]|\bthen|\belse|\|\||&&)\s*(?:(?:say|step|fail|die)\s+(?:"?\$\{?\w+\}?"?\s+|\d+\s+)?'
                    r'|echo\s+"@@(?:fehler)?\s*(?:\d+\s+)?)"?((?:[^"\\]|\\.)*)"')
AUTO_PART = re.compile(r"„[^“]*“|(?<![\w{])(?:/[^\s,;)]+|\d+(?:[.,]\d+)?)")   # wie in gibeon_i18n
SH_VAR = re.compile(r'„\$[^“]*“|\$\{[^}]*\}|\$\(\([^)]*\)\)|\$\([^)]*\)|\$\w+')


def shell_keys(text):
    """Meldungen aus Shell-Helfern (Datei trägt den Vermerk „# i18n: Meldungen …“). Variablen werden
    zu {0}, {1} … – so wie tr_auto() in der Oberfläche Zahlen, Pfade und „Namen“ ersetzt."""
    out = []
    for line in text.splitlines():
        if line.lstrip().startswith("#") or re.match(r"\s*\w+\(\)\s*\{", line):
            continue
        for m in SH_MSG.finditer(line):
            msg = m.group(1)
            if not re.search(r"[A-Za-zÄÖÜäöüß]{3}", msg) or msg.startswith("$") or msg.count("$(") > msg.count(")"):
                continue
            if msg.startswith(("ok ", "Aufruf:")):
                continue
            # wie tr_auto(): Variablen, Zahlen, Pfade und „Namen“ werden zu {0}, {1} …
            sample = SH_VAR.sub(lambda m: "„x“" if m.group(0).startswith("„") else "0", msg).replace('\\"', '"')
            n = iter(range(100))
            out.append(AUTO_PART.sub(lambda _: "{%d}" % next(n), sample).strip())
    return out


def unescape(s):
    try:
        return json.loads('"' + s + '"')
    except ValueError:
        return None


def used():
    keys = {}
    for path in ROOT.rglob("*"):
        if any(p in SKIP for p in path.parts) or not path.is_file() or path.name in ("gibeon_i18n.py", "I18n.qml"):
            continue
        if path.suffix == "" and path.stat().st_size < 2_000_000 and path.read_bytes()[:40].startswith((b"#!/bin/bash", b"#!/bin/sh")):
            text = path.read_text(encoding="utf-8", errors="replace")
            if SH_MARK in text:
                for key in shell_keys(text):
                    keys.setdefault(key, str(path.relative_to(ROOT)))
            continue
        if path.suffix == ".qml":
            pattern = QML_TR
        elif path.suffix == ".py" or (path.suffix == "" and path.stat().st_size < 2_000_000
                                       and path.read_bytes()[:40].startswith(b"#!/usr/bin/python3")):
            text = path.read_text(encoding="utf-8", errors="replace")
            if "gibeon_i18n" not in text and "def N_(" not in text:
                continue
            pattern = PY_TR
        else:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for m in pattern.finditer(text):
            key = unescape(m.group(1))
            if key:
                keys.setdefault(key, str(path.relative_to(ROOT)))
    return keys


def load(code):
    return json.loads((I18N / f"{code}.json").read_text(encoding="utf-8"))


def main():
    if "--js" in sys.argv:
        data = {code: load(code) for code in LANGS}
        JS.write_text(".pragma library\n// Erzeugt mit tools/i18n.py --js aus i18n/*.json – nicht von Hand ändern.\nvar data = "
                      + json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + ";\n",
                      encoding="utf-8")
        print("I18nData.js:", ", ".join(f"{c} {len(d)}" for c, d in data.items()))
        return 0
    keys = used()
    missing = {code: [k for k in keys if not load(code).get(k)] for code in LANGS}
    if "--neu" in sys.argv:
        print(json.dumps(sorted({k for m in missing.values() for k in m}), ensure_ascii=False, indent=1))
        return 0
    bad = 0
    for code, items in missing.items():
        print(f"{code}: {len(keys) - len(items)}/{len(keys)} übersetzt")
        for k in items[:10]:
            print(f"   fehlt: {k!r}  ({keys[k]})")
        bad += len(items)
    return 1 if bad and "--streng" in sys.argv else 0


if __name__ == "__main__":
    sys.exit(main())
