"""Datenrettung: Laufwerkswahl (nie die Systemplatte), ddrescue-Mapdatei, PhotoRec-Suche, Retten mit Datum."""
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "datenrettung"
sys.path.insert(0, str(APP))

from gibeon_datenrettung import kern  # noqa: E402

LSBLK = {"blockdevices": [
    {"name": "nvme0n1", "path": "/dev/nvme0n1", "size": 1_000_204_886_016, "type": "disk", "tran": "nvme", "rm": False, "hotplug": False,
     "model": "Samsung SSD", "vendor": None, "fstype": None, "label": None, "mountpoints": [None],
     "children": [{"name": "nvme0n1p3", "path": "/dev/nvme0n1p3", "type": "part", "fstype": "btrfs", "mountpoints": ["/sysroot", "/var"]}]},
    {"name": "sda", "path": "/dev/sda", "size": 5_000_000_000_000, "type": "disk", "tran": "sata", "rm": False, "hotplug": False,
     "model": "Spiele-Platte", "vendor": "WDC", "fstype": None, "mountpoints": [None],
     "children": [{"name": "sda1", "path": "/dev/sda1", "type": "part", "fstype": "ext4", "mountpoints": ["/run/media/markus/Spiele"]}]},
    {"name": "sdb", "path": "/dev/sdb", "size": 63_864_569_856, "type": "disk", "tran": "usb", "rm": True, "hotplug": True,
     "model": "SD Card Reader", "vendor": "Generic", "fstype": None, "mountpoints": [None],
     "children": [{"name": "sdb1", "path": "/dev/sdb1", "type": "part", "fstype": None, "label": None, "mountpoints": [None]}]},
    {"name": "mmcblk0", "path": "/dev/mmcblk0", "size": 32_000_000_000, "type": "disk", "tran": None, "rm": False, "hotplug": False,
     "model": None, "vendor": None, "fstype": None, "mountpoints": [None],
     "children": [{"name": "mmcblk0p1", "path": "/dev/mmcblk0p1", "type": "part", "fstype": "vfat", "label": "HANDY", "mountpoints": [None]}]},
    {"name": "sr0", "path": "/dev/sr0", "size": 0, "type": "rom", "rm": True, "mountpoints": [None]},
]}


def test_laufwerke_nur_wechseldatentraeger():
    l = kern.laufwerke(json.dumps(LSBLK))
    pfade = [x["pfad"] for x in l]
    assert pfade == ["/dev/sdb", "/dev/mmcblk0"], "nie die Systemplatte oder die interne Spiele-Platte"
    assert l[0]["lesbar"] is False and "kein Dateisystem" in l[0]["info"]
    assert l[1]["lesbar"] is True and l[1]["name"].startswith("SD-Karte")


def test_mapfile_und_landkarte():
    g = 1000 * 512
    text = ("# Mapfile. Created by GNU ddrescue version 1.28\n# current_pos  current_status  current_pass\n0x1000 ? 1\n"
            f"#      pos        size  status\n0x00000000  {hex(400 * 512)}  +\n{hex(400 * 512)}  {hex(10 * 512)}  -\n"
            f"{hex(410 * 512)}  {hex(300 * 512)}  +\n{hex(710 * 512)}  {hex(290 * 512)}  ?\n")
    k = kern.lies_mapfile(text, g)
    assert k["gelesen"] == 700 * 512 and k["unlesbar"] == 10 * 512 and k["offen"] == 290 * 512
    assert k["stellen"] == 1 and abs(k["anteil"] - 0.71) < 1e-9
    felder = kern.landkarte(k, 100)
    assert felder[0] == "g" and "u" in felder and felder[71] == "l" and felder[-1] == "o"
    assert kern.landkarte(kern.lies_mapfile("", 0), 10) == ["o"] * 10


def test_photorec_befehl_und_zielname():
    b = kern.suche_befehl("/x/karte.img", "/x/arbeit")
    assert b[:5] == ["photorec", "/log", "/d", "/x/arbeit/fund", "/cmd"] and b[5] == "/x/karte.img"
    assert b[6].startswith("partition_none,") and b[6].endswith(",wholespace,search") and "jpg,enable" in b[6]
    assert "heic" not in kern.suche_befehl("/x/k.img", "/x", heic=False)[6]
    vergeben = set()
    d = datetime(2026, 7, 12, 14, 3)
    assert kern.zielname(d, ".jpg", vergeben) == "2026-07-12 14.03.00.jpg"
    assert kern.zielname(d, ".jpg", vergeben) == "2026-07-12 14.03.00 (2).jpg"
    assert kern.zielname(None, ".mp4", vergeben) == "Ohne Datum.mp4"


