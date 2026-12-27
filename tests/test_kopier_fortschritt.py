"""Kopieren und Verschieben in Dateien melden den Fortschritt (Ring an der Taskleiste)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "files"))

from creative_files import fsops  # noqa: E402


def _baum(wurzel: Path):
    (wurzel / "Urlaub" / "Tag 1").mkdir(parents=True)
    (wurzel / "Urlaub" / "Tag 1" / "a.bin").write_bytes(os.urandom(5 * 1024 * 1024 + 17))
    (wurzel / "Urlaub" / "b.txt").write_text("hallo")
    (wurzel / "Urlaub" / "link").symlink_to("b.txt")
    (wurzel / "einzeln.bin").write_bytes(os.urandom(300_000))


def test_kopieren_meldet_bis_100_prozent(tmp_path):
    quelle, ziel = tmp_path / "q", tmp_path / "z"
    quelle.mkdir()
    ziel.mkdir()
    _baum(quelle)
    meldungen = []
    with fsops.mit_fortschritt(lambda fs: meldungen.append((fs.geschafft, fs.gesamt, fs.fertig, fs.dateien))):
        fsops.copy_into([quelle / "Urlaub", quelle / "einzeln.bin"], ziel)
    gesamt = 5 * 1024 * 1024 + 17 + 5 + 300_000
    assert meldungen[0][1] == gesamt and meldungen[0][3] == 3          # Verknüpfung zählt nicht
    assert meldungen[-1][0] == gesamt and meldungen[-1][2] == 3
    assert len(meldungen) >= 3                                          # unterwegs mehrere Meldungen
    assert (ziel / "Urlaub" / "Tag 1" / "a.bin").read_bytes() == (quelle / "Urlaub" / "Tag 1" / "a.bin").read_bytes()
    assert os.readlink(ziel / "Urlaub" / "link") == "b.txt"            # Verknüpfungen bleiben Verknüpfungen
    assert fsops._fortschritt is None


def test_verschieben_auf_demselben_laufwerk_zaehlt_nichts(tmp_path):
    quelle, ziel = tmp_path / "q", tmp_path / "z"
    quelle.mkdir()
    ziel.mkdir()
    _baum(quelle)
    meldungen = []
    with fsops.mit_fortschritt(lambda fs: meldungen.append(fs.gesamt)):
        fsops.move_into([quelle / "Urlaub"], ziel)
    assert (ziel / "Urlaub" / "b.txt").exists() and not (quelle / "Urlaub").exists()
    assert meldungen == [0]


def test_ohne_fortschritt_wie_bisher(tmp_path):
    quelle, ziel = tmp_path / "q", tmp_path / "z"
    quelle.mkdir()
    ziel.mkdir()
    _baum(quelle)
    fsops.copy_into([quelle / "einzeln.bin"], ziel)
    assert (ziel / "einzeln.bin").stat().st_size == 300_000
