"""Grafikspeicher für die KI-Apps von Gibeon OS (Bildgenerator, 3D Studio, Musik, Liedstudio,
Stimmenklon).

Jede KI-Arbeit läuft als eigener Container und gibt den Grafikspeicher frei, sobald sie fertig ist.
Hängen gebliebene Container (App abgestürzt oder während der Arbeit geschlossen) hielten den Speicher
aber fest – deshalb:

  * run_args(app)        Kennzeichen für „podman run“, damit Gibeon seine KI-Container wiederfindet
  * stop(app)            eigene Container sicher beenden (beim Abbrechen und Schließen der App)
  * make_room(w, app, mb) vor dem Start: genug frei? Sonst andere Gibeon-KI-Arbeiten beenden
                         (mit Rückfrage) und zeigen, welche anderen Programme Speicher belegen.

Ohne NVIDIA-Karte bzw. ohne nvidia-smi tut make_room nichts.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import shutil
import subprocess
import time

LABEL = "gibeon.gpu"
NAMES = {
    "bildgenerator": "KI-Bildgenerator",
    "3d": "3D Studio",
    "musik": "KI-Musikstudio",
    "lieder": "KI-Musikstudio",
    "stimmen": "Stimmenklon",
}
# Grob benötigter Grafikspeicher (MB) je App – mit Luft für Spitzen
NEED_MB = {"bildgenerator": 9000, "3d": 8000, "musik": 8000, "lieder": 8500, "stimmen": 5000}


def _run(cmd, timeout=10):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return out.stdout if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def run_args(app):
    """Zusätzliche Argumente für „podman run“."""
    return ["--label", f"{LABEL}={app}"]


def containers(app=None):
    """Laufende Gibeon-KI-Container: Liste von (id, app)."""
    if not shutil.which("podman"):
        return []
    flt = f"label={LABEL}={app}" if app else f"label={LABEL}"
    out = _run(["podman", "ps", "--no-trunc", "--filter", flt,
                "--format", "{{.ID}} {{index .Labels \"" + LABEL + "\"}}"])
    result = []
    for line in out.splitlines():
        parts = line.split()
        if parts:
            result.append((parts[0], parts[1] if len(parts) > 1 else ""))
    return result


def stop(app=None, exclude=None):
    """Container der App (oder alle Gibeon-KI-Container) beenden. Gibt die beendeten Apps zurück."""
    found = [(cid, a) for cid, a in containers(app) if a != exclude]
    if found:
        _run(["podman", "rm", "-f", "-t", "3", *[cid for cid, _a in found]], timeout=30)
    return [a for _cid, a in found]


def usage():
    """{"total", "used", "free"} in MB der ersten NVIDIA-Karte – oder None."""
    if not shutil.which("nvidia-smi"):
        return None
    out = _run(["nvidia-smi", "--query-gpu=memory.total,memory.used,memory.free",
                "--format=csv,noheader,nounits"])
    try:
        total, used, free = (int(x.strip()) for x in out.splitlines()[0].split(","))
    except (IndexError, ValueError):
        return None
    return {"total": total, "used": used, "free": free}


def processes():
    """Programme, die Grafikspeicher belegen: Liste von (Name, MB), größte zuerst."""
    out = _run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory",
                "--format=csv,noheader,nounits"])
    result = []
    for line in out.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 3:
            name = parts[1].rsplit("/", 1)[-1] or parts[0]
            try:
                result.append((name, int(parts[2])))
            except ValueError:
                continue
    return sorted(result, key=lambda x: -x[1])


def wait_free(need_mb, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        u = usage()
        if not u or u["free"] >= need_mb:
            return True
        time.sleep(0.5)
    return False


def make_room(parent, app, need_mb=None):
    """Vor dem Start einer KI-Arbeit aufrufen. True = starten, False = abbrechen."""
    need = need_mb or NEED_MB.get(app, 8000)
    u = usage()
    if not u:
        return True
    need = min(need, u["total"] - 600)                 # auf kleinen Karten nicht unmöglich machen
    stop(app)                                          # eigene Reste (z. B. nach Absturz) immer weg
    u = usage() or u
    if u["free"] >= need:
        return True
    from PySide6.QtWidgets import QApplication, QMessageBox
    try:
        from creative_dialogs import QMessageBox  # noqa: F811 – Graphit-Rückfrage, falls vorhanden
    except ImportError:
        pass
    others = [a for _cid, a in containers() if a != app]
    procs = [f"{n} ({mb / 1024:.1f} GB)" for n, mb in processes()][:6]
    free_gb, need_gb = u["free"] / 1024, need / 1024
    if others:
        names = ", ".join(sorted({NAMES.get(a, a) for a in others}))
        answer = QMessageBox.question(
            parent, tr("Grafikspeicher belegt"),
            f"Frei sind nur {free_gb:.1f} GB, gebraucht werden etwa {need_gb:.0f} GB.\n\n"
            f"Noch aktiv: {names}. Diese KI-Arbeit beenden und den Speicher freigeben?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return False
        stop(exclude=app)
        QApplication.setOverrideCursor(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.CursorShape.WaitCursor)
        try:
            ok = wait_free(need)
        finally:
            QApplication.restoreOverrideCursor()
        if ok:
            return True
        u = usage() or u
        procs = [f"{n} ({mb / 1024:.1f} GB)" for n, mb in processes()][:6]
        free_gb = u["free"] / 1024
    text = (tr("Frei sind nur {free_gb:.1f} GB Grafikspeicher, gebraucht werden etwa {need_gb:.0f} GB.\n\n", free_gb=free_gb, need_gb=need_gb)
            + (tr("Belegt durch: ") + ", ".join(procs) + "\n\n" if procs else "")
            + tr("Schließ Spiele, Videoschnitt, OBS oder Browser mit vielen Videos und versuch es dann noch einmal. Trotzdem starten?"))
    return QMessageBox.question(parent, "Grafikspeicher knapp", text) == QMessageBox.StandardButton.Yes


if __name__ == "__main__":
    import json
    import sys
    if "--aufraeumen" in sys.argv:                     # alle hängengebliebenen KI-Container beenden
        print("Beendet:", ", ".join(NAMES.get(a, a) for a in stop()) or "nichts")
    else:
        print(json.dumps({"speicher": usage(), "gibeon": containers(), "programme": processes()},
                         ensure_ascii=False, indent=2))