def test_helfer_nur_ueber_pkexec():
    r = subprocess.run([sys.executable, str(APP / "bin/gibeon-datenrettung-kopie"), "/dev/sda", "/tmp/a.img", "/tmp/a.map"],
                       capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 2 and "pkexec" in r.stderr
    text = (APP / "bin/gibeon-datenrettung-kopie").read_text()
    assert '"ddrescue", "-r1"' in text and "stat.S_ISBLK" in text and "Wechseldatenträger" in text
    assert "of=" not in text and "dd " not in text, "der Helfer darf nie auf die Karte schreiben"


@pytest.mark.skipif(not (shutil.which("photorec") and shutil.which("ddrescue") and shutil.which("mkfs.vfat") and shutil.which("mcopy")),
                    reason="photorec/ddrescue/mtools fehlen")
def test_echte_rettung_von_kaputter_karte(tmp_path):
    from PIL import Image
    for i in range(5):
        im = Image.new("RGB", (800, 600), (40 * i, 120, 200))
        ex = im.getexif()
        ex[306] = f"2026:07:{12 + i:02d} 14:00:00"
        im.save(tmp_path / f"IMG_{i}.jpg", quality=90, exif=ex)
    karte = tmp_path / "karte.img"
    with open(karte, "wb") as f:
        f.truncate(64 * 1024 * 1024)
    subprocess.run(["mkfs.vfat", "-F", "32", str(karte)], check=True, capture_output=True)
    subprocess.run(["mcopy", "-i", str(karte)] + [str(p) for p in sorted(tmp_path.glob("IMG_*.jpg"))] + ["::/"], check=True)
    with open(karte, "r+b") as f:          # Bootsektor und Anfang der FAT zerstören
        f.write(b"\0" * 512 * 1024)
    kopie, karte_map = tmp_path / "kopie.img", tmp_path / "kopie.map"
    subprocess.run(["ddrescue", "-r1", str(karte), str(kopie), str(karte_map)], check=True, capture_output=True)
    assert kern.lies_mapfile(karte_map.read_text(), karte.stat().st_size)["anteil"] == 1.0
    arbeit = tmp_path / "arbeit"
    arbeit.mkdir()
    subprocess.run(kern.suche_befehl(kopie, arbeit, heic=False), cwd=arbeit, capture_output=True, timeout=120)
    import time
    time.sleep(1.6)
    funde = kern.funde(arbeit)
    assert len(funde) == 5
    daten = sorted(kern.untersuche(p)[0] for p in funde)
    assert daten[0] == datetime(2026, 7, 12, 14, 0)
    ziel = tmp_path / "Gerettet"
    assert kern.retten([(p, kern.untersuche(p)[0]) for p in funde], ziel) == 5
    assert sorted(p.name for p in ziel.iterdir())[0] == "2026-07-12 14.00.00.jpg"


def test_einbindung_und_symbol():
    cf = (ROOT / "image/Containerfile").read_text(encoding="utf-8")
    for teil in ("dnf install -y --skip-unavailable testdisk ddrescue", "/usr/lib/gibeon-datenrettung/gibeon_datenrettung",
                 "/usr/libexec/gibeon-datenrettung-kopie", "org.gibeonos.datenrettung.policy",
                 "/usr/lib/gibeon-datenrettung/gibeon_datenrettung/qml/Main.qml"):
        assert teil in cf, teil
    assert '"gibeon-datenrettung.desktop"' in (ROOT / "theme/apps/creative-apps-sync").read_text(encoding="utf-8")
    pol = (APP / "org.gibeonos.datenrettung.policy").read_text()
    assert "/usr/libexec/gibeon-datenrettung-kopie" in pol and "auth_admin_keep" in pol
    svg = (APP / "gibeon-datenrettung.svg").read_text()
    assert '<rect x="4" y="4" width="56" height="56" rx="16" fill="#232836" stroke="#8fb3ff" stroke-width="2"/>' in svg
    assert "Gradient" not in svg and "<text" not in svg
    d = (APP / "gibeon-datenrettung.desktop").read_text()
    assert "Exec=gibeon-datenrettung" in d and "Categories=Utility;System;" in d
