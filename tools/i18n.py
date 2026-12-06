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
SKIP = {".git", "node_modules", "__pycache__", "tools"}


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


# Web-Oberflächen, die gibeon-i18n-dom.js auf der Seite übersetzt (Texte, title, placeholder …)
DOM_FILES = ["webbrowser/app/ui/index.html", "webbrowser/app/ui/ui.js", "webbrowser/app/whatsapp/settings.html",
             "webbrowser/app/whatsapp/settings.js", "server-os/center/web/index.html", "server-os/center/web/app.js",
             "malen3d/malen.html", "browser/startpage/index.html", "creative3d/viewer.html",
             "viewer3d/creative-3dansicht"]
JS_T = re.compile(r"\bT\(\s*'((?:[^'\\]|\\.)*)'")
_LOOKS = None


def _looks(text):
    global _LOOKS
    if _LOOKS is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("pyw", ROOT / "tools" / "i18n-py-einpacken.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _LOOKS = mod.looks_ui
    return _LOOKS(text)


def dom_keys(text, suffix):
    """Sichtbare Texte einer Web-Oberfläche – so, wie gibeon-i18n-dom.js sie im DOM sucht."""
    chunks = []
    if suffix not in (".html", ".js"):           # Python-Datei mit eingebettetem HTML ("""<!DOCTYPE …""")
        return [k for block in re.findall(r'"""(.*?)"""', text, flags=re.S) if "<" in block and "</" in block
                for k in dom_keys(block, ".html")]
    if suffix == ".html":
        body = re.sub(r"<script\b.*?</script>|<style\b.*?</style>|<!--.*?-->", " ", text, flags=re.S)
        chunks += re.findall(r">([^<>]+)<", body)
        chunks += re.findall(r'\b(?:title|placeholder|aria-label|alt)="([^"]+)"', body)
        for js in re.findall(r"<script\b[^>]*>(.*?)</script>", text, flags=re.S):
            chunks += _js_chunks(js)
    else:
        chunks += _js_chunks(text)
    out = []
    for c in chunks:
        c = re.sub(r"\s+", " ", c.replace("&nbsp;", " ")).strip()
        c = c.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
        if not c or "${" in c or not _looks(c):
            continue
        n = iter(range(100))
        out.append(AUTO_PART.sub(lambda _: "{%d}" % next(n), c))
    return out


def _js_chunks(js):
    """Zeichenketten und Vorlagen einer JS-Quelle (Kommentare und reguläre Ausdrücke übersprungen)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("jsw", ROOT / "tools" / "i18n-js-einpacken.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = []
    for kind, a, b in mod.tokens(js):
        lit = js[a + 1:b - 1]
        if kind == "tpl":
            lit = re.sub(r"\$\{(?:[^{}`]|\{[^{}`]*\})*\}", "0", lit)       # ${…} wie eine Zahl
            if "${" in lit:
                continue
        out += [x for x in re.split(r"<[^>]*>", lit)]
        out += re.findall(r'\b(?:title|placeholder|aria-label|alt)="([^"]+)"', lit)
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
    for rel in DOM_FILES:
        path = ROOT / rel
        if path.is_file():
            for key in dom_keys(path.read_text(encoding="utf-8", errors="replace"), path.suffix):
                keys.setdefault(key, rel)
    for path in (ROOT / "webbrowser" / "app").rglob("*.js"):
        if "node_modules" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "require('./i18n')" in text or "require('../i18n')" in text:
            for m in JS_T.finditer(text):
                key = unescape(m.group(1).replace("\\'", "'"))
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
