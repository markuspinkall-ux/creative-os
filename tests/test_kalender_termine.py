"""Kalender: Termine in Widget und Schnellzugriff, Tage auswählbar."""
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))


def test_terminliste_eigene_und_ical(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    from PySide6.QtCore import QCoreApplication, QObject, Signal
    QCoreApplication.instance() or QCoreApplication([])
    from creative_shell import desktopwidgets as dw, termine

    class Kal(QObject):
        changed = Signal()
        data = {"events": [{"title": "Schule", "start": "2026-12-30T08:00", "allDay": False},
                           {"title": "doppelt", "start": "2026-12-28T10:00", "allDay": False, "lokal": True}]}
    termine.neu("Zahnarzt", dt.date(2026, 12, 28), (10, 0))
    termine.neu("Silvester", dt.date(2026, 12, 31))
    k = Kal()
    liste = dw.TerminListe(k)
    titel = [e["title"] for e in liste.eintraege]
    assert titel == ["Zahnarzt", "Schule", "Silvester"]           # eigene + iCal, eigene nicht doppelt
    termine.neu("Kino", dt.date(2026, 12, 29), (20, 0))
    liste.neuLaden()
    assert [e["title"] for e in liste.eintraege][1] == "Kino"


def test_widget_und_schnellzugriff_zeigen_termine():
    wp = (ROOT / "shell" / "creative_shell" / "qml" / "surfaces" / "Wallpaper.qml").read_text(encoding="utf-8")
    assert "terminListe.eintraege" in wp and "extraKalender.gewaehlt = parent.gewaehlt ? null : parent.datum" in wp
    assert 'I18n.tr("Termine am {tag}")' in wp
    cv = (ROOT / "shell" / "creative_shell" / "qml" / "surfaces" / "CalendarView.qml").read_text(encoding="utf-8")
    assert "terminListe.eintraege" in cv and "readonly property var tagTermine" in cv and "hatTermin" in cv
    main = (ROOT / "shell" / "creative_shell" / "__main__.py").read_text(encoding="utf-8")
    assert 'models["terminListe"] = TerminListe(models["calendarWidget"])' in main
