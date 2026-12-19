"""Dateibrowser: Auf Server-Freigaben (gvfs, Netzlaufwerke) gibt es keinen Papierkorb – dort wird
nach Rückfrage endgültig gelöscht."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "files"))
from creative_files import fsops  # noqa: E402


def test_server_freigabe_ohne_papierkorb(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/run/user/1000")
    assert not fsops.has_trash("/run/user/1000/gvfs/smb-share:server=gibeon.local,share=www/index.html")
    monkeypatch.setattr(fsops, "_mounts", lambda: iter([("/", "btrfs"), ("/mnt/nas", "cifs"), ("/mnt/nas2", "ext4")]))
    assert not fsops.has_trash("/mnt/nas/ordner/datei.txt")
    assert fsops.has_trash("/mnt/nas2/datei.txt")
    assert fsops.has_trash(str(tmp_path / "a.txt"))


def test_endgueltig_loeschen(tmp_path):
    ordner = tmp_path / "seite"
    (ordner / "bilder").mkdir(parents=True)
    (ordner / "bilder" / "a.png").write_bytes(b"x")
    datei = tmp_path / "index.html"
    datei.write_text("hallo")
    fsops.delete_permanently(ordner)
    fsops.delete_permanently(datei)
    assert not ordner.exists() and not datei.exists()
