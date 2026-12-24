"""Christmas Songs: freie Aufnahmen von Commons wählen, Monitor-Rollen, Laden, Startmenü, Oberfläche."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "christmas"))

from gibeon_christmas import lieder  # noqa: E402


def seite(titel, lizenz, mime="audio/ogg", groesse=2_500_000, kuenstler="Chor St. Jakob", url=None):
    return {"title": titel, "imageinfo": [{
        "url": url or "https://upload.wikimedia.org/x/" + titel.replace(" ", "_"), "descriptionurl": "https://commons.wikimedia.org/wiki/" + titel,
        "mime": mime, "size": groesse,
        "extmetadata": {"LicenseShortName": {"value": lizenz}, "Artist": {"value": f"<a href='x'>{kuenstler}</a>"}}}]}


def antwort(*seiten):
    return {"query": {"pages": list(seiten)}}


STILLE = lieder.lied_nach_id("stille-nacht")


def test_nur_freie_lizenzen_und_passende_lieder():
    a = antwort(
        seite("File:Stille Nacht Chor.ogg", "CC BY-SA 4.0"),
        seite("File:Stille Nacht Orgel.mp3", "Public domain", mime="audio/mpeg"),
        seite("File:Stille Nacht NC.ogg", "CC BY-NC-SA 3.0"),            # nicht frei genug
        seite("File:Stille Nacht ND.ogg", "CC BY-ND 4.0"),
        seite("File:Stille Nacht.mid", "CC0", mime="audio/midi"),          # MIDI spielt der Player nicht
        seite("File:Stille Nacht winzig.ogg", "CC0", groesse=20_000),      # zu klein (Schnipsel)
        seite("File:O Tannenbaum Chor.ogg", "CC0"),                        # anderes Lied
    )
    k = lieder.kandidaten(a, STILLE)
    assert [x["titel"] for x in k] == ["File:Stille Nacht Chor.ogg", "File:Stille Nacht Orgel.mp3"]
    assert k[0]["kuenstler"] == "Chor St. Jakob" and k[0]["lizenz"] == "CC BY-SA 4.0"


def test_reihenfolge_bevorzugt_mitsingen_und_choere():
    a = antwort(
        seite("File:Silent Night synth demo.ogg", "CC0", groesse=5_000_000),
        seite("File:Freie Kirchenmusik - Stille Nacht zum Mitsingen (EG 46).mp3", "CC BY-SA 4.0", mime="audio/mpeg", groesse=1_400_000),
        seite("File:Silent Night (1990) - Singing Sergeants.mp3", "Public domain", mime="audio/mpeg", groesse=6_400_000),
    )
    k = lieder.kandidaten(a, STILLE)
    assert k[0]["titel"].startswith("File:Freie Kirchenmusik")
    assert k[-1]["titel"].startswith("File:Silent Night synth")


def test_umlaute_und_endung():
    kling = lieder.lied_nach_id("kling-gloeckchen")
    k = lieder.kandidaten(antwort(seite("File:Kling Glöckchen klingelingeling.flac", "CC0", mime="audio/flac")), kling)
    assert len(k) == 1 and lieder.endung(k[0]) == "flac"
    assert "filetype%3Aaudio" in lieder.such_url("Stille Nacht") and "extmetadata" in lieder.such_url("x")


def test_rollen_der_monitore():
    assert lieder.rollen(1, 0) == {"liste": True, "player": True, "text": True}
    assert [lieder.rollen(2, i) for i in range(2)] == [{"liste": True, "player": False, "text": False},
                                                       {"liste": False, "player": True, "text": True}]
    drei = [lieder.rollen(3, i) for i in range(3)]
    assert [r["liste"] for r in drei] == [True, False, False]
    assert [r["player"] for r in drei] == [False, True, False]
    assert [r["text"] for r in drei] == [False, False, True]
    assert not any(lieder.rollen(4, 0).values())                        # außen: nur das Dorf


def test_alle_lieder_vollstaendig():
    ids = [l[0] for l in lieder.LIEDER]
    assert len(ids) == len(set(ids)) == 12
    for lid, titel, herkunft, begriffe, stich, text in lieder.LIEDER:
        assert titel and "·" in herkunft and begriffe and stich and text.count("\n") >= 3


def test_laden_holt_beste_aufnahme_und_ueberspringt(tmp_path, monkeypatch):
    from gibeon_christmas.__main__ import Laden      # braucht keine Qt-Anwendung (test_dialogs baut die eigene)
    a = json.dumps(antwort(seite("File:Stille Nacht Chor.ogg", "CC BY-SA 4.0", url="https://u/a.ogg"),
                           seite("File:Stille Nacht Orgel.mp3", "CC0", mime="audio/mpeg", groesse=900_000, url="https://u/b.mp3")))
    geladen = []

    def holen(url, ziel=None):
        if ziel is None:
            return a
        geladen.append(url)
        Path(ziel).write_bytes(b"OggS")
    l = Laden(tmp_path / "aufnahmen", holen)
    e = l.eins("stille-nacht")
    assert e["url"] == "https://u/a.ogg" and Path(e["datei"]).name == "stille-nacht.ogg" and e["anzahl"] == 2
    e2 = l.eins("stille-nacht", ["https://u/a.ogg"])                    # „Andere Aufnahme“
    assert e2["url"] == "https://u/b.mp3" and Path(e2["datei"]).exists() and not (tmp_path / "aufnahmen" / "stille-nacht.ogg").exists()
    assert l.eins("stille-nacht", ["https://u/a.ogg", "https://u/b.mp3"]) is None


def test_startmenue_nur_fuers_eigene_konto(tmp_path):
    env = dict(os.environ, XDG_DATA_HOME=str(tmp_path), PYTHONPATH=str(ROOT / "christmas"))
    r = subprocess.run([sys.executable, "-m", "gibeon_christmas", "--installieren"], env=env, capture_output=True, text=True, timeout=60)
    datei = tmp_path / "applications" / "gibeon-christmas.desktop"
    assert r.returncode == 0 and "Exec=gibeon-christmas" in datei.read_text()
    subprocess.run([sys.executable, "-m", "gibeon_christmas", "--entfernen"], env=env, timeout=60)
    assert not datei.exists()
    # kein Eintrag für alle im Abbild
    cf = (ROOT / "image" / "Containerfile").read_text(encoding="utf-8")
    assert "christmas/gibeon_christmas /usr/lib/gibeon-christmas/gibeon_christmas" in cf
    assert "/usr/share/applications/gibeon-christmas.desktop" not in cf


def test_oberflaeche_laedt(tmp_path):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", XDG_DATA_HOME=str(tmp_path), PYTHONPATH=str(ROOT / "christmas"))
    r = subprocess.run([sys.executable, "-m", "gibeon_christmas", "--selftest"], env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "Oberfläche ok" in r.stdout, r.stderr[-2000:]
    assert (ROOT / "christmas" / "gibeon_christmas" / "weihnachtsdorf.jpg").stat().st_size > 300_000


def test_schnell_installieren_holt_alle_dateien():
    sh = (ROOT / "christmas" / "schnell-installieren.sh").read_text(encoding="utf-8")
    pkg = ROOT / "christmas" / "gibeon_christmas"
    noetig = sorted(str(p.relative_to(pkg)) for p in pkg.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    zeile = next(z for z in sh.splitlines() if z.startswith("for f in "))
    assert sorted(zeile.removeprefix("for f in ").removesuffix("; do").split()) == noetig
    assert "raw.githubusercontent.com/markuspinkall-ux/creative-os/main/christmas" in sh


def test_schnee_ohne_partikelsystem():
    q = (ROOT / "christmas" / "gibeon_christmas" / "qml" / "Bildschirm.qml").read_text(encoding="utf-8")
    assert "Schneefall" not in q.replace("// Schneefall", "").replace("der Schneefall von", "") and "Schnee {" in q
    s = (ROOT / "christmas" / "gibeon_christmas" / "qml" / "Schnee.qml").read_text(encoding="utf-8")
    assert "ParticleSystem" not in s and "YAnimator on y" in s and "Math.min(260" in s


def test_alte_instanz_wird_beendet(tmp_path, monkeypatch):
    import subprocess, time
    from gibeon_christmas import __main__ as m
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    alt = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", "gibeon_christmas"])
    (tmp_path / "gibeon-christmas.pid").write_text(str(alt.pid))
    m.alte_instanz_beenden()
    assert alt.wait(timeout=5) is not None
    assert (tmp_path / "gibeon-christmas.pid").read_text() == str(os.getpid())
