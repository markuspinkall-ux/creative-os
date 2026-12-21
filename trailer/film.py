#!/usr/bin/env python3
"""Nimmt den Trailer in allen Sprachen als Video mit Musik auf.
Voraussetzung: Seite lokal ausgeliefert (python3 -m http.server 8765 im Seitenordner), Chrome, ffmpeg.
  python3 sprachen/bauen.py && python3 trailer/film.py [de en fr es it]
Ergebnis: trailer/trailer-<sprache>.mp4 und trailer/poster.jpg"""
import asyncio, base64, subprocess, sys
from pathlib import Path
from playwright.async_api import async_playwright

HIER = Path(__file__).resolve().parent
URL = "http://localhost:8765/"
FPS = 30
SPRACHEN = sys.argv[1:] or ["de", "en", "fr", "es", "it"]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        for code in SPRACHEN:
            pg = await b.new_page(locale="de-DE", viewport={"width": 1280, "height": 800})
            await pg.add_init_script("try{localStorage.setItem('gibeon-sprache','%s')}catch(e){}" % code)
            await pg.goto(URL + ("" if code == "de" else code + "/") + "index.html")
            await pg.add_script_tag(path=str(HIER / "trailer.js"))
            await pg.evaluate("gibeonTrailer.lade()")
            dauer = await pg.evaluate("gibeonTrailer.dauer")
            musik = HIER.parent.parent / "musik.wav"
            subprocess.run([sys.executable, str(HIER / "musik.py"), str(musik), str(dauer)], check=True)
            bild = "(t)=>{gibeonTrailer.render(t);return gibeonTrailer.leinwand.toDataURL('image/jpeg',.92)}"
            if code == "de":
                d = await pg.evaluate(bild, 2.4)
                (HIER / "poster.jpg").write_bytes(base64.b64decode(d.split(",")[1]))
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(HIER / "poster.jpg"), "-vf", "scale=1280:-2",
                                "-q:v", "4", str(HIER / "poster.jpg")], check=True)
            ziel = HIER / f"trailer-{code}.mp4"
            ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg",
                                   "-i", "-", "-i", str(musik), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast",
                                   "-crf", "24", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
                                   "-movflags", "+faststart", str(ziel)], stdin=subprocess.PIPE)
            for i in range(int(dauer * FPS)):
                ff.stdin.write(base64.b64decode((await pg.evaluate(bild, i / FPS)).split(",")[1]))
            ff.stdin.close(); ff.wait()
            print(code, ziel.name, round(ziel.stat().st_size / 1e6, 1), "MB")
            await pg.close()
        await b.close()

asyncio.run(main())
