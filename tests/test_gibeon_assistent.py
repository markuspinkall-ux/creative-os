"""Gibeon – Sprachassistent: Weckwort, Befehle, Termine, Kalender-Widget, Installer, Abbild."""
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))
sys.path.insert(0, str(ROOT / "installer"))
from creative_shell import assistent_logik as L  # noqa: E402

HEUTE = dt.date(2026, 12, 22)          # ein Dienstag
K = {"heute": HEUTE,
     "laufwerke": [("Spiele", "/run/media/markus/Spiele"), ("Daten", "/mnt/daten")],
     "apps": [("Taschenrechner", "creative-calculator.desktop", ["Rechner"]), ("Steam", "steam.desktop", []),
              ("Game Hub", "creative-gamelauncher.desktop", [])]}


def satz(text):
    ok, rest = L.weckwort(text)
    assert ok, text
    return L.verstehen(rest, K)


@pytest.mark.parametrize("text", ["Gibeon, wer ist Bruce Willis?", "Hey Gibeon wer ist Bruce Willis", "Gideon wer ist das",
                                  "Gibbon, öffne YouTube", "okay gibeon stopp"])
def test_weckwort(text):
    assert L.weckwort(text)[0]


@pytest.mark.parametrize("text", ["Wer ist Bruce Willis?", "Ich habe Gibeon gesagt", "Gib mir das", ""])
def test_kein_weckwort(text):
    assert not L.weckwort(text)[0]


def test_frage_geht_an_qwen():
    assert satz("Gibeon, wer ist Bruce Willis?") == {"art": "frage", "text": "wer ist Bruce Willis"}


def test_youtube_und_adressen():
    a = satz("Gibeon öffne mir YouTube")
    assert a["art"] == "url" and a["url"] == "https://www.youtube.com" and a["name"] == "YouTube"
    assert satz("Gibeon öffne tagesschau punkt de")["url"] == "https://tagesschau.de"


def test_festplatte_ordner_app():
    assert satz("Gibeon öffne die Festplatte Spiele") == {"art": "ordner", "pfad": "/run/media/markus/Spiele", "name": "Spiele"}
    assert satz("Gibeon öffne Spiele")["pfad"] == "/run/media/markus/Spiele"
    assert satz("Gibeon öffne die Festplatte Urlaub")["art"] == "sagen"
    assert satz("Gibeon öffne Downloads") == {"art": "xdg", "ordner": "DOWNLOAD", "name": "Downloads"}
    assert satz("Gibeon öffne den Taschenrechner")["desktop"] == "creative-calculator.desktop"
    assert satz("Gibeon starte Steam")["desktop"] == "steam.desktop"


def test_stopp_aus_uhrzeit():
    assert satz("Gibeon stopp")["art"] == "stopp"
    assert satz("Gibeon, sei still")["art"] == "stopp"
    assert satz("Gibeon schlaf")["art"] == "aus"
    assert satz("Gibeon wie spät ist es")["art"] == "uhrzeit"


def test_termin_eintragen():
    a = satz("Gibeon am nächsten Samstag bitte ein Termin beim Zahnarzt eintragen um 14 Uhr")
    assert a == {"art": "termin_neu", "datum": dt.date(2026, 12, 26), "zeit": (14, 0), "titel": "Zahnarzt"}
    b = satz("Gibeon, trag morgen um halb drei Friseur ein")
    assert (b["art"], b["datum"], b["zeit"], b["titel"]) == ("termin_neu", dt.date(2026, 12, 23), (14, 30), "Friseur")
    c = satz("Gibeon, Termin am 24.12. um 18 Uhr Bescherung")
    assert (c["datum"], c["zeit"], c["titel"]) == (dt.date(2026, 12, 24), (18, 0), "Bescherung")
    d = satz("Gibeon notier dir für Freitag um 9 Uhr morgens Elterngespräch")
    assert (d["datum"], d["zeit"]) == (dt.date(2026, 12, 25), (9, 0))


def test_termin_loeschen_und_fragen():
    a = satz("Gibeon lösch den Termin am nächsten Samstag")
    assert a == {"art": "termin_loeschen", "datum": dt.date(2026, 12, 26), "zeit": None, "titel": "", "alle": False}
    assert satz("Gibeon lösch den Zahnarzttermin am Samstag")["titel"] == "Zahnarzt"
    assert satz("Gibeon, welche Termine habe ich morgen") == {"art": "termine_sagen", "datum": dt.date(2026, 12, 23)}


