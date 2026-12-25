"""Systemsteuerung › KI-Updates: erkennt eingerichtete KIs, veraltete Modelle und neuere Container."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "settings"))
pytest.importorskip("PySide6")
from creative_settings import ki_updates as ku  # noqa: E402


@pytest.fixture
def ki(tmp_path, monkeypatch):
    lib, var = tmp_path / "lib", tmp_path / "var"
    lib.mkdir()
    monkeypatch.setattr(ku, "LIB", lib)
    monkeypatch.setattr(ku, "VAR", var)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    (lib / "modelle.json").write_text(json.dumps({"qwen4": {"name": "Qwen 4", "datei": "q4.gguf", "groesse": 5}}))
    (lib / "sprache.json").write_text(json.dumps({"klein": {"ordner": "whisper-neu", "dateien": [{"datei": "model.bin", "groesse": 3}]}}))
    (lib / "stimmen.json").write_text(json.dumps({"thorsten": {"dateien": [{"datei": "t.onnx", "groesse": 4}]},
                                                  "kerstin": {"dateien": [{"datei": "k.onnx", "groesse": 2}]}}))
    return lib, var


def test_nichts_eingerichtet(ki):
    assert ku.qwen_stand()[0] is False
    assert ku.sprache_stand() == (False, True)
    assert ku.stimmen_stand() == ([], [])
    assert ku.KiUpdatesModel().pruefe() == []


def test_alte_modelle_sind_updates(ki):
    _lib, var = ki
    (var / "modelle").mkdir(parents=True)
    (var / "modelle" / "gemma.gguf").write_bytes(b"alt")
    assert ku.qwen_stand() == (True, False, "Qwen 4")
    (var / "modelle" / "q4.gguf").write_bytes(b"12345")
    assert ku.qwen_stand() == (True, True, "Qwen 4")
    (var / "sprache" / "whisper-alt").mkdir(parents=True)
    assert ku.sprache_stand() == (True, False)
    (var / "sprache" / "whisper-neu").mkdir()
    (var / "sprache" / "whisper-neu" / "model.bin").write_bytes(b"abc")
    assert ku.sprache_stand() == (True, True)
    (var / "stimmen").mkdir()
    (var / "stimmen" / "t.onnx").write_bytes(b"123")          # falsche Größe → neue Fassung
    assert ku.stimmen_stand() == (["thorsten"], ["thorsten"])
    rows = {r["key"]: r for r in ku.KiUpdatesModel().pruefe()}
    assert rows["qwen"]["status"] == "aktuell" and rows["sprache"]["status"] == "aktuell"
    assert rows["stimmen"]["status"] == "update" and rows["stimmen"]["system"]
    befehle = ku.KiUpdatesModel().befehle("stimmen")
    assert befehle == [["pkexec", ku.KI_SETUP, "stimme", "thorsten"]]
    assert ku.KiUpdatesModel().befehle("qwen") == [["pkexec", ku.KI_SETUP, "laden", "qwen4"]]


def test_container(ki, tmp_path):
    k = next(x for x in ku.container_komponenten() if x["key"] == "trellis")
    assert ku.container_stand(k) == "fehlt"
    Path(k["marke"]).parent.mkdir(parents=True)
    Path(k["marke"]).write_text("1")
    assert ku.container_stand(k, entfernt=lambda i: "sha256:neu", lokal=lambda i: {"sha256:alt"}) == "update"
    assert ku.container_stand(k, entfernt=lambda i: "sha256:neu", lokal=lambda i: {"sha256:neu"}) == "aktuell"
    assert ku.container_stand(k, entfernt=lambda i: "x", lokal=lambda i: None) == "update"   # Container fehlt

    def offline(_i):
        raise OSError("offline")
    assert ku.container_stand(k, entfernt=offline, lokal=lambda i: set()) == "unbekannt"
    assert ku.KiUpdatesModel().befehle("trellis2") == [["/usr/lib/creative-3d/creative3d-setup", "--modell", "trellis2"]]


def test_fortschritt_lesen(ki):
    m = ku.KiUpdatesModel()
    m._rows = [{"key": "musik", "name": "x", "status": "laeuft", "note": "", "progress": 0, "hint": "", "system": False}]
    puffer = {"fehler": ""}
    m._zeile("musik", "STEP 3 6 Lade Modelle …", puffer)
    assert m.rows[0]["progress"] == 33 and m.rows[0]["note"] == "Lade Modelle …"
    m._zeile("ki", "FORTSCHRITT 50 halb", puffer)
    m._zeile("musik", "FEHLER: Zu wenig Speicherplatz", puffer)
    assert puffer["fehler"] == "Zu wenig Speicherplatz"


def test_seite_eingetragen():
    main = (ROOT / "settings/creative_settings/qml/Main.qml").read_text(encoding="utf-8")
    assert 'file: "KiUpdatesPage.qml"' in main
    assert '"kiUpdates": KiUpdatesModel()' in (ROOT / "settings/creative_settings/__main__.py").read_text(encoding="utf-8")
