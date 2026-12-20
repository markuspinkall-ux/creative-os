"""Dateien: Laufwerke für sich selbst umbenennen – nur Anzeige, das Laufwerk bleibt unverändert."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "files"))


def test_eigene_namen(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from creative_files import fsops
    fsops.laufwerk_umbenennen("uuid:1234", "  Spiele   Platte ")
    assert fsops.laufwerknamen() == {"uuid:1234": "Spiele Platte"}
    fsops.laufwerk_umbenennen("uuid:1234", "")
    assert fsops.laufwerknamen() == {}


def test_schluessel_aus_uuid():
    from creative_files import fsops
    data = {"blockdevices": [{"name": "sdb", "type": "disk", "rota": True, "tran": "sata", "children": [
        {"name": "sdb1", "path": "/dev/sdb1", "type": "part", "fstype": "ext4", "uuid": "abcd-1",
         "mountpoints": ["/mnt/daten"], "fssize": 100, "fsused": 10}]}]}
    d = [x for x in fsops.parse_lsblk(data) if x["device"] == "/dev/sdb1"][0]
    assert d["key"] == "uuid:abcd-1"


def test_menue_fuer_alle_laufwerke():
    main = (ROOT / "files/creative_files/qml/Main.qml").read_text(encoding="utf-8")
    assert "fm.renameDrive(d.key, n)" in main and "drive.server !== true" in main
    assert "if (modelData.server === true) side.serverMenuRequested" not in (ROOT / "files/creative_files/qml/Sidebar.qml").read_text(encoding="utf-8")


def test_bezeichnung_ist_name():
    """In der Systemsteuerung umbenannt (Bezeichnung) → so heißt das Laufwerk auch im Dateibrowser."""
    from creative_files import fsops
    data = {"blockdevices": [{"name": "sdb", "type": "disk", "rota": False, "tran": "sata", "children": [
        {"name": "sdb1", "path": "/dev/sdb1", "type": "part", "fstype": "ext4", "label": "Spiele",
         "mountpoints": ["/mnt/spiele"], "fssize": 100, "fsused": 10},
        {"name": "sdb2", "path": "/dev/sdb2", "type": "part", "fstype": "ext4",
         "mountpoints": ["/mnt/x"], "fssize": 100, "fsused": 10}]}]}
    d = {x["device"]: x for x in fsops.parse_lsblk(data)}
    assert d["/dev/sdb1"]["name"] == "Spiele" and d["/dev/sdb1"]["tag"] == "SSD"
    assert d["/dev/sdb2"]["name"] == "SSD" and d["/dev/sdb2"]["tag"] == ""
