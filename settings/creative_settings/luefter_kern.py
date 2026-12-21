"""Lüftersteuerung – gemeinsamer Kern für die Systemsteuerung (Seite „Lüfter“) und den Dienst
gibeon-luefter (läuft als root und stellt die Lüfter wirklich ein). Ohne Qt.

Einstellungen: /etc/gibeon/luefter.json (schreibt nur /usr/libexec/gibeon-luefter-helper über pkexec)
  {"grafikkarte": {"modus": "auto|leise|ausgewogen|leistung|eigen", "kurve": [[°C, %], …]},
   "gehaeuse":    {"modus": …, "kurve": […], "quelle": "cpu|gpu|max"},
   "luefter":     {"<chip>/pwm<n>": {"name": "Front", "gesteuert": true}}}
Zustand:       /run/gibeon-luefter/status.json (schreibt der Dienst alle 2 Sekunden, für alle lesbar)

Gehäuselüfter laufen über die Lüfter-Anschlüsse des Mainboards (Linux: /sys/class/hwmon, pwmN),
NVIDIA-Karten über NVML (libnvidia-ml), AMD-Karten über ihr hwmon (amdgpu, pwm1).
„auto“ heißt: Mainboard-BIOS bzw. Grafikkarte regeln selbst – so wie ohne Gibeon OS.
Sicherheit: Wird es zu heiß, laufen alle gesteuerten Lüfter mit voller Kraft – egal welche Kurve.
"""
import json
import os
import re
import time
from pathlib import Path

KONFIG = Path(os.environ.get("CREATIVE_LUEFTER_KONFIG", "/etc/gibeon/luefter.json"))
STATUS = Path(os.environ.get("CREATIVE_LUEFTER_STATUS", "/run/gibeon-luefter/status.json"))
HWMON = Path(os.environ.get("CREATIVE_LUEFTER_HWMON", "/sys/class/hwmon"))

MODI = ("auto", "leise", "ausgewogen", "leistung", "eigen")
QUELLEN = ("cpu", "gpu", "max")

# Fertige Kurven: (Temperatur °C, Lüfter %). Dazwischen wird gerade verbunden.
PROFILE = {
    "grafikkarte": {
        "leise":      [[40, 30], [55, 35], [65, 45], [75, 65], [83, 100]],
        "ausgewogen": [[40, 30], [55, 42], [65, 55], [75, 75], [82, 100]],
        "leistung":   [[40, 40], [55, 55], [65, 70], [72, 90], [78, 100]],
    },
    "gehaeuse": {
        "leise":      [[30, 25], [50, 30], [65, 45], [75, 70], [85, 100]],
        "ausgewogen": [[30, 30], [50, 40], [65, 60], [75, 80], [85, 100]],
        "leistung":   [[30, 45], [50, 60], [65, 80], [72, 100], [85, 100]],
    },
}

# Notbremse: ab hier volle Kraft für alles, was wir steuern
NOT_GPU = 85
NOT_CPU = 90
# Ab dieser Temperatur dürfen Gehäuselüfter nicht mehr stehen
STOPP_BIS = 50
GPU_MIN = 30          # NVIDIA lässt den Lüfter meist erst ab ~30 % laufen (NVML meldet den genauen Wert)

STANDARD = {
    "grafikkarte": {"modus": "auto", "kurve": PROFILE["grafikkarte"]["ausgewogen"]},
    "gehaeuse": {"modus": "auto", "kurve": PROFILE["gehaeuse"]["ausgewogen"], "quelle": "max"},
    "luefter": {},
}


class KonfigFehler(ValueError):
    pass


# Game-Hub-Turbo: Läuft ein Spiel, legt die Shell $XDG_RUNTIME_DIR/gibeon-turbo an und hält sie frisch.
# Dann gilt „Leistung“ statt „Leise“/„Ausgewogen“; „Automatisch“ und eigene Kurven bleiben, wie sie sind.
TURBO_LAUFZEIT = 20       # Sekunden: ältere Dateien (abgestürzte Sitzung) zählen nicht
RUN_USER = Path(os.environ.get("CREATIVE_LUEFTER_RUN_USER", "/run/user"))


def spiel_laeuft(run_user=None, jetzt=None):
    jetzt = jetzt or time.time()
    for f in (run_user or RUN_USER).glob("*/gibeon-turbo"):
        try:
            if jetzt - f.stat().st_mtime < TURBO_LAUFZEIT:
                return True
        except OSError:
            continue
    return False


