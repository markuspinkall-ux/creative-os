"""Weniger Arbeitsspeicher: Menüs, Gibeons Spracherkennung und Broadcast-KI werden freigegeben,
wenn sie eine Weile nicht gebraucht werden – und laden von selbst wieder."""
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))
sys.path.insert(0, str(ROOT / "broadcast"))


def test_speicher_freigeben():
    from creative_shell import speicher
    assert speicher.freigeben() in (True, False)


class _Fenster:
    def __init__(self, sichtbar=False):
        self.sichtbar, self.geloescht = sichtbar, False

    def property(self, name):
        return self.sichtbar if name == "visible" else None

    def deleteLater(self):
        self.geloescht = True


def test_geschlossene_menues_werden_freigegeben():
    from PySide6.QtCore import QCoreApplication
    QCoreApplication.instance() or QCoreApplication([])
    from creative_shell import __main__ as m
    start, panel, offen, msg = _Fenster(), _Fenster(), _Fenster(sichtbar=True), _Fenster()
    eintrag = {k: None for k in m.SURFACES}
    eintrag.update(start=start, panel=panel, notices=offen, messenger=msg)
    selbst = types.SimpleNamespace(_surfaces={"DP-1": eintrag}, _open={k: "" for k in m.POPUPS},
                                   _versteckt_seit={}, _speicher_zurueck=lambda: None)
    selbst._open["notices"] = "DP-1"
    assert m.ShellController.menues_freigeben(selbst, jetzt=1000.0) == 0       # gerade erst zu
    assert m.ShellController.menues_freigeben(selbst, jetzt=1000.0 + m.MENUE_FREIGEBEN_S - 1) == 0
    assert m.ShellController.menues_freigeben(selbst, jetzt=1000.0 + m.MENUE_FREIGEBEN_S) == 2
    assert start.geloescht and panel.geloescht and eintrag["start"] is None and eintrag["panel"] is None
    assert not offen.geloescht and eintrag["notices"] is offen                 # offenes Menü bleibt
    assert not msg.geloescht and eintrag["messenger"] is msg                   # Messenger behält den Entwurf
    # wieder geöffnet → Zeit beginnt von vorn
    neu = _Fenster()
    eintrag["start"] = neu
    m.ShellController.menues_freigeben(selbst, jetzt=5000.0)
    neu.sichtbar = True
    m.ShellController.menues_freigeben(selbst, jetzt=5100.0)
    neu.sichtbar = False
    assert m.ShellController.menues_freigeben(selbst, jetzt=5150.0) == 0


def test_spracherkennung_schlaeft_bei_stille(monkeypatch):
    from creative_shell import assistent
    g = assistent.GibeonAssistent.__new__(assistent.GibeonAssistent)
    g._modell = object()
    g._denkt = False
    g._sprecher = types.SimpleNamespace(speaking=False)
    g._nachfrage_bis = 0.0
    g._zuletzt_gehoert = 0.0
    monkeypatch.setattr(assistent.time, "monotonic", lambda: assistent.RUHE_S + 1)
    assert g._darf_schlafen()
    g._sprecher.speaking = True
    assert not g._darf_schlafen()                                             # spricht gerade
    g._sprecher.speaking = False
    g._zuletzt_gehoert = 5.0
    assert not g._darf_schlafen()                                             # eben erst gesprochen
    g._modell = None
    assert not g._darf_schlafen()


def test_spracherkennung_laedt_von_selbst(monkeypatch):
    from creative_shell import assistent
    g = assistent.GibeonAssistent.__new__(assistent.GibeonAssistent)
    g._modell = None
    geladen = []
    fake = types.ModuleType("faster_whisper")
    fake.WhisperModel = lambda *a, **k: geladen.append(a) or "modell"
    monkeypatch.setitem(sys.modules, "faster_whisper", fake)
    monkeypatch.setattr(assistent, "_vendor_pfade", lambda: None)
    monkeypatch.setattr(assistent, "erkennung_da", lambda: True)
    assert g._modell_bereithalten() == "modell" and len(geladen) == 1
    assert g._modell_bereithalten() == "modell" and len(geladen) == 1         # nur einmal


def test_broadcast_gibt_ki_frei():
    quelle = (ROOT / "broadcast" / "creative_broadcast" / "daemon.py").read_text(encoding="utf-8")
    assert "KI_RUHE_S" in quelle and "matting, upscaler = None, None" in quelle
    assert "if matting is None:" in quelle                                     # lädt wieder, wenn jemand zusieht
    from creative_broadcast import daemon
    daemon.speicher_freigeben()
