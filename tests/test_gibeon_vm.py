"""Gibeon VM: virtuelle PCs – Profile, Anlegen, QEMU-Befehl je Hardware, QMP."""
import json
import socket
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vm"))


@pytest.fixture
def kern(tmp_path, monkeypatch):
    for k in ("XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR"):
        monkeypatch.setenv(k, str(tmp_path / k))
    from gibeon_vm import kern
    code, var = tmp_path / "OVMF_CODE.fd", tmp_path / "OVMF_VARS.fd"
    code.write_bytes(b"c")
    var.write_bytes(b"v")
    monkeypatch.setitem(kern.OVMF, "uefi", [(str(code), str(var))])
    monkeypatch.setitem(kern.OVMF, "uefi-secure", [(str(code), str(var))])
    return kern


def test_anlegen_und_grenzen(kern):
    vm = kern.neue_maschine("  Mein   Test ", "alt", kerne=999, ram=10, platte=5)
    assert vm["name"] == "Mein Test" and vm["profil"] == "alt"
    assert vm["kerne"] == 32 and vm["ram"] == 1024 and vm["platte"] == 16
    assert [v["id"] for v in kern.alle()] == [vm["id"]]
    unbekannt = kern.neue_maschine("x", "gibtsnicht")
    assert unbekannt["profil"] == "modern"
    kern.loesche(vm["id"])
    assert [v["id"] for v in kern.alle()] == [unbekannt["id"]]
    kern.loesche("../../etc")                     # nur echte Maschinen-IDs


def _arg(args, schalter):
    return [args[i + 1] for i, a in enumerate(args) if a == schalter]


def test_befehl_je_profil(kern, tmp_path):
    modern = kern.neue_maschine("Gibeon", "modern", gibeon=True)
    kern.gibeon_iso().write_bytes(b"iso")
    a = kern.befehl(modern, kvm=True)
    assert "q35,accel=kvm" in a and "host" in a
    assert any("virtio-vga-gl" == x for x in a) and any(x.startswith("gtk,gl=on") for x in a)
    assert any("if=pflash" in x and "readonly=on" in x for x in a)
    assert any(str(kern.gibeon_iso()) in x and "media=cdrom" in x for x in a)
    assert "order=dc,menu=on" in a

    alt = kern.neue_maschine("Alt", "alt")
    a = kern.befehl(alt, kvm=False)
    assert "pc,accel=tcg" in a and "max" in a
    assert not any("if=pflash" in x for x in a)                       # klassisches BIOS
    assert "VGA" in a and "e1000,netdev=netz" in a and any(x.startswith("ide-hd") for x in a)

    win = kern.neue_maschine("Windows", "windows", iso=str(tmp_path / "win.iso"))
    (tmp_path / "win.iso").write_bytes(b"x")
    a = kern.befehl(win, tpm_sock="/tmp/tpm.sock", kvm=True)
    assert any("smm=on" in x for x in a) and "driver=cfi.pflash01,property=secure,value=on" in a
    assert "tpm-tis,tpmdev=tpm0" in a and any("win.iso" in x for x in a)

    laptop = kern.neue_maschine("Laptop", "laptop")
    a = kern.befehl(laptop, kvm=True)
    assert "virtio-vga,xres=1366,yres=768" in a
    assert "order=c,menu=on" in a                                     # ohne Medium: von der Platte


def test_vorbereiten_legt_uefi_vars_an(kern, monkeypatch):
    vm = kern.neue_maschine("Test", "modern")
    aufrufe = []
    monkeypatch.setattr(kern.subprocess, "run", lambda args, **k: (aufrufe.append(args), type("R", (), {"returncode": 0, "stderr": ""})())[1])
    assert kern.vorbereiten(vm) == ""
    assert aufrufe and aufrufe[0][:4] == ["qemu-img", "create", "-q", "-f"] and aufrufe[0][-1] == "64G"
    assert (kern.daten() / vm["id"] / "uefi-vars.fd").read_bytes() == b"v"


def test_qmp(kern):
    vm = kern.neue_maschine("Test", "modern")
    pfad = kern.qmp_pfad(vm)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(str(pfad))
    srv.listen(1)
    bekommen = []

    def antworte():
        c, _ = srv.accept()
        f = c.makefile("rwb")
        f.write(b'{"QMP": {}}\n')
        f.flush()
        for _ in range(2):
            bekommen.append(json.loads(f.readline())["execute"])
            f.write(b'{"return": {}}\n')
            f.flush()
        c.close()
    t = threading.Thread(target=antworte)
    t.start()
    assert kern.qmp(vm, "system_powerdown")
    t.join(3)
    srv.close()
    assert bekommen == ["qmp_capabilities", "system_powerdown"]


def test_eingebaut():
    cf = (ROOT / "image/Containerfile").read_text(encoding="utf-8")
    for teil in ("qemu-system-x86-core", "edk2-ovmf", "swtpm", "COPY vm/gibeon_vm /usr/lib/gibeon-vm/gibeon_vm",
                 "/usr/lib/gibeon-vm/gibeon_vm/qml/Main.qml"):
        assert teil in cf, teil
    svg = (ROOT / "vm/gibeon-vm.svg").read_text(encoding="utf-8")
    assert 'rx="16" fill="#232836" stroke="#8fb3ff"' in svg                 # Gibeon-Kachelstil