def spiel_modus(modus):
    return "leistung" if modus in ("leise", "ausgewogen") else modus


def kurve_fuer(gruppe, modus, eigene):
    """Die Kurve, die für einen Modus gilt (bei „eigen“ die eigene, bei „auto“ None)."""
    if modus == "auto":
        return None
    if modus == "eigen":
        return eigene
    return PROFILE[gruppe][modus]


def kurve_wert(punkte, temp):
    """Lüfter-% für eine Temperatur: zwischen den Punkten gerade verbunden, außerhalb wie der Randpunkt."""
    if not punkte or temp is None:
        return None
    pts = sorted((float(t), float(p)) for t, p in punkte)
    if temp <= pts[0][0]:
        return pts[0][1]
    for (t1, p1), (t2, p2) in zip(pts, pts[1:]):
        if temp <= t2:
            return p1 + (p2 - p1) * (temp - t1) / (t2 - t1) if t2 > t1 else p2
    return pts[-1][1]


def _kurve_pruefen(k, wo):
    if not isinstance(k, list) or not 2 <= len(k) <= 8:
        raise KonfigFehler(f"{wo}: Die Kurve braucht 2 bis 8 Punkte.")
    out, vorher = [], None
    for punkt in k:
        if not (isinstance(punkt, (list, tuple)) and len(punkt) == 2):
            raise KonfigFehler(f"{wo}: Ungültiger Punkt.")
        t, p = punkt
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (t, p)):
            raise KonfigFehler(f"{wo}: Ungültiger Punkt.")
        if not (0 <= t <= 110 and 0 <= p <= 100):
            raise KonfigFehler(f"{wo}: Temperatur 0–110 °C, Lüfter 0–100 %.")
        if vorher is not None and t <= vorher:
            raise KonfigFehler(f"{wo}: Die Temperaturen müssen von links nach rechts steigen.")
        vorher = t
        out.append([round(float(t), 1), round(float(p), 1)])
    return out


def pruefen(daten):
    """Einstellungen prüfen und bereinigen – wirft KonfigFehler mit einer lesbaren Meldung."""
    if not isinstance(daten, dict):
        raise KonfigFehler("Ungültige Einstellungen.")
    out = {}
    for gruppe in ("grafikkarte", "gehaeuse"):
        g = daten.get(gruppe) or {}
        if not isinstance(g, dict):
            raise KonfigFehler("Ungültige Einstellungen.")
        modus = g.get("modus", "auto")
        if modus not in MODI:
            raise KonfigFehler(f"Unbekannter Modus „{modus}“.")
        kurve = g.get("kurve") or STANDARD[gruppe]["kurve"]
        neu = {"modus": modus, "kurve": _kurve_pruefen(kurve, gruppe)}
        if gruppe == "gehaeuse":
            quelle = g.get("quelle", "max")
            if quelle not in QUELLEN:
                raise KonfigFehler(f"Unbekannte Temperatur-Quelle „{quelle}“.")
            neu["quelle"] = quelle
        out[gruppe] = neu
    lu = daten.get("luefter") or {}
    if not isinstance(lu, dict) or len(lu) > 32:
        raise KonfigFehler("Ungültige Lüfterliste.")
    out["luefter"] = {}
    for lid, e in lu.items():
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,40}/pwm[0-9]{1,2}", str(lid)) or not isinstance(e, dict):
            raise KonfigFehler("Ungültiger Lüfter.")
        name = str(e.get("name", ""))[:40].strip()
        out["luefter"][lid] = {"name": name, "gesteuert": bool(e.get("gesteuert", True))}
    return out


