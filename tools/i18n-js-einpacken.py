#!/usr/bin/env python3
"""Deutsche Texte in JavaScript-Dateien (Node-Seite, z. B. Electron-Hauptprozess) mit T(…) einpacken.

  python3 tools/i18n-js-einpacken.py [--probe] datei.js …

'Text' / "Text" werden zu T('Text'); `${n} Dateien` wird zu T('{n} Dateien', { n: n }).
Nicht angefasst: Vergleiche, Objektschlüssel, require/import, Selektoren, Texte mit HTML-Tags
(die übersetzt gibeon-i18n-dom.js auf der Seite) und alles in Kommentaren. Danach durchsehen!
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("pyw", ROOT / "tools" / "i18n-py-einpacken.py")
_pyw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_pyw)
looks_ui = _pyw.looks_ui

REGEX_BEFORE = set("(,=:[!&|?{};+-*%<>~^")
SKIP_BEFORE = re.compile(r"(===|!==|==|!=|\bcase|\brequire\(|\bimport|\bfrom|\.includes\(|\.startsWith\(|\.endsWith\("
                         r"|querySelector(?:All)?\(|getElementById\(|\.on\(|\.once\(|\.send\(|\.handle\(|\.invoke\("
                         r"|addEventListener\(|\bT\(|console\.\w+\(|new Error\(|\.indexOf\(|\.match\(|\.test\(|\.replace\()\s*$")
SKIP_AFTER = re.compile(r"^\s*(===|!==|==|!=|:(?!:))")


def tokens(src):
    """Liefert (art, start, ende) für Zeichenketten und Vorlagen außerhalb von Kommentaren."""
    i, n, out = 0, len(src), []
    last = ""
    while i < n:
        c = src[i]
        if src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c in "'\"":
            j = i + 1
            while j < n and src[j] != c:
                if src[j] == "\\":
                    j += 1
                if src[j] == "\n":
                    break
                j += 1
            out.append(("str", i, j + 1))
            i, last = j + 1, c
            continue
        if c == "`":
            j, depth = i + 1, 0
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src.startswith("${", j):
                    depth += 1
                    j += 2
                    continue
                if src[j] == "}" and depth:
                    depth -= 1
                elif src[j] == "`" and not depth:
                    break
                j += 1
            out.append(("tpl", i, j + 1))
            i, last = j + 1, "`"
            continue
        if c == "/" and (last in REGEX_BEFORE or last == ""):
            j = i + 1
            klass = False
            while j < n and src[j] != "\n":
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == "[":
                    klass = True
                elif src[j] == "]":
                    klass = False
                elif src[j] == "/" and not klass:
                    break
                j += 1
            i = j + 1
            last = "/"
            continue
        if not c.isspace():
            last = c
        i += 1
    return out


def js_str(s):
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n") + "'"


def template(body):
    """`Text ${a} mehr` → ('Text {a} mehr', 'a: a') oder None, wenn zu verschachtelt."""
    parts, vals, names, i = [], [], {}, 0
    while i < len(body):
        if body.startswith("${", i):
            depth, j = 1, i + 2
            while j < len(body) and depth:
                if body[j] == "{":
                    depth += 1
                elif body[j] == "}":
                    depth -= 1
                j += 1
            expr = body[i + 2:j - 1].strip()
            if "`" in expr or not expr:
                return None
            if expr not in names:
                base = re.sub(r"\W", "", expr.split(".")[-1]) if re.fullmatch(r"[\w.]+", expr) else ""
                if not base or base[0].isdigit() or base in names.values():
                    base = f"v{len(names)}"
                names[expr] = base
                vals.append(f"{base}: {expr}")
            parts.append("{" + names[expr] + "}")
            i = j
            continue
        if body[i] == "\\" and i + 1 < len(body):
            parts.append(body[i + 1] if body[i + 1] in "`$\\" else body[i:i + 2].encode().decode("unicode_escape"))
            i += 2
            continue
        parts.append(body[i])
        i += 1
    return "".join(parts), ", ".join(vals)


def process(path, probe=False):
    src = path.read_text(encoding="utf-8")
    reps = []
    for kind, a, b in tokens(src):
        before = src[max(0, a - 40):a]
        after = src[b:b + 6]
        if SKIP_BEFORE.search(before) or SKIP_AFTER.match(after):
            continue
        body = src[a + 1:b - 1]
        if "<" in body and re.search(r"</?[a-zA-Z]", body):
            continue
        if kind == "str":
            try:
                text = json.loads('"' + body.replace('\\\'', "'").replace('"', '\\"') + '"')
            except ValueError:
                continue
            if looks_ui(text) and not re.match(r"^[\w-]+=", text):
                reps.append((a, b, f"T({js_str(text)})"))
        else:
            t = template(body)
            if not t:
                continue
            text, vals = t
            plain = re.sub(r"\{\w+\}", "", text)
            if looks_ui(plain) and "\n" not in text:
                reps.append((a, b, f"T({js_str(text)}, {{ {vals} }})" if vals else f"T({js_str(text)})"))
    for a, b, new in sorted(reps, reverse=True):
        src = src[:a] + new + src[b:]
    if reps and not probe:
        path.write_text(src, encoding="utf-8")
    return reps


def main():
    probe = "--probe" in sys.argv
    for name in [a for a in sys.argv[1:] if not a.startswith("--")]:
        reps = process(Path(name), probe)
        print(f"{len(reps):4d}  {name}")
        if probe:
            for _a, _b, new in reps:
                print("      ", new[:140])


if __name__ == "__main__":
    main()
