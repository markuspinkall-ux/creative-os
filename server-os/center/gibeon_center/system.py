"""System: Auslastung, Gerät, Netzwerk, Updates, Sicherheit, Protokolle."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
import json
import os
import re
import threading
import time

from .util import AUFTRAEGE, SHARE, STATE, Fehler, lese_json, run, schreibe_json

REGISTRY = os.environ.get("GIBEON_REGISTRY", "ghcr.io/markuspinkall-ux/gibeon-server")
KANAELE = {"test": "testing", "stabil": "stable"}

_cpu = {"wert": 0.0}


def _cpu_messen():
    def lese():
        with open("/proc/stat", encoding="ascii") as f:
            teile = [int(x) for x in f.readline().split()[1:]]
        leerlauf = teile[3] + (teile[4] if len(teile) > 4 else 0)
        return leerlauf, sum(teile)
    try:
        alt = lese()
    except OSError:
        return
    while True:
        time.sleep(2)
        try:
            neu = lese()
        except OSError:
            return
        d_ges = neu[1] - alt[1]
        if d_ges > 0:
            _cpu["wert"] = round(100 * (1 - (neu[0] - alt[0]) / d_ges), 1)
        alt = neu


threading.Thread(target=_cpu_messen, daemon=True).start()


def _meminfo():
    werte = {}
    try:
        with open("/proc/meminfo", encoding="ascii") as f:
            for z in f:
                k, v = z.split(":", 1)
                werte[k] = int(v.split()[0]) * 1024
    except OSError:
        pass
    return werte


def auslastung():
    mem = _meminfo()
    gesamt = mem.get("MemTotal", 0)
    frei = mem.get("MemAvailable", 0)
    try:
        st = os.statvfs("/var")
        platz_ges = st.f_blocks * st.f_frsize
        platz_frei = st.f_bavail * st.f_frsize
    except OSError:
        platz_ges = platz_frei = 0
    try:
        with open("/proc/uptime", encoding="ascii") as f:
            laufzeit = int(float(f.read().split()[0]))
    except OSError:
        laufzeit = 0
    try:
        last = os.getloadavg()[0]
    except OSError:
        last = 0
    return {"cpu": _cpu["wert"], "last": round(last, 2), "ram_gesamt": gesamt, "ram_belegt": gesamt - frei,
            "platz_gesamt": platz_ges, "platz_belegt": platz_ges - platz_frei, "laufzeit": laufzeit}


DIENSTE = [("caddy", tr("Webserver")), ("mariadb", tr("Datenbank")), ("php-fpm", "PHP"), ("postgresql", tr("Datenbank")),
           ("valkey", tr("Zwischenspeicher")), ("sshd", tr("Fernzugang")), ("firewalld", "Firewall")]


def dienste():
    ergebnis = []
    for name, art in DIENSTE:
        rc, out = run(["systemctl", "show", name, "-p", "LoadState,ActiveState,UnitFileState"], timeout=10)
        werte = dict(z.split("=", 1) for z in out.splitlines() if "=" in z)
        if werte.get("LoadState") != "loaded":
            continue
        ergebnis.append({"name": name, "art": art, "aktiv": werte.get("ActiveState") == "active",
                         "zustand": werte.get("ActiveState", "")})
    return ergebnis


def os_release():
    werte = {}
    try:
        with open("/usr/lib/os-release", encoding="utf-8") as f:
            for z in f:
                if "=" in z:
                    k, v = z.rstrip("\n").split("=", 1)
                    werte[k] = v.strip('"')
    except OSError:
        pass
    return werte


def _lies(pfad):
    try:
        with open(pfad, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def geraet():
    cpu = ""
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for z in f:
                if z.startswith("model name"):
                    cpu = re.sub(r"\s+", " ", z.split(":", 1)[1]).strip()
                    break
    except OSError:
        pass
    _, out = run(["lsblk", "-J", "-d", "-o", "NAME,SIZE,MODEL,ROTA,TYPE"], timeout=10)
    try:
        platten = [p for p in json.loads(out).get("blockdevices", []) if p.get("type") == "disk"]
    except (json.JSONDecodeError, AttributeError):
        platten = []
    _, ips = run(["ip", "-j", "-4", "addr", "show", "scope", "global"], timeout=10)
    adressen = []
    try:
        for dev in json.loads(ips):
            for a in dev.get("addr_info", []):
                adressen.append({"geraet": dev.get("ifname"), "adresse": a.get("local")})
    except json.JSONDecodeError:
        pass
    _, host = run(["hostname"], timeout=5)
    rel = os_release()
    return {
        "modell": " ".join(x for x in (_lies("/sys/class/dmi/id/sys_vendor"), _lies("/sys/class/dmi/id/product_name")) if x),
        "prozessor": cpu, "ram": _meminfo().get("MemTotal", 0),
        "platten": [{"name": p.get("name"), "groesse": p.get("size"), "modell": (p.get("model") or "").strip(),
                     "ssd": str(p.get("rota")) in ("0", "False", "false")} for p in platten],
        "hostname": host.strip(), "adressen": adressen,
        "system": rel.get("PRETTY_NAME", tr("Gibeon OS Server")), "version": rel.get("VERSION", ""),
    }


def setze_hostname(name):
    if not re.match(r"^[a-z0-9][a-z0-9-]{0,62}$", name or ""):
        raise Fehler(tr("Name: nur Kleinbuchstaben, Ziffern und Bindestriche."))
    run(["hostnamectl", "set-hostname", name], check=True)


# --- Updates ---------------------------------------------------------------

def update_stand():
    _, out = run(["rpm-ostree", "status", "--json"], timeout=30)
    try:
        daten = json.loads(out)
    except json.JSONDecodeError:
        daten = {"deployments": []}
    gebootet = next((d for d in daten.get("deployments", []) if d.get("booted")), {})
    vorgemerkt = next((d for d in daten.get("deployments", []) if d.get("staged")), None)
    herkunft = gebootet.get("container-image-reference", "")
    kanal = "test" if herkunft.endswith(":testing") else "stabil"
    return {
        "kanal": kanal, "herkunft": herkunft,
        "version": gebootet.get("version", ""),
        "zusatzpakete": gebootet.get("requested-packages", []),
        "neustart_noetig": bool(vorgemerkt),
        "auto_neustart": einstellungen()["auto_neustart"],
        "standby_aus": standby_aus(),
        "laufend": [j for j in AUFTRAEGE.laufende() if j["titel"].startswith(("Update", "Kanal"))],
    }


def update_pruefen():
    def pruefen(log):
        # rpm-ostree statt bootc: bootc verweigert die Prüfung, sobald Erweiterungen aus dem Shop
        # dazugelegt sind („local rpm-ostree modifications“). rpm-ostree meldet 77 = kein Update.
        rc, out = run(["rpm-ostree", "upgrade", "--check"], timeout=300)
        log(out)
        if rc == 77 or re.search(r"No updates? available|No changes", out, re.I):
            log("\nGibeon OS Server ist auf dem neuesten Stand.\n")
        elif rc == 0:
            log("\nEin Update ist verfügbar – „Update installieren“ lädt es.\n")
        else:
            raise Fehler(tr("Die Prüfung hat nicht geklappt."))
    return AUFTRAEGE.starte(tr("Update prüfen"), [pruefen], paket=True)


def update_installieren():
    def fertig(log):
        log("\nUpdate geladen. Es wird beim nächsten Neustart aktiv.\n")
    return AUFTRAEGE.starte(tr("Update installieren"), [["rpm-ostree", "upgrade"], fertig], paket=True)


def kanal_wechseln(kanal):
    if kanal not in KANAELE:
        raise Fehler(tr("Unbekannter Kanal."))
    ziel = f"ostree-unverified-registry:{REGISTRY}:{KANAELE[kanal]}"

    def fertig(log):
        log(f"\nKanal „{'Testkanal' if kanal == 'test' else 'Stabil'}“ geladen. Aktiv nach dem Neustart.\n")
    return AUFTRAEGE.starte(tr("Kanal wechseln"), [["rpm-ostree", "rebase", ziel], fertig], paket=True)


EINSTELLUNGEN = os.path.join(STATE, "einstellungen.json")


def einstellungen():
    werte = {"auto_neustart": True}
    werte.update(lese_json(EINSTELLUNGEN, {}))
    return werte


def setze_auto_neustart(an):
    werte = einstellungen()
    werte["auto_neustart"] = bool(an)
    schreibe_json(EINSTELLUNGEN, werte, 0o644)


def standby_aus():
    """Server laufen durch: ist der Standby wirklich gesperrt?"""
    _, out = run(["systemctl", "is-enabled", "suspend.target"], timeout=10)
    return out.strip() == "masked"


def neuerungen():
    return lese_json(os.path.join(SHARE, "neuerungen.json"), [])


# --- Sicherheit --------------------------------------------------------------

def sicherheit():
    _, ssh = run(["systemctl", "is-enabled", "sshd"], timeout=10)
    _, fw = run(["firewall-cmd", "--state"], timeout=10)
    _, offen = run(["firewall-cmd", "--list-services"], timeout=10)
    _, ports = run(["firewall-cmd", "--list-ports"], timeout=10)
    return {"ssh": ssh.strip() == "enabled", "firewall": fw.strip() == "running",
            "offen": offen.split() + ports.split()}


def setze_ssh(an):
    run(["systemctl", "enable" if an else "disable", "--now", "sshd"], check=True)


def oeffne_port(port, an):
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise Fehler(tr("Ungültiger Port."))
    aktion = "--add-port" if an else "--remove-port"
    run(["firewall-cmd", "--permanent", f"{aktion}={port}/tcp"], check=True)
    run(["firewall-cmd", "--reload"], check=True)


# --- Werkzeuge ----------------------------------------------------------------

def protokoll(einheit=""):
    befehl = ["journalctl", "-n", "300", "--no-pager", "-o", "short-iso"]
    if einheit:
        if not re.match(r"^[A-Za-z0-9@._-]+$", einheit):
            raise Fehler(tr("Ungültiger Dienstname."))
        befehl += ["-u", einheit]
    _, out = run(befehl, timeout=30)
    return out


def befehl(text):
    """Einzelner Befehl wie im Terminal (als Administrator, höchstens 2 Minuten)."""
    if not isinstance(text, str) or not text.strip():
        raise Fehler(tr("Bitte einen Befehl eingeben."))
    rc, out = run(["/bin/bash", "-lc", text], timeout=120)
    return {"rueckgabe": rc, "ausgabe": out[-100000:]}


def energie(aktion):
    if aktion not in ("reboot", "poweroff"):
        raise Fehler(tr("Unbekannte Aktion."))

    def spaeter():
        time.sleep(2)
        run(["systemctl", aktion], timeout=30)
    threading.Thread(target=spaeter, daemon=True).start()
