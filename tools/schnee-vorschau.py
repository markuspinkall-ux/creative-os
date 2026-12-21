"""Vorschau „Let it snow“: Video (Schneefall, Schneedecke wächst) und Standbilder; misst nebenbei die
Rechenzeit. Der lebendige Hintergrund wird als Bilderreihe über den Tag gezeigt.
   QT_QPA_PLATFORM=offscreen python3 tools/schnee-vorschau.py ausgabe-ordner"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shell"))
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "schnee-vorschau")
OUT.mkdir(parents=True, exist_ok=True)
FRAMES = OUT / "frames"
shutil.rmtree(FRAMES, ignore_errors=True)
FRAMES.mkdir()

from PySide6.QtCore import QEventLoop, QUrl                      # noqa: E402
from PySide6.QtGui import QGuiApplication                         # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine                   # noqa: E402
from PySide6.QtQuick import QQuickWindow                          # noqa: E402,F401

from creative_shell import jahreszeit                             # noqa: E402

app = QGuiApplication(sys.argv)
engine = QQmlApplicationEngine()
engine.addImportPath(str(ROOT / "shell" / "creative_shell" / "qml"))
engine.load(QUrl.fromLocalFile(str(ROOT / "tools" / "schnee-vorschau.qml")))
win = engine.rootObjects()[0]


def warten(s):
    end = time.monotonic() + s
    while time.monotonic() < end:
        app.processEvents(QEventLoop.AllEvents, 20)
        time.sleep(0.005)


warten(1.0)
win.grabWindow().save(str(OUT / "0-vorher.png"))

# Schneefall: 14 s aufnehmen (10 Bilder/s), die Schneedecke wächst dabei im Zeitraffer
win.setProperty("snowing", True)
cpu0, t0 = time.process_time(), time.monotonic()
n = 0
while time.monotonic() - t0 < 14:
    el = time.monotonic() - t0
    win.setProperty("level", min(1.0, el / 10))
    warten(0.1)
    win.grabWindow().save(str(FRAMES / f"{n:04d}.jpg"), "JPG", 88)
    n += 1
cpu = time.process_time() - cpu0
print(f"Schneefall: {n} Bilder, Rechenzeit {cpu / (time.monotonic() - t0) * 100:.0f} % eines Kerns "
      f"(mit Bildschirmfotos, Software-Zeichnen)")
win.grabWindow().save(str(OUT / "1-schnee.png"))
warten(0.1)

# Ohne Bildschirmfotos messen: nur das Partikelsystem
cpu0, t0 = time.process_time(), time.monotonic()
warten(5)
print(f"Nur Schneefall (ohne Fotos): {(time.process_time() - cpu0) / 5 * 100:.0f} % eines Kerns")

# Ende: Flocken fallen aus, Decke bleibt liegen
win.setProperty("snowing", False)
warten(12)
win.grabWindow().save(str(OUT / "2-decke.png"))
cpu0 = time.process_time()
warten(4)
print(f"Nach dem Schneefall (Decke liegt): {(time.process_time() - cpu0) / 4 * 100:.0f} % eines Kerns")

# Lebendiger Hintergrund über den Tag (und bei Regen)
for name, stunde, code in (("morgen", 7.5, 0), ("abend", 18.8, 1), ("nacht", 23.0, 0), ("regen", 13.0, 63)):
    m = jahreszeit.tageszeit(stunde)
    m["wetter"], m["wetterStaerke"] = jahreszeit.wetter(code)
    win.setProperty("level", 0)
    win.setProperty("mood", m)
    warten(0.4)
    win.grabWindow().save(str(OUT / f"3-{name}.png"))

if shutil.which("ffmpeg"):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "10", "-i", str(FRAMES / "%04d.jpg"),
                    "-vf", "scale=1280:-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
                    "-pix_fmt", "yuv420p", str(OUT / "schnee.mp4")], check=False)
print("Vorschau in", OUT)