def laden(pfad=None):
    try:
        return pruefen(json.loads(Path(pfad or KONFIG).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return json.loads(json.dumps(STANDARD))


def ziel_prozent(kurve, temp, notfall, stoppen_erlaubt=True, minimum=0):
    """Was ein gesteuerter Lüfter jetzt bekommen soll (oder None = nicht steuern)."""
    if notfall:
        return 100
    p = kurve_wert(kurve, temp)
    if p is None:
        return None
    if p < 1 and not (stoppen_erlaubt and temp is not None and temp < STOPP_BIS):
        p = 20
    if 0 < p < minimum:
        p = minimum
    return max(0, min(100, round(p)))


def glaetten(alt, ziel, hoch=20, runter=4):
    """Schnell hoch, langsam runter – damit die Lüfter nicht ständig auf- und abdrehen."""
    if alt is None or ziel is None:
        return ziel
    if ziel > alt:
        return min(ziel, alt + hoch)
    return max(ziel, alt - runter)


# ---- Lesen aus sysfs (geht ohne root) ------------------------------------------------------------
def _lies(p):
    try:
        return Path(p).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def _zahl(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


def hwmon_chips(root=None):
    """Alle hwmon-Bausteine: [{pfad, name}] – stabil nach Namen sortiert."""
    out = []
    for d in sorted(Path(root or HWMON).glob("hwmon*")):
        name = _lies(d / "name")
        if name:
            out.append({"pfad": d, "name": name})
    return out


def gehaeuse_luefter(root=None):
    """Steuerbare Lüfter-Anschlüsse des Mainboards (und Lüfter, die nur ihre Drehzahl melden).

    Ergebnis: [{id, chip, nr, label, rpm, pwm, steuerbar, pfad}] – ohne Grafikkarten-Lüfter.
    """
    out, gesehen = [], {}
    for c in hwmon_chips(root):
        if c["name"] in ("amdgpu", "nouveau", "radeon", "i915", "xe"):
            continue
        d = c["pfad"]
        nummern = set()
        for f in d.glob("pwm[0-9]*"):
            m = re.fullmatch(r"pwm(\d+)", f.name)
            if m:
                nummern.add(int(m.group(1)))
        for f in d.glob("fan[0-9]*_input"):
            m = re.fullmatch(r"fan(\d+)_input", f.name)
            if m:
                nummern.add(int(m.group(1)))
        if not nummern:
            continue
        chip = c["name"]
        gesehen[chip] = gesehen.get(chip, 0) + 1
        if gesehen[chip] > 1:
            chip = f"{chip}.{gesehen[chip]}"
        for n in sorted(nummern):
            rpm = _zahl(_lies(d / f"fan{n}_input"))
            pwm = _zahl(_lies(d / f"pwm{n}"))
            steuerbar = (d / f"pwm{n}").exists() and (d / f"pwm{n}_enable").exists()
            # Anschlüsse ohne Lüfter (0 U/min, nicht steuerbar) weglassen
            if not steuerbar and not rpm:
                continue
            out.append({"id": f"{chip}/pwm{n}", "chip": c["name"], "nr": n,
                        "label": _lies(d / f"fan{n}_label") or f"Lüfter {n}",
                        "rpm": rpm, "pwm": pwm, "steuerbar": steuerbar, "pfad": str(d)})
    return out


def amd_gpu_hwmon(root=None):
    for c in hwmon_chips(root):
        if c["name"] == "amdgpu" and (c["pfad"] / "pwm1_enable").exists():
            return c["pfad"]
    return None


def cpu_temp(root=None):
    """Prozessor-Temperatur in °C (Intel coretemp, AMD k10temp/zenpower, sonst Mainboard-Fühler)."""
    chips = hwmon_chips(root)
    for wunsch in ("coretemp", "k10temp", "zenpower", "cpu_thermal"):
        for c in chips:
            if c["name"] != wunsch:
                continue
            best = None
            for f in sorted(c["pfad"].glob("temp*_input")):
                label = _lies(f.with_name(f.name.replace("_input", "_label")))
                v = _zahl(_lies(f))
                if v is None:
                    continue
                if re.match(r"(Package id|Tctl|Tdie)", label):
                    return v / 1000
                best = max(best or 0, v)
            if best:
                return best / 1000
    for c in chips:   # Mainboard-Chip (nct67xx/it87): Fühler „CPUTIN“
        for f in c["pfad"].glob("temp*_label"):
            if _lies(f).upper() in ("CPUTIN", "CPU", "PECI AGENT 0"):
                v = _zahl(_lies(f.with_name(f.name.replace("_label", "_input"))))
                if v:
                    return v / 1000
    return None


def amd_gpu_temp(root=None):
    d = amd_gpu_hwmon(root)
    if d is None:
        return None
    for f in sorted(d.glob("temp*_input")):
        if _lies(f.with_name(f.name.replace("_input", "_label"))) == "edge":
            v = _zahl(_lies(f))
            return v / 1000 if v is not None else None
    v = _zahl(_lies(d / "temp1_input"))
    return v / 1000 if v is not None else None


def status_lesen(max_alter=8):
    """Zustand des Dienstes – None, wenn er nicht läuft (Datei fehlt oder ist zu alt)."""
    import time
    try:
        st = STATUS.stat()
        if not os.environ.get("CREATIVE_LUEFTER_STATUS") and time.time() - st.st_mtime > max_alter:
            return None
        return json.loads(STATUS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
