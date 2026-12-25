"""Gibeon VM – virtuelle PCs mit QEMU/KVM, ohne Fachwissen.

Jede Maschine ist ein Ordner unter ~/.local/share/gibeon-vm/maschinen/<id>:
  vm.json          Name, Hardware-Profil, Kerne, Arbeitsspeicher, Festplatte, Installationsmedium
  festplatte.qcow2 die virtuelle Festplatte (wächst erst mit dem Inhalt)
  uefi-vars.fd     UEFI-Einstellungen (nur bei UEFI-Profilen)
  tpm/             TPM 2.0 für Windows 11 (swtpm)

Hardware-Profile bilden verschiedene echte PCs nach – um zu sehen, ob ein System (z. B. Gibeon OS)
überall startet: moderner PC, alter PC mit BIOS, Laptop, ohne 3D-Grafik, Windows-11-PC.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import os
import re
import shutil
import socket
import subprocess
import time
import uuid
from pathlib import Path

# Neueste Gibeon-OS-ISO (Netzinstallation, AMD/Intel-Variante – die richtige für virtuelle PCs)
GIBEON_ISO_URL = "https://github.com/markuspinkall-ux/creative-os/releases/download/installer/creative-os-amd.iso"
N_ = lambda t: t  # noqa: E731 – für die Übersetzung markiert, übersetzt wird in der Oberfläche

PROFILE = {
    "modern": {"name": N_("Moderner PC"), "text": N_("UEFI, schnelle Festplatte, 3D-Grafik – wie ein aktueller PC"),
               "firmware": "uefi", "maschine": "q35", "kerne": 4, "ram": 8192, "platte": 64,
               "grafik": "virtio-gl", "platte_bus": "virtio", "netz": "virtio-net-pci"},
    "alt": {"name": N_("Alter PC (BIOS)"), "text": N_("Klassisches BIOS, SATA, einfache Grafik, wenig Speicher"),
            "firmware": "bios", "maschine": "pc", "kerne": 2, "ram": 2048, "platte": 32,
            "grafik": "std", "platte_bus": "sata", "netz": "e1000"},
    "laptop": {"name": N_("Laptop"), "text": N_("UEFI, 1366 × 768, 4 GB Arbeitsspeicher"),
               "firmware": "uefi", "maschine": "q35", "kerne": 4, "ram": 4096, "platte": 64,
               "grafik": "virtio", "aufloesung": (1366, 768), "platte_bus": "sata", "netz": "e1000e"},
    "ohne3d": {"name": N_("Ohne 3D-Grafik"), "text": N_("UEFI, nur einfache Grafik – wie ein PC ohne passenden Treiber"),
               "firmware": "uefi", "maschine": "q35", "kerne": 4, "ram": 4096, "platte": 64,
               "grafik": "std", "platte_bus": "virtio", "netz": "virtio-net-pci"},
    "windows": {"name": N_("Windows 11"), "text": N_("UEFI mit Secure Boot und TPM 2.0, SATA-Festplatte"),
                "firmware": "uefi-secure", "tpm": True, "maschine": "q35", "kerne": 4, "ram": 8192, "platte": 128,
                "grafik": "std", "platte_bus": "sata", "netz": "e1000e"},
}
GRENZEN = {"kerne": (1, 32), "ram": (1024, 65536), "platte": (16, 2048)}


# ---- Orte ----------------------------------------------------------------------------------------
def daten():
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    p = Path(base) / "gibeon-vm" / "maschinen"
    p.mkdir(parents=True, exist_ok=True)
    return p


def zwischenspeicher():
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    p = Path(base) / "gibeon-vm"
    p.mkdir(parents=True, exist_ok=True)
    return p


def laufzeit():
    base = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    p = Path(base) / "gibeon-vm"
    p.mkdir(parents=True, exist_ok=True, mode=0o700)
    return p


def gibeon_iso():
    return zwischenspeicher() / "gibeon-os.iso"


# ---- Werkzeuge -------------------------------------------------------------------------------------
def qemu():
    return shutil.which("qemu-system-x86_64") or shutil.which("qemu-kvm") or "/usr/libexec/qemu-kvm"


def kvm_da():
    return os.access("/dev/kvm", os.R_OK | os.W_OK)


def bereit():
    """(ok, grund) – ist alles für virtuelle PCs da?"""
    if not (shutil.which("qemu-system-x86_64") or shutil.which("qemu-kvm") or os.path.exists("/usr/libexec/qemu-kvm")):
        return False, tr("QEMU fehlt – bitte Gibeon OS aktualisieren.")
    if not shutil.which("qemu-img"):
        return False, tr("qemu-img fehlt – bitte Gibeon OS aktualisieren.")
    hinweis = tr("Ohne Hardware-Beschleunigung (KVM) – virtuelle PCs laufen langsam. Im BIOS/UEFI „Virtualisierung“ (Intel VT-x / AMD-V) einschalten.")
    return True, "" if kvm_da() else hinweis


OVMF = {
    "uefi": [("/usr/share/edk2/ovmf/OVMF_CODE_4M.qcow2", "/usr/share/edk2/ovmf/OVMF_VARS_4M.qcow2"),
             ("/usr/share/edk2/ovmf/OVMF_CODE.fd", "/usr/share/edk2/ovmf/OVMF_VARS.fd"),
             ("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_VARS_4M.fd"),
             ("/usr/share/OVMF/OVMF_CODE.fd", "/usr/share/OVMF/OVMF_VARS.fd")],
    "uefi-secure": [("/usr/share/edk2/ovmf/OVMF_CODE_4M.secboot.qcow2", "/usr/share/edk2/ovmf/OVMF_VARS_4M.secboot.qcow2"),
                    ("/usr/share/edk2/ovmf/OVMF_CODE.secboot.fd", "/usr/share/edk2/ovmf/OVMF_VARS.secboot.fd"),
                    ("/usr/share/OVMF/OVMF_CODE_4M.secboot.fd", "/usr/share/OVMF/OVMF_VARS_4M.ms.fd")],
}


def ovmf(art):
    """(code, vars-vorlage) oder None."""
    for code, var in OVMF.get(art, []):
        if os.path.exists(code) and os.path.exists(var):
            return code, var
    return None


# ---- Maschinen --------------------------------------------------------------------------------------
def _grenze(feld, wert):
    lo, hi = GRENZEN[feld]
    try:
        return max(lo, min(hi, int(wert)))
    except (TypeError, ValueError):
        return lo


def neue_maschine(name, profil="modern", iso="", kerne=None, ram=None, platte=None, gibeon=False):
    p = PROFILE.get(profil) or PROFILE["modern"]
    name = re.sub(r"\s+", " ", str(name or "")).strip()[:60] or tr("Neuer PC")
    vid = uuid.uuid4().hex[:10]
    ordner = daten() / vid
    ordner.mkdir(parents=True)
    vm = {"id": vid, "name": name, "profil": profil if profil in PROFILE else "modern",
          "kerne": _grenze("kerne", kerne or p["kerne"]), "ram": _grenze("ram", ram or p["ram"]),
          "platte": _grenze("platte", platte or p["platte"]), "iso": str(iso or ""), "gibeon_iso": bool(gibeon),
          "erstellt": int(time.time()), "gestartet": 0}
    speichere(vm)
    return vm


def speichere(vm):
    pfad = daten() / vm["id"] / "vm.json"
    tmp = pfad.with_suffix(".tmp")
    tmp.write_text(json.dumps(vm, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(pfad)


def lade(vid):
    try:
        vm = json.loads((daten() / vid / "vm.json").read_text(encoding="utf-8"))
        return vm if isinstance(vm, dict) and vm.get("id") == vid else None
    except (OSError, ValueError):
        return None


def alle():
    out = []
    for d in sorted(daten().iterdir()):
        vm = lade(d.name) if d.is_dir() else None
        if vm:
            out.append(vm)
    return sorted(out, key=lambda v: v.get("erstellt", 0))


def loesche(vid):
    ordner = daten() / vid
    if ordner.is_dir() and re.fullmatch(r"[0-9a-f]{10}", vid):
        shutil.rmtree(ordner)


def plattengroesse(vm):
    """Wie viel die virtuelle Festplatte wirklich belegt (Bytes)."""
    try:
        return (daten() / vm["id"] / "festplatte.qcow2").stat().st_blocks * 512
    except OSError:
        return 0


# ---- Start --------------------------------------------------------------------------------------------
def vorbereiten(vm):
    """Festplatte und UEFI-Einstellungen anlegen (beim ersten Start). Gibt Fehlertext oder "" zurück."""
    ordner = daten() / vm["id"]
    platte = ordner / "festplatte.qcow2"
    if not platte.exists():
        r = subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(platte), f"{vm['platte']}G"],
                           capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            return tr("Festplatte ließ sich nicht anlegen: {v0}", v0=r.stderr.strip()[-200:])
    p = PROFILE[vm["profil"]]
    if p["firmware"] != "bios":
        fw = ovmf(p["firmware"]) or ovmf("uefi")
        if not fw:
            return tr("UEFI-Firmware (OVMF) fehlt – bitte Gibeon OS aktualisieren.")
        ziel = ordner / ("uefi-vars" + Path(fw[1]).suffix)
        if not ziel.exists():
            shutil.copyfile(fw[1], ziel)
            os.chmod(ziel, 0o644)
    return ""


def tpm_starten(vm):
    """swtpm für Windows 11: Socket-Pfad oder None."""
    if not PROFILE[vm["profil"]].get("tpm") or not shutil.which("swtpm"):
        return None
    ordner = daten() / vm["id"] / "tpm"
    ordner.mkdir(exist_ok=True)
    sock = laufzeit() / f"{vm['id']}-tpm.sock"
    if sock.exists():
        sock.unlink()
    subprocess.Popen(["swtpm", "socket", "--tpm2", "--tpmstate", f"dir={ordner}",
                      "--ctrl", f"type=unixio,path={sock}", "--terminate"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(50):
        if sock.exists():
            return sock
        time.sleep(0.05)
    return None


def qmp_pfad(vm):
    return laufzeit() / f"{vm['id']}.qmp"


def befehl(vm, tpm_sock=None, mit_iso=True, kvm=None, ohne_gl=False):
    """Kommandozeile für QEMU. ohne_gl: 3D-Grafik aus (falls OpenGL im Fenster nicht klappt)."""
    p = PROFILE[vm["profil"]]
    ordner = daten() / vm["id"]
    kvm = kvm_da() if kvm is None else kvm
    args = [qemu(), "-name", f"{vm['name']},process=gibeon-vm-{vm['id']}",
            "-machine", f"{p['maschine']},accel={'kvm' if kvm else 'tcg'}",
            "-cpu", "host" if kvm else "max", "-smp", str(vm["kerne"]), "-m", str(vm["ram"]),
            "-qmp", f"unix:{qmp_pfad(vm)},server=on,wait=off",
            "-device", "qemu-xhci", "-device", "usb-tablet",          # Maus ohne „Einfangen“
            "-audiodev", "pipewire,id=ton", "-device", "intel-hda", "-device", "hda-duplex,audiodev=ton",
            "-netdev", "user,id=netz", "-device", f"{p['netz']},netdev=netz"]
    if p["firmware"] != "bios":
        fw = ovmf(p["firmware"]) or ovmf("uefi")
        if fw:
            fmt = "qcow2" if fw[0].endswith(".qcow2") else "raw"
            vars_ = ordner / ("uefi-vars" + Path(fw[1]).suffix)
            args += ["-drive", f"if=pflash,format={fmt},unit=0,readonly=on,file={fw[0]}",
                     "-drive", f"if=pflash,format={fmt},unit=1,file={vars_}"]
        if p["firmware"] == "uefi-secure":
            args += ["-global", "driver=cfi.pflash01,property=secure,value=on"]
            args[args.index("-machine") + 1] += ",smm=on"
    platte = ordner / "festplatte.qcow2"
    if p["platte_bus"] == "virtio":
        args += ["-drive", f"file={platte},if=virtio,format=qcow2,discard=unmap,cache=writeback"]
    else:
        args += ["-drive", f"file={platte},if=none,id=platte,format=qcow2,discard=unmap,cache=writeback",
                 "-device", "ahci,id=ahci", "-device", "ide-hd,drive=platte,bus=ahci.0"]
    iso = (str(gibeon_iso()) if vm.get("gibeon_iso") else vm.get("iso") or "")
    if mit_iso and iso and os.path.exists(iso):
        args += ["-drive", f"file={iso},media=cdrom,readonly=on,if=none,id=cd",
                 "-device", "ide-cd,drive=cd" + (",bus=ahci.1" if p["platte_bus"] != "virtio" else ""),
                 "-boot", "order=dc,menu=on"]
    else:
        args += ["-boot", "order=c,menu=on"]
    g = p["grafik"]
    if g == "virtio-gl" and ohne_gl:
        g = "virtio"
    if g == "virtio-gl":
        args += ["-device", "virtio-vga-gl", "-display", "gtk,gl=on,zoom-to-fit=on,show-menubar=on"]
    elif g == "virtio":
        w, h = p.get("aufloesung", (1920, 1080))
        args += ["-device", f"virtio-vga,xres={w},yres={h}", "-display", "gtk,zoom-to-fit=on,show-menubar=on"]
    else:
        args += ["-device", "VGA", "-display", "gtk,zoom-to-fit=on,show-menubar=on"]
    if tpm_sock:
        args += ["-chardev", f"socket,id=tpmchr,path={tpm_sock}", "-tpmdev", "emulator,id=tpm0,chardev=tpmchr",
                 "-device", "tpm-tis,tpmdev=tpm0"]
    return args


# ---- Steuerung über QMP --------------------------------------------------------------------------------
def qmp(vm, kommando, timeout=3.0):
    """Ein QMP-Kommando an eine laufende Maschine (z. B. system_powerdown). True bei Erfolg."""
    pfad = qmp_pfad(vm)
    if not pfad.exists():
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect(str(pfad))
            datei = s.makefile("rwb")
            datei.readline()                                   # Begrüßung
            for cmd in ({"execute": "qmp_capabilities"}, {"execute": kommando}):
                datei.write((json.dumps(cmd) + "\n").encode())
                datei.flush()
                while True:
                    zeile = json.loads(datei.readline() or b"{}")
                    if "return" in zeile or "error" in zeile:
                        break
                if "error" in zeile:
                    return False
            return True
    except (OSError, ValueError):
        return False
