"""Gesichtsschlüssel: Speichern, Vergleich, PAM-Weg (ohne Kamera und ohne Modelle)."""
import importlib.machinery
import importlib.util
import io
import json
import os
import pwd
import signal
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HELFER = ROOT / "login" / "gibeon-gesichtsschluessel"


def laden(tmp_path, monkeypatch):
    monkeypatch.setenv("GESICHT_DATEN", str(tmp_path / "daten"))
    loader = importlib.machinery.SourceFileLoader("gesicht", str(HELFER))
    spec = importlib.util.spec_from_loader("gesicht", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def test_vergleich(tmp_path, monkeypatch):
    g = laden(tmp_path, monkeypatch)
    a = [1.0] + [0.0] * 127
    b = [0.9, 0.3] + [0.0] * 126
    c = [0.0, 1.0] + [0.0] * 126
    assert g.passt([a], b) and not g.passt([a], c)
    assert g.aehnlichkeit(a, [0.0] * 128) == 0.0


def test_pam_mit_passwort_ohne_kamera(tmp_path, monkeypatch):
    g = laden(tmp_path, monkeypatch)
    monkeypatch.setenv("PAM_USER", "markus")
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"geheim\0")))
    monkeypatch.setattr(g, "Erkennung", lambda: pytest.fail("Kamera trotz Passwort"))
    assert g.pam() == 1                                  # Passwort getippt → normaler Weg


def test_pam_erkennt_gesicht(tmp_path, monkeypatch):
    g = laden(tmp_path, monkeypatch)
    ich = pwd.getpwuid(os.getuid()).pw_name
    os.makedirs(g.DATEN)
    gesicht = [1.0] + [0.0] * 127
    Path(g.DATEN, "uebersicht.json").write_text(json.dumps({ich: {"aktiv": True, "bilder": 1}}))
    Path(g.DATEN, f"{ich}.json").write_text(json.dumps({"merkmale": [gesicht]}))

    class Kamera:
        def __init__(self, treffer):
            self.treffer = treffer

        def bilder(self, _dauer):
            yield from self.treffer

        def merkmal(self, bild):
            return bild

    monkeypatch.setenv("PAM_USER", ich)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"\0")))
    monkeypatch.setattr(g, "Erkennung", lambda: Kamera([gesicht, gesicht]))
    assert g.pam() == 0
    signal.alarm(0)
    fremd = [0.0, 1.0] + [0.0] * 126
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"")))
    monkeypatch.setattr(g, "Erkennung", lambda: Kamera([gesicht, fremd, None, gesicht]))
    assert g.pam() == 1                                  # nie zweimal hintereinander erkannt
    Path(g.DATEN, "uebersicht.json").write_text(json.dumps({ich: {"aktiv": False, "bilder": 1}}))
    monkeypatch.setattr(g, "Erkennung", lambda: pytest.fail("ausgeschaltet, trotzdem Kamera"))
    assert g.pam() == 1


def test_pam_kontowechsel_bricht_ab(tmp_path, monkeypatch):
    """Anderes Konto gewählt, während die Kamera noch schaut: das vorige Konto geht nicht auf."""
    g = laden(tmp_path, monkeypatch)
    abbruch = tmp_path / "abbruch"
    monkeypatch.setattr(g, "ABBRUCH", str(abbruch))
    ich = pwd.getpwuid(os.getuid()).pw_name
    os.makedirs(g.DATEN)
    gesicht = [1.0] + [0.0] * 127
    Path(g.DATEN, "uebersicht.json").write_text(json.dumps({ich: {"aktiv": True, "bilder": 1}}))
    Path(g.DATEN, f"{ich}.json").write_text(json.dumps({"merkmale": [gesicht]}))

    class Kamera:
        def bilder(self, _dauer):
            yield gesicht
            abbruch.write_text("1")           # Kind wird angeklickt, Papa schaut weiter in die Kamera
            yield gesicht
            yield gesicht

        def merkmal(self, bild):
            return bild

    monkeypatch.setenv("PAM_USER", ich)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"")))
    monkeypatch.setattr(g, "Erkennung", Kamera)
    assert g.pam() == 1
    signal.alarm(0)
    # alter Abbruch (vor dem Versuch) stört einen neuen Versuch nicht
    os.utime(abbruch, (1, 1))
    monkeypatch.setattr(g, "Erkennung", lambda: type("K", (), {"bilder": lambda s, d: iter([gesicht, gesicht]),
                                                             "merkmal": lambda s, b: b})())
    assert g.pam() == 0
    signal.alarm(0)


@pytest.mark.skipif(os.geteuid() != 0, reason="chown braucht root")
def test_speichern_und_loeschen(tmp_path, monkeypatch):
    g = laden(tmp_path, monkeypatch)
    ich = pwd.getpwuid(os.getuid()).pw_name
    g.speichern(ich, [[0.1] * 128] * 3)
    assert g.uebersicht()[ich] == {"bilder": 3, "aktiv": True}
    assert oct(os.stat(Path(g.DATEN, f"{ich}.json")).st_mode & 0o777) == "0o640"
    g.speichern(ich, g.merkmale_lesen(ich), aktiv=False)
    assert g.uebersicht()[ich]["aktiv"] is False
    g.speichern(ich, [], aktiv=False)
    assert ich not in g.uebersicht() and not Path(g.DATEN, f"{ich}.json").exists()


def test_pam_zeile_vor_dem_passwort(tmp_path):
    pam = tmp_path / "sddm"
    pam.write_text("#%PAM-1.0\nauth       substack    password-auth\naccount    include     password-auth\n")
    skript = (ROOT / "login" / "gesichtsschluessel-pam.sh").read_text()
    skript = skript.replace("/etc/pam.d/$dienst /usr/lib/pam.d/$dienst", f"{tmp_path}/$dienst")
    datei = tmp_path / "pam.sh"
    datei.write_text(skript)
    for _ in range(2):                                  # zweimal: nichts doppelt
        subprocess.run(["sh", str(datei)], check=True, capture_output=True)
    zeilen = pam.read_text().splitlines()
    assert "pam_exec.so quiet expose_authtok /usr/libexec/gibeon-gesichtsschluessel pam" in zeilen[1]
    assert "default=ignore" in zeilen[1] and zeilen[2].endswith("password-auth")
    assert sum("gesichtsschluessel" in z for z in zeilen) == 1


def test_pam_fehler_fuehrt_zum_passwort(tmp_path, monkeypatch):
    g = laden(tmp_path, monkeypatch)
    ich = pwd.getpwuid(os.getuid()).pw_name
    os.makedirs(g.DATEN)
    Path(g.DATEN, "uebersicht.json").write_text(json.dumps({ich: {"aktiv": True, "bilder": 1}}))
    Path(g.DATEN, f"{ich}.json").write_text(json.dumps({"merkmale": [[1.0] * 128]}))
    monkeypatch.setenv("PAM_USER", ich)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"")))

    def kaputt():
        raise RuntimeError("Kamera weg")
    monkeypatch.setattr(g, "Erkennung", kaputt)
    assert g.main(["pam"]) == 1
    signal.alarm(0)
