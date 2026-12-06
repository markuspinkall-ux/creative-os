#!/usr/bin/env python3
"""Deutsche Oberflächentexte in Python-Dateien mit tr(…) aus gibeon_i18n einpacken.

  python3 tools/i18n-py-einpacken.py [--probe] datei …     (ohne Dateien: ganzes Projekt)

Eingepackt werden Zeichenketten und f-Strings, die nach deutschem Oberflächentext aussehen.
f"{n} Dateien" wird zu tr("{n} Dateien", n=n). Nicht angefasst werden Vergleiche, Schlüssel,
Indizes, Prozessaufrufe, Protokollausgaben, Docstrings und Texte, die irgendwo im Projekt
verglichen werden (Kennungen wie „Auswerfen“). Danach immer selbst durchsehen und testen!
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "tests", "tools", "node_modules", "__pycache__", "i18n"}
SKIP_FILES = {"gibeon_i18n.py", "uebersetzer_kern.py"}

WORDS = (
    "und der die das den dem des ist nicht wird werden wurde wurden mit für von zu zum zur auf ein eine einen "
    "einem kein keine keinen bitte noch jetzt oder als bei nach aus kann konnte können sind hier alle neu "
    "Neu Neue Neuer Neues Datei Dateien Fehler Speichern Öffnen Abbrechen Schließen Ordner Einstellungen Laden "
    "Löschen Bild Bilder Fertig Zurück Weiter Stopp Wähle wählen Name Größe Farbe Hinzufügen Entfernen "
    "Umbenennen Suchen Suche Hilfe Datum Zeit Text Schrift Ansicht Bearbeiten Einfügen Kopieren Ausschneiden "
    "Rückgängig Wiederholen Vorschau Exportieren Importieren Drucken Ton Lautstärke Musik Spur Ebene Ebenen "
    "Pinsel Werkzeug Werkzeuge Fenster Menü Ja Nein Alle Keine Unbekannt Unbenannt Titel Beschreibung Anzeigen "
    "Ausblenden Verbinden Trennen Herunterladen Hochladen Installieren Deinstallieren Aktualisieren Starten "
    "Beenden Abspielen Pause Aufnahme Aufnehmen Senden Antworten Weiterleiten Postfach Posteingang Gesendet "
    "Entwürfe Papierkorb Notiz Notizen Tabelle Zeile Spalte Zelle Formel Seite Seiten Absatz Fett Kursiv "
    "Unterstrichen Links Rechts Mitte Oben Unten Breite Höhe Drehen Spiegeln Zuschneiden Helligkeit Kontrast "
    "Sättigung Deckkraft Härte Radierer Füllen Linie Rechteck Kreis Auswahl Leinwand Projekt Projekte Vorlage "
    "Vorlagen Hintergrund Vordergrund Schatten Rahmen Figur Figuren Modell Modelle Skelett Gelenke Szene Kamera "
    "Licht Raum Räume Objekt Objekte Lied Lieder Stimme Gesang Geräusch Geräusche Länge Dauer Sekunden Minuten "
    "Stunden Tage heute gestern Server Benutzer Passwort Anmelden Abmelden Konto Webseite Webseiten Skript "
    "Skripte Datenbank Datenbanken Erweiterung Erweiterungen Laufwerk Laufwerke Gerät Geräte Drucker Netzwerk "
    "Lautsprecher Mikrofon Bildschirm Anzeige Darstellung Sprache Tastatur Maus Zeitzone Aktiv Aus An Ein "
    "Standard Eigene Eigener Eigenes Optionen Erweitert Allgemein Info Details Protokoll Status Fortschritt "
    "Warte Bereit Läuft Gestoppt Fehlgeschlagen Erfolgreich Gespeichert Kopiert Gelöscht Verschoben Abgebrochen "
    "Hinweis Achtung Warnung Frage Bestätigen Übernehmen Zurücksetzen Schritt Ergebnis Vorschlag Vorschläge "
    "Beispiel Leer Spiel Spiele Sammlung Bibliothek Wiedergabeliste Sender Kanal Kanäle Folge Folgen "
    "Lesezeichen Verlauf Tab Tabs Startseite Neuer Privat Herunterladungen Downloads Erzeugen Erstellen "
    "Generieren Bearbeitung Zeichnen Malen Schreiben Lesen Zuletzt Favoriten Ordnen Sortieren Filter Effekt "
    "Effekte Übergang Übergänge Schnitt Zeitleiste Clip Clips Vorspann Abspann Untertitel Lautstärke Stumm"
).split()
GERMAN = re.compile(r"[äöüßÄÖÜ„“…]|\b(?:" + "|".join(map(re.escape, sorted(set(WORDS), key=len, reverse=True))) + r")\b")

PROC_CALLS = {"run", "Popen", "check_output", "check_call", "call", "startDetached", "execute", "spawn",
              "spawn_detached", "execvp", "execv", "system", "popen", "run_cmd", "_run", "sh", "busctl"}
SKIP_CALLS = PROC_CALLS | {
    "startswith", "endswith", "split", "rsplit", "replace", "join", "strip", "lstrip", "rstrip", "find", "rfind",
    "index", "count", "encode", "decode", "match", "search", "sub", "subn", "compile", "fullmatch", "findall",
    "finditer", "setObjectName", "objectName", "setProperty", "property", "getenv", "environ", "open", "Path",
    "joinpath", "with_suffix", "with_name", "glob", "rglob", "exists", "is_file", "is_dir", "mkdir", "unlink",
    "debug", "info", "warning", "error", "exception", "critical", "log", "print", "write_text", "read_text",
    "write", "which", "fromTheme", "QIcon", "QUrl", "fromLocalFile", "QColor", "QFont", "setStyleSheet",
    "setFamily", "loads", "dumps", "load", "dump", "isinstance", "getattr", "setattr", "hasattr", "strftime",
    "strptime", "fromisoformat", "QKeySequence", "setShortcut", "QShortcut", "setApplicationName",
    "setOrganizationName", "setDesktopFileName", "setContextProperty", "addImportPath", "registerType",
    "qmlRegisterType", "Signal", "Slot", "Property", "QSettings", "value", "setValue", "contains", "remove",
    "removeprefix", "removesuffix", "partition", "rpartition", "casefold", "lower", "upper", "translate",
    "maketrans", "zfill", "center", "ljust", "rjust", "setMimeData", "hasFormat", "mimeData", "setData",
    "setUrl", "load", "runJavaScript", "evaluateJavaScript", "setHtml", "toHtml", "setFeaturePermission",
    "add_argument", "ArgumentParser", "add_parser", "urlopen", "Request", "get_json", "post", "put",
    "execute", "executemany", "cursor", "query", "send_header", "send_response", "send_error", "end_headers",
    "tr", "N_", "_", "format_map", "ord", "chr", "struct", "pack", "unpack", "b64decode", "b64encode",
}
FIRST_ARG_ONLY = {"get", "pop", "setdefault", "getboolean", "getint", "has_section", "has_option"}
SKIP_KW = {"objectName", "key", "kind", "mode", "type", "encoding", "errors", "sep", "end", "fmt", "dest",
           "metavar", "action", "prog", "cwd", "env", "executable", "shell", "suffix", "prefix", "dir",
           "newline", "id", "role", "icon", "font", "color", "style", "lang", "locale", "format"}
PROTECT_RE = [
    re.compile(r'(?:===|!==|==|!=)\s*"((?:[^"\\]|\\.)*)"'),
    re.compile(r'"((?:[^"\\]|\\.)*)"\s*(?:===|!==|==|!=)'),
    re.compile(r"(?:===|!==|==|!=)\s*'((?:[^'\\]|\\.)*)'"),
    re.compile(r"'((?:[^'\\]|\\.)*)'\s*(?:===|!==|==|!=)"),
    re.compile(r'\bcase\s+"((?:[^"\\]|\\.)*)"'),
    re.compile(r"\bcase\s+'((?:[^'\\]|\\.)*)'"),
]


def looks_ui(s):
    t = s.strip()
    if len(t) < 2 or "\n" in t or not re.search(r"[A-Za-zÄÖÜäöüß]{2}", t):
        return False
    if t.startswith(("http:", "https:", "file:", "/", "~/", "#", "<", "--", "@@", "{", "[", "$", "%(", "SELECT", "INSERT",
                     "UPDATE ", "CREATE ", "DELETE FROM", "ALTER ", "DROP ")):
        return False
    if re.fullmatch(r"[\w\-./:%+=,]+", t) and not re.search(r"[äöüßÄÖÜ]", t) and not t[:1].isupper():
        return False
    if re.search(r"[;{}]\s*$", t) or re.search(r"\b(?:px|rgba?\(|font-|margin|padding)\b", t):
        return False
    return bool(GERMAN.search(t))


def protected_strings():
    prot = set()
    for p in ROOT.rglob("*"):
        if any(x in SKIP_DIRS for x in p.parts) or not p.is_file() or p.suffix not in (".py", ".qml", ".js", ".html", ""):
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for rx in PROTECT_RE:
            prot.update(m.group(1) for m in rx.finditer(text))
    return prot


def python_files():
    for p in sorted(ROOT.rglob("*")):
        if any(x in SKIP_DIRS for x in p.relative_to(ROOT).parts) or not p.is_file() or p.name in SKIP_FILES:
            continue
        if p.suffix == ".py":
            yield p
        elif p.suffix == "" and p.stat().st_size < 3_000_000:
            head = p.read_bytes()[:60]
            if head.startswith(b"#!") and b"python" in head.split(b"\n", 1)[0]:
                yield p


def call_name(func):
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


class Finder(ast.NodeVisitor):
    def __init__(self, src, prot):
        self.src, self.prot, self.hits, self.stack = src, prot, [], []

    def generic_visit(self, node):
        self.stack.append(node)
        super().generic_visit(node)
        self.stack.pop()

    def skipped(self, node):
        parent = self.stack[-1] if self.stack else None
        for i in range(len(self.stack) - 1, -1, -1):
            anc = self.stack[i]
            child = self.stack[i + 1] if i + 1 < len(self.stack) else node
            if isinstance(anc, ast.Compare) or isinstance(anc, (ast.Subscript,)) and child is not anc.value:
                return True
            if isinstance(anc, (ast.match_case, ast.MatchValue, ast.AnnAssign)) and getattr(anc, "annotation", None) is child:
                return True
            if isinstance(anc, ast.MatchValue):
                return True
            if isinstance(anc, ast.Dict) and child in anc.keys:
                return True
            if isinstance(anc, ast.keyword) and anc.arg in SKIP_KW:
                return True
            if isinstance(anc, ast.Call):
                name = call_name(anc.func)
                if child is anc.func:
                    return True
                if name in SKIP_CALLS:
                    return True
                if name in FIRST_ARG_ONLY and anc.args and child is anc.args[0]:
                    return True
                if isinstance(anc.func, ast.Name) and anc.func.id in ("tr", "N_"):
                    return True
            if isinstance(anc, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
                break
        if isinstance(parent, ast.Expr):        # Docstring oder freistehender Text
            return True
        return False

    def visit_Constant(self, node):
        if isinstance(node.value, str) and node.value not in self.prot and looks_ui(node.value) and not self.skipped(node):
            self.hits.append((node, "tr(" + json.dumps(node.value, ensure_ascii=False) + ")"))

    def visit_JoinedStr(self, node):
        if self.skipped(node):
            return
        text, values, names = [], [], {}
        for part in node.values:
            if isinstance(part, ast.Constant):
                text.append(part.value.replace("{", "{{").replace("}", "}}"))
                continue
            if not isinstance(part, ast.FormattedValue):
                return
            expr = ast.get_source_segment(self.src, part.value)
            if expr is None:
                return
            expr = expr.strip()
            if expr in names:
                key = names[expr]
            else:
                base = part.value.id if isinstance(part.value, ast.Name) else (
                    part.value.attr.lstrip("_") if isinstance(part.value, ast.Attribute) else "")
                if not base.isidentifier() or base in ("text", "values") or base in names.values():
                    base = f"v{len(names)}"
                while base in names.values():
                    base += "_"
                names[expr], key = base, base
                values.append(f"{key}={expr}")
            spec = ""
            if part.conversion and part.conversion != -1:
                spec += "!" + chr(part.conversion)
            if part.format_spec is not None:
                if not all(isinstance(v, ast.Constant) for v in part.format_spec.values):
                    return
                spec += ":" + "".join(v.value for v in part.format_spec.values)
            text.append("{" + key + spec + "}")
        joined = "".join(text)
        plain = re.sub(r"\{\w+(?:![rsa])?(?::[^}]*)?\}", "", joined)
        if not looks_ui(plain) or "\n" in joined.strip():
            return
        if any("\n" in v for v in values):
            return
        args = ", ".join([json.dumps(joined, ensure_ascii=False)] + values)
        self.hits.append((node, f"tr({args})"))


IMPORT_BLOCK = (
    "try:\n"
    "    from gibeon_i18n import tr\n"
    "except ImportError:  # außerhalb von Gibeon OS\n"
    "    def tr(text, **values):\n"
    "        return text.format(**values) if values else text\n"
)


def binds_tr(tree):
    """Ist „tr“ schon anders belegt? (Unser eigener Ersatz im try/except-Block zählt nicht.)"""
    ours = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Try) and any(isinstance(b, ast.ImportFrom) and b.module == "gibeon_i18n" for b in n.body):
            ours.update(id(x) for h in n.handlers for x in ast.walk(h))
    for n in ast.walk(tree):
        if id(n) in ours:
            continue
        if isinstance(n, ast.Name) and n.id == "tr" and isinstance(n.ctx, (ast.Store, ast.Del)):
            return True
        if isinstance(n, ast.arg) and n.arg == "tr":
            return True
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == "tr":
            return True
        if isinstance(n, (ast.Import, ast.ImportFrom)) and not (isinstance(n, ast.ImportFrom) and n.module == "gibeon_i18n"):
            if any((a.asname or a.name.split(".")[0]) == "tr" for a in n.names):
                return True
    return False


def process(path, prot, probe=False):
    src = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        print("  Syntaxfehler, übersprungen:", path, e)
        return 0
    if binds_tr(tree):
        print("  ACHTUNG: Name „tr“ schon belegt – übersprungen:", path.relative_to(ROOT))
        return 0
    f = Finder(src, prot)
    f.visit(tree)
    if not f.hits:
        return 0
    lines = src.encode("utf-8").split(b"\n")
    starts, pos = [], 0
    for line in lines:
        starts.append(pos)
        pos += len(line) + 1
    raw = src.encode("utf-8")
    reps = sorted(((starts[n.lineno - 1] + n.col_offset, starts[n.end_lineno - 1] + n.end_col_offset, new)
                   for n, new in f.hits), reverse=True)
    last = None
    for a, b, new in reps:
        if last is not None and b > last:
            continue
        raw = raw[:a] + new.encode("utf-8") + raw[b:]
        last = a
    out = raw.decode("utf-8")
    has_import = re.search(r"^\s*from gibeon_i18n import tr\b", out, re.M) or re.search(r"^def tr\(", out, re.M)
    if not has_import:
        t2 = ast.parse(src)
        idx = 0
        body = t2.body
        if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant):
            idx = 1
        while idx < len(body) and isinstance(body[idx], ast.ImportFrom) and body[idx].module == "__future__":
            idx += 1
        lines_o = out.split("\n")
        insert_at = body[idx].lineno - 1 if idx < len(body) else len(lines_o)
        if idx > 0:
            insert_at = body[idx - 1].end_lineno
        lines_o[insert_at:insert_at] = IMPORT_BLOCK.rstrip("\n").split("\n")
        out = "\n".join(lines_o)
    ast.parse(out)  # muss gültig bleiben
    if not probe:
        path.write_text(out, encoding="utf-8")
    return len(f.hits)


def main():
    probe = "--probe" in sys.argv
    files = [Path(a).resolve() for a in sys.argv[1:] if not a.startswith("--")] or list(python_files())
    prot = protected_strings()
    total = 0
    for p in files:
        n = process(p, prot, probe)
        if n:
            print(f"{n:4d}  {p.relative_to(ROOT)}")
            total += n
    print("zusammen", total)


if __name__ == "__main__":
    main()
