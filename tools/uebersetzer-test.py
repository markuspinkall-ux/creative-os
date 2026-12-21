"""Prüfung Übersetzer: Sprachpakete laden wie im Widget, echte Sätze übersetzen, Karte und Fenster fotografieren.

Aufruf (in der Prüfung auf GitHub):  python3 tools/uebersetzer-test.py <ausgabeordner> [graphit|porzellan]
Erwartet CTranslate2 und SentencePiece (wie im Abbild unter /usr/lib/gibeon-uebersetzer/vendor).
"""

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1])
DESIGN = sys.argv[2] if len(sys.argv) > 2 else "graphit"
OUT.mkdir(parents=True, exist_ok=True)

conf = Path(os.environ.get("XDG_CONFIG_HOME", "/tmp/tl-conf"))
(conf / "creative-os").mkdir(parents=True, exist_ok=True)
(conf / "creative-os" / "look.conf").write_text(f"[Look]\ndesign={DESIGN}\naccent=blau\n")
os.environ["XDG_CONFIG_HOME"] = str(conf)
os.environ.setdefault("GIBEON_UEBERSETZER_HOME", "/tmp/tl-daten")
sys.path.insert(0, str(ROOT / "shell"))
sys.path.insert(0, str(ROOT / "dialogs"))

from PySide6.QtCore import QEventLoop, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402

from creative_shell import uebersetzer  # noqa: E402

SAETZE = [
    ("de", "en", "Das Wetter ist heute schön. Ich gehe mit meinem Hund spazieren.", ("weather", "dog")),
    ("en", "de", "The house is old, but the garden is beautiful.", ("Haus", "Garten")),
]


def warten(app, cond, sekunden):
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende and not cond():
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 100)
        time.sleep(0.05)
    return cond()


