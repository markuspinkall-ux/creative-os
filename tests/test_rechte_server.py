"""Dateibrowser: Eigenschaften zeigen wieder alles, und Rechte (755, 666 …) lassen sich auch auf dem
Gibeon Server setzen – über das Server Center, angemeldet per HMAC mit Einmal-Nummer."""
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server-os" / "center"))
sys.path.insert(0, str(ROOT / "shell"))
from gibeon_center import freigaben  # noqa: E402
from gibeon_center.util import Fehler  # noqa: E402
from creative_shell import gibeon_server  # noqa: E402


@pytest.fixture
def server(tmp_path, monkeypatch):
    wurzel = tmp_path / "freigaben"
    (wurzel / "familie" / "ordner").mkdir(parents=True)
    datei = wurzel / "familie" / "ordner" / "index.html"
    datei.write_text("hallo")
    os.chmod(datei, 0o644)
    pw = tmp_path / "pw.json"
    pw.write_text(json.dumps({"markus": "geheim123", "adrian": "kinder123"}))
    daten = {"benutzer": ["adrian", "markus"], "freigaben": [
        {"name": "familie", "rechte": {"markus": "schreiben", "adrian": "lesen"}}], "www": {}}
    monkeypatch.setattr(freigaben, "WURZEL", str(wurzel))
    monkeypatch.setattr(freigaben, "PASSWOERTER", str(pw))
    monkeypatch.setattr(freigaben, "lade", lambda: daten)
    return datei


def _anfrage(benutzer, pw, pfad, modus="", freigabe="familie"):
    nummer = freigaben.rechte_nummer()["nummer"]
    return {"benutzer": benutzer, "freigabe": freigabe, "pfad": pfad, "modus": modus, "nummer": nummer,
            "signatur": gibeon_server.signatur(pw, nummer, benutzer, freigabe, pfad, modus)}


def test_lesen_und_setzen(server):
    r = freigaben.rechte_dateibrowser(_anfrage("markus", "geheim123", "ordner/index.html"), "10.0.0.5")
    assert r["modus"] == "644"
    r = freigaben.rechte_dateibrowser(_anfrage("markus", "geheim123", "ordner/index.html", "777"), "10.0.0.5")
    assert r["modus"] == "777" and (server.stat().st_mode & 0o777) == 0o777


def test_signatur_gleich_auf_beiden_seiten():
    assert gibeon_server.signatur("pw", "n", "b", "f", "p", "755") == freigaben.rechte_signatur("pw", "n", "b", "f", "p", "755")


def test_falsches_passwort_und_nummer_nur_einmal(server):
    with pytest.raises(Fehler) as e:
        freigaben.rechte_dateibrowser(_anfrage("markus", "falsch", "ordner/index.html", "777"), "10.0.0.6")
    assert e.value.status == 403
    b = _anfrage("markus", "geheim123", "ordner/index.html")
    freigaben.rechte_dateibrowser(dict(b), "10.0.0.6")
    with pytest.raises(Fehler):                       # dieselbe Nummer ein zweites Mal
        freigaben.rechte_dateibrowser(dict(b), "10.0.0.6")
    b = _anfrage("markus", "geheim123", "ordner/index.html", "600")
    b["modus"] = "777"                                # unterwegs verändert → Signatur passt nicht
    with pytest.raises(Fehler):
        freigaben.rechte_dateibrowser(b, "10.0.0.6")
    assert (server.stat().st_mode & 0o777) == 0o644


def test_nur_mit_schreibrecht(server):
    assert freigaben.rechte_dateibrowser(_anfrage("adrian", "kinder123", "ordner/index.html"), "10.0.0.7")["modus"] == "644"
    with pytest.raises(Fehler) as e:
        freigaben.rechte_dateibrowser(_anfrage("adrian", "kinder123", "ordner/index.html", "777"), "10.0.0.7")
    assert e.value.status == 403


def test_kein_ausbruch_aus_der_freigabe(server, tmp_path):
    (tmp_path / "geheim.txt").write_text("x")
    os.symlink(tmp_path / "geheim.txt", server.parent / "link")
    for pfad in ("../../geheim.txt", "ordner/link", "/etc/passwd"):
        with pytest.raises(Fehler):
            freigaben.rechte_dateibrowser(_anfrage("markus", "geheim123", pfad, "777"), "10.0.0.8")
    with pytest.raises(Fehler):                       # Hauptordner bleibt, wie er ist
        freigaben.rechte_dateibrowser(_anfrage("markus", "geheim123", "", "777"), "10.0.0.8")
    with pytest.raises(Fehler):                       # nur drei Ziffern, keine Sonderbits
        freigaben.rechte_dateibrowser(_anfrage("markus", "geheim123", "ordner/index.html", "4755"), "10.0.0.8")


def test_ordner_behalten_setgid(server):
    ordner = server.parent
    os.chmod(ordner, 0o2775)
    freigaben.rechte_dateibrowser(_anfrage("markus", "geheim123", "ordner", "777"), "10.0.0.9")
    assert ordner.stat().st_mode & 0o7777 == 0o2777


def test_ort_in_freigabe(tmp_path, monkeypatch):
    gvfs = tmp_path / "gvfs"
    share = gvfs / "smb-share:server=gibeon-server.local,share=familie"
    (share / "a").mkdir(parents=True)
    monkeypatch.setattr(gibeon_server, "_gvfs_dir", lambda: gvfs)
    monkeypatch.setattr(gibeon_server, "verbindung",
                        lambda: {"host": "gibeon-server.local", "benutzer": "markus", "freigaben": ["familie"]})
    assert gibeon_server.ort_in_freigabe(share / "a" / "b.txt") == ("familie", "a/b.txt")
    assert gibeon_server.ort_in_freigabe(share) == ("familie", "")
    assert gibeon_server.ort_in_freigabe("/home/markus/b.txt") is None


def test_eigenschaften_kommen_in_qml_an(tmp_path):
    """Früher Signal(object): in QML kam ein leeres Objekt an – der Dialog blieb bei jeder Datei leer."""
    (tmp_path / "datei.txt").write_text("hallo welt")
    skript = textwrap.dedent(f"""
        import sys
        sys.path.insert(0, {str(ROOT / "files")!r})
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtQml import QQmlApplicationEngine
        app = QGuiApplication([])
        from creative_files.backend import FileManager
        fm = FileManager({str(tmp_path)!r})
        e = QQmlApplicationEngine()
        e.rootContext().setContextProperty("fm", fm)
        e.loadData(b'import QtQuick\\nQtObject {{ property var c: Connections {{ target: fm\\n'
                   b' function onPropertiesReady(i) {{ console.log("NAME=" + i.name + " MODE=" + i.mode) }} }} }}')
        fm.select(0, "single")
        fm.requestProperties()
    """)
    out = subprocess.run([sys.executable, "-c", skript], capture_output=True, text=True, timeout=60,
                         env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
    assert "NAME=datei.txt MODE=" in out.stderr + out.stdout, out.stderr[-1500:]
    assert "NAME=undefined" not in out.stderr + out.stdout