def test_datum_und_zeit():
    assert L.datum_aus("am 3 januar", HEUTE)[0] == dt.date(2027, 1, 3)
    assert L.datum_aus("übermorgen", HEUTE)[0] == dt.date(2026, 12, 24)
    assert L.datum_aus("am dienstag", HEUTE)[0] == dt.date(2026, 12, 29)       # heute zählt nicht
    assert L.datum_aus("am übernächsten samstag", HEUTE)[0] == dt.date(2027, 1, 2)
    assert L.zeit_aus("um viertel nach acht abends")[0] == (20, 15)
    assert L.zeit_aus("um 7 uhr morgens")[0] == (7, 0)
    assert L.zeit_aus("um 14:45")[0] == (14, 45)


def test_termine_und_kalender_widget(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    from creative_shell import desktopwidgets, termine
    morgen = dt.date.today() + dt.timedelta(days=1)
    t = termine.neu("Zahnarzt", morgen, (14, 0))
    termine.neu("Geburtstag Oma", morgen)
    assert [x["titel"] for x in termine.am(morgen)] == ["Geburtstag Oma", "Zahnarzt"]
    data, _rows, meldung = desktopwidgets.calendar([])          # ohne iCal-Adresse: eigene Termine
    titel = {e["title"]: e for e in data["events"]}
    assert titel["Zahnarzt"]["start"].endswith("14:00") and titel["Geburtstag Oma"]["allDay"] and not meldung
    assert [x["id"] for x in termine.passend(morgen, "zahnarzt")] == [t["id"]]
    assert termine.loeschen([t["id"]]) == 1
    assert [x["titel"] for x in termine.am(morgen)] == ["Geburtstag Oma"]


def test_segmentierer_findet_aeusserung():
    from creative_shell.assistent import Segmentierer
    s, leise, laut = Segmentierer(), np.zeros(480, np.int16), np.ones(480, np.int16)
    for _ in range(40):
        assert s.fuettern(100, leise) is None
    for _ in range(30):
        assert s.fuettern(3000, laut) is None
    fertig = None
    for _ in range(40):
        fertig = fertig or s.fuettern(100, leise)
    assert fertig is not None and len(fertig) >= 30
    # ein kurzes Klacken ist keine Äußerung
    s2 = Segmentierer()
    for _ in range(40):
        s2.fuettern(100, leise)
    ergebnisse = [s2.fuettern(3000, laut) for _ in range(4)] + [s2.fuettern(100, leise) for _ in range(40)]
    assert all(e is None for e in ergebnisse)


def test_installer_empfiehlt_ki():
    from creative_installer import plan
    cfg = {"disk": "/dev/sda", "fullName": "Markus", "userName": "markus", "hostName": "pc", "kiMitladen": True}
    assert "touch /var/lib/creative-ki/beim-start-laden" in plan.kickstart(cfg, "$6$x")
    cfg["kiMitladen"] = False
    assert "beim-start-laden" not in plan.kickstart(cfg, "$6$x")
    qml = (ROOT / "installer/creative_installer/qml/Main.qml").read_text()
    assert "property bool kiMitladen: true" in qml and "kiMitladen: kiMitladen" in qml


def test_abbild_und_einrichten():
    cf = (ROOT / "image/Containerfile").read_text()
    for z in ("faster-whisper", "/usr/lib/gibeon-assistent/stubs", "ki/sprache.json", "gibeon-ki-erststart.service"):
        assert z in cf
    sprache = json.loads((ROOT / "ki/sprache.json").read_text())["klein"]
    assert "/resolve/536b0662742c02347bc0e980a01041f333bce120/" in sprache["quelle"]
    gross = [d for d in sprache["dateien"] if d.get("sha256")]
    assert gross and all(len(d["sha256"]) == 64 for d in gross)
    setup = (ROOT / "ki/creative-ki-setup").read_text()
    assert 'sys.argv[1:] == ["sprache"]' in setup and 'sys.argv[1:] == ["erststart"]' in setup
    dienst = (ROOT / "ki/gibeon-ki-erststart.service").read_text()
    assert "ConditionPathExists=/var/lib/creative-ki/beim-start-laden" in dienst


def test_startknopf_rechtsklick():
    sb = (ROOT / "shell/creative_shell/qml/Creative/StartButton.qml").read_text()
    assert "Qt.RightButton" in sb and "signal rightClicked()" in sb
    tb = (ROOT / "shell/creative_shell/qml/surfaces/Taskbar.qml").read_text()
    assert "gibeon.umschalten()" in tb and "onClicked: shell.toggleStartMenu(root.screenName)" in tb


def test_mikrofon_liefert_haeppchen():
    """Früher: Kam ein Stück nur halb aus der Pipe, galt das Mikrofon als „getrennt“."""
    from creative_shell import assistent
    haeppchen = ("import sys, time\n"
                 "for _ in range(40):\n"
                 "    sys.stdout.buffer.write(b'\\x01\\x00' * 37); sys.stdout.buffer.flush(); time.sleep(0.002)\n")
    proc, erster, fehler = assistent.mikrofon_starten([[sys.executable, "-c", haeppchen]], warten=5)
    assert proc is not None and fehler == "" and len(erster) == assistent.BLOCK * 2
    zweiter = assistent.lies_genau(proc.stdout, assistent.BLOCK * 2)
    assert len(zweiter) == assistent.BLOCK * 2
    proc.kill()


def test_mikrofon_probiert_weiter():
    from creative_shell import assistent
    stumm = [sys.executable, "-c", "import sys; sys.stderr.write('kein Gerät\\n')"]
    geht = [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'\\0' * 4000); sys.stdout.flush()"]
    proc, erster, fehler = assistent.mikrofon_starten([stumm, geht], warten=5)
    assert proc is not None and len(erster) == assistent.BLOCK * 2
    proc.kill()
    proc, _, fehler = assistent.mikrofon_starten([stumm], warten=5)
    assert proc is None and "kein Gerät" in fehler


def test_pw_record_roh():
    from creative_shell import assistent
    import shutil as sh
    alt = sh.which
    try:
        assistent.shutil.which = lambda n: "/usr/bin/" + n
        befehle = assistent.aufnahme_befehle()
    finally:
        assistent.shutil.which = alt
    assert befehle[0][:2] == ["pw-record", "--raw"] and befehle[0][-1] == "-"
    assert [b[0] for b in befehle] == ["pw-record", "parec", "arecord"]


def test_alle_termine_loeschen_verstehen():
    import datetime as dt
    from creative_shell.assistent_logik import verstehen
    heute = dt.date(2026, 12, 24)
    k = {"heute": heute, "apps": [], "laufwerke": []}
    a = verstehen("lösche alle Termine am 26.12.", k)
    assert a["art"] == "termin_loeschen" and a["alle"] is True and a["datum"] == dt.date(2026, 12, 26) and a["titel"] == ""
    a = verstehen("lösche alle termine", k)
    assert a["art"] == "termin_loeschen" and a["alle"] is True and a["datum"] is None and a["titel"] == ""
    a = verstehen("lösche den Termin am 26.12", k)
    assert a["art"] == "termin_loeschen" and a["alle"] is False and a["datum"] == dt.date(2026, 12, 26)


def test_alle_termine_loeschen_ablauf(tmp_path, monkeypatch):
    import datetime as dt
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    from creative_shell import assistent, termine
    tag = dt.date.today() + dt.timedelta(days=2)
    for titel, h in (("Zahnarzt", 9), ("Friseur", 11)):
        termine.neu(titel, tag, (h, 0))
    termine.neu("Kino", tag + dt.timedelta(days=1), (20, 0))
    g = assistent.GibeonAssistent.__new__(assistent.GibeonAssistent)
    gesagt = []
    g._sag = lambda text: gesagt.append(text)
    g._kalender = None
    g._rueckfrage = None
    g._termin_loeschen({"datum": tag, "titel": "", "zeit": None, "alle": True})
    assert [t["titel"] for t in termine.alle()] == ["Kino"] and "2 Termine" in gesagt[-1]
    g._termin_loeschen({"datum": None, "titel": "", "zeit": None, "alle": True})
    assert "wirklich alle 1" in gesagt[-1] and len(termine.alle()) == 1     # erst fragen
    assert g._rueckfrage_beantworten("nein") and len(termine.alle()) == 1
    g._termin_loeschen({"datum": None, "titel": "", "zeit": None, "alle": True})
    assert g._rueckfrage_beantworten("ja bitte") and termine.alle() == []