def main():
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication(sys.argv[:1])
    tl = uebersetzer.Uebersetzer()
    print("Zustand:", tl.state)
    fehler = 0
    if os.environ.get("TL_EINRICHTEN") == "1":
        if tl.state == "einrichten":
            tl.setup()
            letzte = [""]

            def zeigen():
                if tl.status != letzte[0]:
                    letzte[0] = tl.status
                    print(f"  {tl.progress} % {tl.status}", flush=True)
                return tl.state != "laedt" and not tl.catalogueLoading and not tl.job
            warten(app, lambda: tl.job or tl.state == "bereit", 60)
            warten(app, zeigen, 900)
        print("Einrichten:", tl.state, tl.status, "· Sprachen:", [l["code"] for l in tl.languageList])
        assert tl.state == "bereit", f"Nicht bereit: {tl.state} {tl.status}"
        print("Ladbare Sprachen:", len(tl.catalogue), [c["code"] for c in tl.catalogue][:20])
        if len(tl.catalogue) < 5:
            print("FEHLER: Sprachliste fast leer")
            fehler += 1
        for src, dst, text, erwartet in SAETZE:
            tl.setLanguages(src, dst)
            tl.setInput(text)
            tl.translateNow()
            start = time.monotonic()
            ok = warten(app, lambda: not tl.busy and (tl.output or tl.error), 300)
            print(f"\n{src} → {dst}: {text}\n  = {tl.output or tl.error}  ({time.monotonic() - start:.1f} s)")
            if not ok or tl.error or not all(w.lower() in tl.output.lower() for w in erwartet):
                print("FEHLER: Übersetzung unerwartet")
                fehler += 1
        # Weitere Sprachen: Französisch (neues BPE-Paket) und Italienisch (älteres SentencePiece-Paket)
        for code, text, erwartet in (("fr", "Das Haus ist alt, aber der Garten ist schön.", ("maison", "jardin")),
                                     ("it", "Das Haus ist alt, aber der Garten ist schön.", ("casa", "giardino")),
                                     ("es", "Das Haus ist alt, aber der Garten ist schön.", ("casa", "jardín"))):
            tl.installLanguage(code)
            warten(app, lambda: tl.job, 30)
            warten(app, lambda: not tl.job, 900)
            print(f"Sprache {code}:", tl.status or "geladen", "· Sprachen:", [l["code"] for l in tl.languageList])
            tl.setLanguages("de", code)
            tl.setInput(text)
            tl.translateNow()
            ok = warten(app, lambda: not tl.busy and (tl.output or tl.error), 300)
            print(f"de → {code}: {text}\n  = {tl.output or tl.error}")
            if not ok or tl.error or "▁" in tl.output or not any(w in tl.output.lower() for w in erwartet):
                print(f"FEHLER: Deutsch → {code} geht nicht")
                fehler += 1
        # Diagnose: Inhalt des Pakets Spanisch → Englisch
        from creative_shell import uebersetzer_kern as K
        d = K.pair_dir("es", "en")
        print("DIAG Dateien:", sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file())[:40])
        for name in ("metadata.json", "model/config.json"):
            if (d / name).exists():
                print("DIAG", name, (d / name).read_text()[:1500])
        tok = K.make_tokenizer(d, "es", "en")
        print("DIAG Tokens:", tok.encode("La casa es vieja, pero el jardín es bonito."))
        # Rückweg – Spanisch → Englisch ist ein BPE-Paket
        for code, text, erwartet in (("es", "La casa es vieja, pero el jardín es bonito.", ("Haus", "Garten")),
                                     ("fr", "La maison est ancienne, mais le jardin est magnifique.", ("Haus", "Garten"))):
            tl.setLanguages(code, "de")
            tl.setInput(text)
            tl.translateNow()
            ok = warten(app, lambda: not tl.busy and (tl.output or tl.error), 300)
            print(f"{code} → de: {text}\n  = {tl.output or tl.error}")
            if not ok or tl.error or "▁" in tl.output or not any(w in tl.output for w in erwartet):
                print(f"FEHLER: {code} → Deutsch geht nicht")
                fehler += 1
        tl.setLanguages("de", "en")
        tl.setInput("Guten Morgen! Wie geht es dir heute?")
        tl.translateNow()
        warten(app, lambda: not tl.busy and tl.output, 120)
        print("Für die Fotos:", tl.output)

    engine = QQmlApplicationEngine()
    engine.addImportPath(str(ROOT / "shell" / "creative_shell" / "qml"))
    engine.rootContext().setContextProperty("uebersetzer", tl)
    qml = f"""
import QtQuick
import QtQuick.Window
import Creative
import "file://{ROOT}/shell/creative_shell/qml/surfaces"
Item {{
    Window {{
        id: desk
        objectName: "karte"
        width: 400; height: 230; visible: true
        color: Theme.ground
        Rectangle {{
            x: 20; y: 20; width: 330; height: 178; radius: 22
            color: Theme.bar; border.color: Theme.hairline
            UebersetzerCard {{ anchors.fill: parent; anchors.leftMargin: 30; anchors.rightMargin: 12; anchors.topMargin: 10; anchors.bottomMargin: 10 }}
        }}
    }}
    UebersetzerFenster {{ id: fenster; objectName: "fenster"; tl: uebersetzer }}
    Component.onCompleted: fenster.openTranslator()
}}
"""
    qml_file = OUT / "uebersetzer-vorschau.qml"
    qml_file.write_text(qml)
    engine.load(QUrl.fromLocalFile(str(qml_file)))
    if not engine.rootObjects():
        print("QML konnte nicht geladen werden")
        return 1
    warten(app, lambda: False, 2.5)
    from PySide6.QtQuick import QQuickWindow
    for w in app.topLevelWindows():
        if isinstance(w, QQuickWindow):
            name = w.objectName() or "fenster"
            w.grabWindow().save(str(OUT / f"uebersetzer-{name}-{DESIGN}.png"))
            print("Foto:", OUT / f"uebersetzer-{name}-{DESIGN}.png")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
