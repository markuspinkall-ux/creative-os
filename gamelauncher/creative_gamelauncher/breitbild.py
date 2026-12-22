"""Breitbild über mehrere Monitore (wie NVIDIA Surround / AMD Eyefinity) – im Game Hub einschaltbar.

So läuft es:
- Steam startet jedes Spiel über die Startoption „gibeon-spiel %command%“ (setzt der Game Hub,
  solange Steam nicht läuft – Steam überschreibt seine Einstellungen sonst beim Beenden).
- /usr/bin/gibeon-spiel ruft starte() auf: Ist Breitbild aus, läuft das Spiel ganz normal.
  Ist es an, startet das Spiel in Gamescope mit der Gesamtauflösung aller gewählten Monitore
  (z. B. 5760 × 1080). Eine KWin-Fensterregel legt das Gamescope-Fenster ohne Rahmen genau
  über diese Monitore. Das Spiel sieht damit einen einzigen, sehr breiten Bildschirm.
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "creative-os" / "breitbild.json"
WRAPPER = "gibeon-spiel"
REGEL = "gibeon-breitbild"          # Gruppe in kwinrulesrc
ROTATIONEN = {1: "normal", 2: "left", 4: "inverted", 8: "right"}


# ---- Einstellungen ------------------------------------------------------------------------------
def lesen():
    try:
        d = json.loads(CONFIG.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def speichern(**aenderungen):
    d = {**lesen(), **aenderungen}
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=2), encoding="utf-8")
    tmp.replace(CONFIG)
    return d


def ist_an(cfg=None):
    return bool((cfg if cfg is not None else lesen()).get("an", False))


# ---- Monitore -----------------------------------------------------------------------------------
def monitore_aus_json(data):
    """kscreen-doctor -j → eingeschaltete Monitore mit Position und logischer Größe, links nach rechts."""
    aus = []
    for o in (data or {}).get("outputs", []):
        if not o.get("connected", True) or not o.get("enabled", True):
            continue
        cur = str(o.get("currentModeId", ""))
        modus = None
        for m in o.get("modes", []):
            if str(m.get("id")) == cur:
                modus = m
        if modus is None:
            continue
        size = modus.get("size") or {}
        w, h = int(size.get("width", 0)), int(size.get("height", 0))
        if not w or not h:
            continue
        if ROTATIONEN.get(int(o.get("rotation", 1) or 1), "normal") in ("left", "right"):
            w, h = h, w
        scale = float(o.get("scale", 1.0) or 1.0)
        pos = o.get("pos") or {}
        aus.append({
            "name": str(o.get("name", "?")),
            "x": int(pos.get("x", 0)), "y": int(pos.get("y", 0)),
            "w": round(w / scale), "h": round(h / scale),
            "pw": w, "ph": h, "scale": scale,
            "hz": round(float(modus.get("refreshRate", 60) or 60)),
        })
    aus.sort(key=lambda m: (m["x"], m["y"]))
    return aus


def monitore():
    if not shutil.which("kscreen-doctor"):
        return []
    try:
        out = subprocess.run(["kscreen-doctor", "-j"], capture_output=True, text=True, timeout=8)
        return monitore_aus_json(json.loads(out.stdout or "{}"))
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def gewaehlt(alle, cfg=None):
    """Die Monitore fürs Breitbild: die gewählten – oder, wenn nichts gewählt ist, alle."""
    namen = (cfg if cfg is not None else lesen()).get("monitore") or []
    auswahl = [m for m in alle if m["name"] in namen]
    return auswahl if len(auswahl) >= 2 else list(alle)


def flaeche(auswahl):
    """Gesamtfläche: x, y, Breite, Höhe (logisch, fürs Fenster), Render-Breite/-Höhe (Pixel), Hz,
    und Hinweise, wenn die Monitore nicht sauber nebeneinander stehen."""
    if not auswahl:
        return None
    x0 = min(m["x"] for m in auswahl)
    y0 = min(m["y"] for m in auswahl)
    x1 = max(m["x"] + m["w"] for m in auswahl)
    y1 = max(m["y"] + m["h"] for m in auswahl)
    scale = max(m["scale"] for m in auswahl)
    hinweise = []
    if len({m["h"] for m in auswahl}) > 1 or len({m["y"] for m in auswahl}) > 1:
        hinweise.append("ungleich")
    breite_summe = sum(m["w"] for m in auswahl)
    if breite_summe != x1 - x0:
        hinweise.append("luecke")
    if len({m["hz"] for m in auswahl}) > 1:
        hinweise.append("hz")
    return {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0,
            "rw": round((x1 - x0) * scale), "rh": round((y1 - y0) * scale),
            "hz": min(m["hz"] for m in auswahl), "hinweise": hinweise}


# ---- KWin-Fensterregel für das Gamescope-Fenster -------------------------------------------------
def regel_werte(f):
    return {
        "Description": "Gibeon OS: Breitbild über mehrere Monitore",
        "wmclass": "gamescope", "wmclassmatch": "1", "wmclasscomplete": "false",
        "position": f"{f['x']},{f['y']}", "positionrule": "2",
        "size": f"{f['w']},{f['h']}", "sizerule": "2",
        "noborder": "true", "noborderrule": "2",
        "above": "true", "aboverule": "2",
        "skiptaskbar": "false",
        "fullscreen": "false", "fullscreenrule": "2",
    }


def regel_setzen(f):
    """Regel in ~/.config/kwinrulesrc schreiben (eigene Gruppe, andere Regeln bleiben) und KWin neu laden."""
    if not shutil.which("kwriteconfig6"):
        return False
    try:
        for k, v in regel_werte(f).items():
            subprocess.run(["kwriteconfig6", "--file", "kwinrulesrc", "--group", REGEL, "--key", k, v],
                           capture_output=True, timeout=5)
        liste = subprocess.run(["kreadconfig6", "--file", "kwinrulesrc", "--group", "General", "--key", "rules"],
                               capture_output=True, text=True, timeout=5).stdout.strip()
        regeln = [r for r in liste.split(",") if r]
        if REGEL not in regeln:
            regeln.append(REGEL)
            subprocess.run(["kwriteconfig6", "--file", "kwinrulesrc", "--group", "General", "--key", "rules",
                            ",".join(regeln)], capture_output=True, timeout=5)
            subprocess.run(["kwriteconfig6", "--file", "kwinrulesrc", "--group", "General", "--key", "count",
                            str(len(regeln))], capture_output=True, timeout=5)
        for q in ("qdbus6", "qdbus"):
            if shutil.which(q):
                subprocess.run([q, "org.kde.KWin", "/KWin", "reconfigure"], capture_output=True, timeout=5)
                break
    except (OSError, subprocess.SubprocessError):
        return False
    return True


# ---- Start eines Spiels (/usr/bin/gibeon-spiel) --------------------------------------------------
def befehl(spiel, f):
    """Gamescope-Aufruf: Fenster so groß wie alle Monitore zusammen, Maus bleibt im Spiel."""
    return ["gamescope",
            "-W", str(f["w"]), "-H", str(f["h"]),         # Fenstergröße (logisch)
            "-w", str(f["rw"]), "-h", str(f["rh"]),       # Auflösung, die das Spiel sieht
            "-r", str(f["hz"]),
            "-b",                                          # ohne Rahmen
            "--force-grab-cursor",
            "--"] + list(spiel)


def plan(spiel, cfg=None, alle=None, gamescope=True):
    """Was soll gestartet werden? → (Befehl, Fläche oder None). Ohne Breitbild: das Spiel selbst."""
    cfg = lesen() if cfg is None else cfg
    if not spiel or not ist_an(cfg) or not gamescope:
        return list(spiel), None
    alle = monitore() if alle is None else alle
    auswahl = gewaehlt(alle, cfg)
    if len(auswahl) < 2:
        return list(spiel), None
    f = flaeche(auswahl)
    return befehl(spiel, f), f


def starte(spiel):
    """Einstieg für /usr/bin/gibeon-spiel: ersetzt diesen Prozess durch Spiel bzw. Gamescope + Spiel."""
    if not spiel:
        return 2
    try:
        cmd, f = plan(spiel, gamescope=bool(shutil.which("gamescope")))
        if f:
            regel_setzen(f)
    except Exception:          # Breitbild darf nie ein Spiel am Starten hindern
        cmd = list(spiel)
    os.execvp(cmd[0], cmd)
