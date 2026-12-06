"""Übersetzungen für Gibeon OS (Python-Seite; QML nutzt den Singleton „I18n“ im Modul Creative).

    from gibeon_i18n import tr
    label.setText(tr("Abbrechen"))
    tr("{n} Sender", n=5)

Quelle sind die deutschen Texte. Die Übersetzungen liegen als JSON (Deutsch → Übersetzung) in
/usr/share/gibeon/i18n/<sprache>.json (im Projekt: i18n/). Fehlt eine Übersetzung, bleibt der
deutsche Text stehen. Sprache = Systemsprache der Sitzung (GIBEON_LANG, LANGUAGE, LC_ALL,
LC_MESSAGES, LANG): Deutsch bleibt Deutsch, jede andere Sprache bekommt Englisch.
"""

import json
import re
import os
from pathlib import Path

LANGS = {"de": "Deutsch", "en": "English"}      # Gibeon OS: Deutsch und Englisch
LOCALES = {"de": "de_DE.UTF-8", "en": "en_GB.UTF-8"}
DIRS = [Path(os.environ.get("GIBEON_I18N_DIR", "/usr/share/gibeon/i18n")),
        Path(__file__).resolve().parent.parent / "i18n"]
_cache = {}


def _code(value):
    if not value or value in ("C", "POSIX") or value.startswith("C."):
        return ""
    code = value.split(":")[0][:2].lower()
    return code if code in LANGS else "en"


def _fallback():
    """Ohne Sprache in der Umgebung (Hilfsprogramme über pkexec, Systemdienste):
    Sprachwahl des aufrufenden Kontos, sonst die Systemsprache aus /etc/locale.conf."""
    uid = os.environ.get("PKEXEC_UID") or os.environ.get("SUDO_UID")
    if uid and uid.isdigit():
        try:
            import pwd
            home = Path(pwd.getpwuid(int(uid)).pw_dir)
            choice = (home / ".config" / "gibeon" / "sprache").read_text(encoding="utf-8").strip()
            if choice in LANGS:
                return choice
        except (KeyError, OSError, ImportError):
            pass
    try:
        for line in Path("/etc/locale.conf").read_text(encoding="utf-8").splitlines():
            if line.startswith("LANG="):
                return _code(line.split("=", 1)[1].strip().strip('"'))
    except OSError:
        pass
    return ""


def lang():
    for var in ("GIBEON_LANG", "LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        code = _code(os.environ.get(var, ""))
        if code:
            return code
    return _fallback() or "de"


def table(code=None):
    code = code or lang()
    if code == "de":
        return {}
    if code not in _cache:
        data = {}
        for d in DIRS:
            path = d / f"{code}.json"
            if path.is_file():
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    break
                except (OSError, ValueError):
                    pass
        _cache[code] = data
    return _cache[code]


def tr(text, **values):
    out = table().get(text) or text
    return out.format(**values) if values else out


_AUTO_PART = re.compile(r"„[^“]*“|(?<![\w{])(?:/[^\s,;)]+|\d+(?:[.,]\d+)?)")


def tr_auto(text):
    """Für Meldungen aus Hilfsprogrammen (Shell-Skripte, Container), die selbst nicht übersetzen:
    erst der ganze Text, sonst als Muster – Zahlen, Pfade und „Namen“ werden zu {0}, {1} …
    („Schreibe … 12 von 40 MB“ → Katalog-Eintrag „Schreibe … {0} von {1} MB“)."""
    text = str(text or "")
    tab = table()
    if not tab or not text:
        return text
    hit = tab.get(text)
    if hit:
        return hit
    parts = []
    key = _AUTO_PART.sub(lambda m: parts.append(m.group(0)) or "{%d}" % (len(parts) - 1), text)
    hit = tab.get(key) if parts else None
    if not hit:
        return text
    try:
        return hit.format(*parts)
    except (IndexError, KeyError, ValueError):
        return text


def web_script():
    """JavaScript für eigene Web-Oberflächen (QWebEngine): Übersetzer (gibeon-i18n-dom.js) samt
    Katalog. Leer in der deutschen Sitzung."""
    code = lang()
    if code == "de":
        return ""
    for d in DIRS:
        src = d / "gibeon-i18n-dom.js"
        if src.is_file():
            try:
                return (src.read_text(encoding="utf-8") + "\n;GibeonI18n.start("
                        + json.dumps(table(code), ensure_ascii=False) + ", " + json.dumps(code) + ");")
            except OSError:
                return ""
    return ""


def webengine_install(page):
    """Übersetzer in eine QWebEnginePage legen (vor dem Laden aufrufen) – nur für eigene Seiten."""
    js = web_script()
    if not js:
        return
    from PySide6.QtWebEngineCore import QWebEngineScript
    script = QWebEngineScript()
    script.setName("gibeon-i18n")
    script.setSourceCode(js)
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(False)
    page.scripts().insert(script)


def install_qml(engine):
    """Für QML-Apps: dieselbe Sprache wie Python (auch wenn GIBEON_LANG gesetzt ist)."""
    engine.rootContext().setContextProperty("gibeonLang", lang())
