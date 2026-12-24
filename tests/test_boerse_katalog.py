"""Börsen-Widget: Katalog und Suche statt Kürzel tippen."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))


def test_katalog_kuerzel_gueltig():
    from creative_shell import desktopwidgets as dw
    alle = [s for _g, e in dw.AKTIEN_KATALOG for s, _n in e]
    assert len(alle) == len(set(alle)) and len(alle) >= 40
    assert all(dw.SYMBOL.fullmatch(s) for s in alle)


def test_suche_katalog_und_yahoo(monkeypatch):
    from creative_shell import desktopwidgets as dw
    antwort = '{"quotes": [{"symbol": "SIE.DE", "shortname": "SIEMENS AG", "quoteType": "EQUITY", "exchDisp": "XETRA"},' \
              '{"symbol": "ENR.DE", "shortname": "SIEMENS ENERGY AG", "quoteType": "EQUITY", "exchDisp": "XETRA"},' \
              '{"symbol": "X", "quoteType": "OPTION"}]}'
    urls = []
    monkeypatch.setattr(dw, "read", lambda url, *a, **k: urls.append(url) or antwort)
    t = dw.aktiensuche("Siemens")
    assert [x["symbol"] for x in t] == ["SIE.DE", "ENR.DE"]            # Katalog zuerst, doppelte nur einmal, Optionen raus
    assert t[1]["art"] == "Aktie" and t[1]["boerse"] == "XETRA"
    assert "query2.finance.yahoo.com/v1/finance/search" in urls[0] and "q=Siemens" in urls[0]


def test_suche_ohne_netz_findet_katalog(monkeypatch):
    from creative_shell import desktopwidgets as dw

    def offline(*a, **k):
        raise OSError("offline")
    monkeypatch.setattr(dw, "read", offline)
    assert dw.aktiensuche("münchener")[0]["symbol"] == "MUV2.DE"     # Umlaute egal
    assert dw.aktiensuche("bitcoin")[0]["symbol"] == "BTC-EUR"


def test_hinzufuegen_und_entfernen(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from creative_shell import desktopwidgets as dw
    w = dw.DesktopWidget.__new__(dw.DesktopWidget)
    dw.QObject.__init__(w)
    w._kind, w._weather, w._key = "Stocks", False, "stocksWidget"
    w._settings = {"value": "^GDAXI AAPL"}
    w._rows, w._message = [], ""
    monkeypatch.setattr(w, "refresh", lambda: None, raising=False)
    monkeypatch.setattr(dw.config, "set_value", lambda *a: None)
    assert w.aktieHinzu("sap.de") == "" and w.value == "^GDAXI AAPL SAP.DE"
    assert w.aktieHinzu("SAP.DE") == "" and w.value.count("SAP.DE") == 1
    for s in ("MSFT", "NVDA", "TSLA"):
        w.aktieHinzu(s)
    assert "höchstens sechs" in w.aktieHinzu("AMD")
    w.aktieWeg("AAPL")
    assert w.value == "^GDAXI SAP.DE MSFT NVDA TSLA"


def test_widget_oeffnet_neues_fenster():
    q = (ROOT / "shell" / "creative_shell" / "qml" / "surfaces" / "Wallpaper.qml").read_text(encoding="utf-8")
    assert "boerseFenster.oeffnen()" in q and "BoerseFenster { id: boerseFenster; w: stocksWidget }" in q
