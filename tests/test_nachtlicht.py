"""Augen schonen (Darstellung): kwinrc lesen und schreiben."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytest.importorskip("PySide6")
spec = importlib.util.spec_from_file_location("nachtlicht", ROOT / "settings/creative_settings/nachtlicht.py")
nl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nl)


def test_standard_ohne_datei(tmp_path):
    assert nl.lesen(tmp_path / "fehlt") == nl.STANDARD


def test_lesen(tmp_path):
    rc = tmp_path / "kwinrc"
    rc.write_text("[Plugins]\nfoo=bar\n\n[NightColor]\nActive=true\nMode=Times\n"
                  "EveningBeginFixed=2130\nMorningBeginFixed=0645\nNightTemperature=3200\n")
    d = nl.lesen(rc)
    assert d == {"an": True, "modus": "uhrzeit", "abends": "21:30", "morgens": "06:45", "waerme": 3200}
    rc.write_text("[NightColor]\nActive=true\nMode=Automatic\nNightTemperature=900\n")
    d = nl.lesen(rc)
    assert d["modus"] == "sonne" and d["waerme"] == nl.WAERME_MIN


def test_eintraege_fuer_kwin():
    e = dict(nl.eintraege({"an": True, "modus": "uhrzeit", "abends": "20:00", "morgens": "7:00", "waerme": 4000}))
    assert e["Active"] == "true" and e["Mode"] == "Times"
    assert e["EveningBeginFixed"] == "2000" and e["MorningBeginFixed"] == "0700"
    assert e["NightTemperature"] == "4000"
    assert dict(nl.eintraege({**nl.STANDARD, "modus": "sonne"}))["Mode"] == "Automatic"


def test_auf_der_seite_darstellung():
    page = (ROOT / "settings/creative_settings/qml/pages/LookPage.qml").read_text(encoding="utf-8")
    assert "nachtlicht.setAn" in page and "nachtlicht.setWaerme" in page
    main = (ROOT / "settings/creative_settings/__main__.py").read_text(encoding="utf-8")
    assert '"nachtlicht": NachtlichtModel()' in main
