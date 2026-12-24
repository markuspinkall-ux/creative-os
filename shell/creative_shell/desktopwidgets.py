"""Daten der Schreibtisch-Widgets: RSS, Wetter (mit Vorhersage und Regenradar), Kalender (iCal), Börse, Kino."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import threading
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from PySide6.QtCore import Property, QFileSystemWatcher, QObject, QTimer, Signal, Slot

from . import config
from .mainthread import post


def read(url, headers=None):
    request = urllib.request.Request(url, headers={"User-Agent": "CreativeOS Desktop Widgets", **(headers or {})})
    with urllib.request.urlopen(request, timeout=8) as response:
        data = response.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError(tr("Antwort zu groß"))
    return data


def rss(feeds):
    rows = []
    failed = 0
    for url in feeds:
        try:
            data = read(url)
            if b"<!DOCTYPE" in data.upper():
                raise ValueError(tr("DTD nicht unterstützt"))
            root = ET.fromstring(data)
            for entry in (root.findall("./channel/item") or root.findall("{*}entry"))[:4]:
                title = entry.find("{*}title")
                link = entry.find("{*}link")
                href = (link.get("href") or link.text or "").strip() if link is not None else ""
                if title is not None and urllib.parse.urlsplit(href).scheme in ("http", "https"):
                    rows.append({"title": "".join(title.itertext()).strip()[:220], "url": href})
        except (OSError, ValueError, ET.ParseError):
            failed += 1
    return rows[:12], tr("Einige Feeds konnten nicht geladen werden.") if failed else ""


def weather(place):
    url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
        {"name": place, "count": 5, "language": "de"})
    results = json.loads(read(url)).get("results", [])
    if not results:
        raise ValueError(tr("Ort nicht gefunden. Ort oder Postleitzahl eingeben."))
    location = results[0]
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
        "latitude": location["latitude"], "longitude": location["longitude"],
        "current": "temperature_2m,weather_code,apparent_temperature,relative_humidity_2m,wind_speed_10m,is_day",
        "daily": "weather_code,temperature_2m_min,temperature_2m_max,precipitation_probability_max",
        "forecast_days": 5, "timezone": "auto",
    })
    data = json.loads(read(url))
    current, daily = data["current"], data["daily"]

    def condition(code):
        if code == 0:
            return tr("Sonnig")
        if code <= 3:
            return tr("Bewölkt")
        if code <= 48:
            return tr("Nebel")
        if code in (71, 73, 75, 77, 85, 86):
            return tr("Schnee")
        if code >= 95:
            return tr("Gewitter")
        return tr("Niederschlag")

    label = ", ".join(location[key] for key in ("name", "admin1", "country") if location.get(key))
    details = {
        "place": location.get("name", label), "lat": location["latitude"], "lon": location["longitude"],
        "temp": round(current["temperature_2m"]), "code": current["weather_code"],
        "text": condition(current["weather_code"]), "isDay": bool(current.get("is_day", 1)),
        "feels": round(current.get("apparent_temperature", current["temperature_2m"])),
        "humidity": current.get("relative_humidity_2m"), "wind": round(current.get("wind_speed_10m") or 0),
        "days": [{"date": daily["time"][i], "code": daily["weather_code"][i],
                  "min": round(daily["temperature_2m_min"][i]), "max": round(daily["temperature_2m_max"][i]),
                  "rain": (daily.get("precipitation_probability_max") or [None] * 5)[i]}
                 for i in range(min(5, len(daily["time"])))],
    }
    return details, [
        {"title": label},
        {"title": f"Jetzt: {current['temperature_2m']:g} °C · {condition(current['weather_code'])}"},
        {"title": f"Morgen: {daily['temperature_2m_min'][1]:g} bis {daily['temperature_2m_max'][1]:g} °C · "
                  + condition(daily["weather_code"][1])},
    ], ""


# ---- Kalender: Termine aus iCal-Adressen (z. B. Google-Kalender › „Privatadresse im iCal-Format“) ----
def _ics_lines(text):
    out = []
    for raw in text.splitlines():
        if raw[:1] in (" ", "\t") and out:
            out[-1] += raw[1:]
        else:
            out.append(raw)
    return out


def _ics_date(value, params):
    """DTSTART → (ISO-Text, ganztägig). Zeiten in UTC (…Z) werden in lokale Zeit umgerechnet."""
    import datetime as dt
    value = value.strip()
    if "VALUE=DATE" in params or len(value) == 8:
        d = dt.date(int(value[:4]), int(value[4:6]), int(value[6:8]))
        return dt.datetime(d.year, d.month, d.day), True
    t = dt.datetime.strptime(value[:15], "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        t = t.replace(tzinfo=dt.timezone.utc).astimezone().replace(tzinfo=None)
    return t, False


def ics_events(text, now=None, days=45):
    """Kommende Termine (heute bis +days) aus einem iCal-Text – einfache Wiederholungen
    (RRULE FREQ=YEARLY/WEEKLY/DAILY/MONTHLY) werden aufgefaltet."""
    import datetime as dt
    now = now or dt.datetime.now()
    start_day = dt.datetime(now.year, now.month, now.day)
    end = start_day + dt.timedelta(days=days)
    events, cur = [], None
    for line in _ics_lines(text):
        if line == "BEGIN:VEVENT":
            cur = {}
        elif line == "END:VEVENT" and cur is not None:
            if "start" in cur:
                events.append(cur)
            cur = None
        elif cur is not None and ":" in line:
            head, value = line.split(":", 1)
            name, _, params = head.partition(";")
            if name == "DTSTART":
                try:
                    cur["start"], cur["allDay"] = _ics_date(value, params)
                except ValueError:
                    pass
            elif name == "SUMMARY":
                cur["title"] = value.replace("\\,", ",").replace("\\;", ";").replace("\\n", " ").strip()[:120]
            elif name == "RRULE":
                cur["rrule"] = dict(p.split("=", 1) for p in value.split(";") if "=" in p)
    out = []
    for ev in events:
        first = ev["start"]
        rule = ev.get("rrule") or {}
        freq = rule.get("FREQ")
        step = {"DAILY": dt.timedelta(days=1), "WEEKLY": dt.timedelta(weeks=1)}.get(freq)
        until = None
        if "UNTIL" in rule:
            try:
                until = _ics_date(rule["UNTIL"], "")[0]
            except ValueError:
                pass
        times = [first]
        if freq == "YEARLY":
            times = []
            for y in (now.year - 1, now.year, now.year + 1):
                try:
                    times.append(first.replace(year=y))
                except ValueError:
                    pass
        elif freq == "MONTHLY":
            times = []
            for k in range(-1, 3):
                m = now.month - 1 + k
                try:
                    times.append(first.replace(year=now.year + m // 12, month=m % 12 + 1))
                except ValueError:
                    pass
        elif step is not None and first < start_day:
            n = (start_day - first) // step
            times = [first + step * n + step * i for i in range(0, 60) if first + step * (n + i) <= end]
        elif step is not None:
            times = [first + step * i for i in range(0, 60) if first + step * i <= end]
        for t in times:
            if t < first or (until and t > until):
                continue
            if start_day <= t < end:
                out.append({"title": ev.get("title") or tr("Termin"), "start": t.strftime("%Y-%m-%dT%H:%M"),
                            "allDay": ev.get("allDay", False)})
    out.sort(key=lambda e: e["start"])
    return out[:40]


def calendar(urls):
    # Eigene Termine (z. B. per Sprache: „Gibeon, trag am Samstag um 14 Uhr Zahnarzt ein“) immer dabei
    from . import termine
    events, failed = termine.kommende(), 0
    for url in urls:
        if url.startswith("webcal://"):
            url = "https://" + url[len("webcal://"):]
        try:
            events += ics_events(read(url).decode("utf-8", "replace"))
        except (OSError, ValueError, UnicodeError):
            failed += 1
    events.sort(key=lambda e: e["start"])
    return {"events": events[:40]}, [], tr("Ein Kalender konnte nicht geladen werden.") if failed else ""


# ---- Börse: Kurse über die öffentliche Chart-Schnittstelle von Yahoo Finance (ohne Schlüssel) ----
STOCK_DEFAULT = "^GDAXI AAPL BTC-EUR"
SYMBOL = __import__("re").compile(r"[A-Za-z0-9^.=\-]{1,20}")


BOERSE_MAX = 6

# Katalog im Einstellungsfenster: zum Antippen, ohne Kürzel kennen zu müssen
AKTIEN_KATALOG = [
    ("Indizes", [("^GDAXI", "DAX"), ("^MDAXI", "MDAX"), ("^TECDAX", "TecDAX"), ("^STOXX50E", "Euro Stoxx 50"),
                 ("^GSPC", "S&P 500"), ("^DJI", "Dow Jones"), ("^NDX", "Nasdaq 100"), ("^N225", "Nikkei 225")]),
    ("DAX-Aktien", [("SAP.DE", "SAP"), ("SIE.DE", "Siemens"), ("ALV.DE", "Allianz"), ("DTE.DE", "Deutsche Telekom"),
                    ("MBG.DE", "Mercedes-Benz"), ("BMW.DE", "BMW"), ("VOW3.DE", "Volkswagen Vz."), ("BAS.DE", "BASF"),
                    ("BAYN.DE", "Bayer"), ("ADS.DE", "Adidas"), ("DBK.DE", "Deutsche Bank"), ("IFX.DE", "Infineon"),
                    ("MUV2.DE", "Münchener Rück"), ("RHM.DE", "Rheinmetall"), ("AIR.DE", "Airbus"), ("DHL.DE", "DHL Group"),
                    ("EOAN.DE", "E.ON"), ("RWE.DE", "RWE")]),
    ("US-Aktien", [("AAPL", "Apple"), ("MSFT", "Microsoft"), ("NVDA", "Nvidia"), ("AMZN", "Amazon"),
                   ("GOOGL", "Alphabet (Google)"), ("META", "Meta"), ("TSLA", "Tesla"), ("NFLX", "Netflix"), ("AMD", "AMD")]),
    ("Krypto", [("BTC-EUR", "Bitcoin"), ("ETH-EUR", "Ethereum"), ("SOL-EUR", "Solana"), ("XRP-EUR", "XRP"),
                ("DOGE-EUR", "Dogecoin")]),
    ("Rohstoffe & Devisen", [("GC=F", "Gold"), ("SI=F", "Silber"), ("CL=F", "Öl (WTI)"), ("BZ=F", "Öl (Brent)"),
                             ("EURUSD=X", "Euro in Dollar"), ("EURGBP=X", "Euro in Pfund")]),
]
_ART = {"EQUITY": "Aktie", "ETF": "ETF", "INDEX": "Index", "CRYPTOCURRENCY": "Krypto", "MUTUALFUND": "Fonds",
        "CURRENCY": "Devisen", "FUTURE": "Rohstoff"}


def aktiensuche(frage):
    """Börsenwerte nach Name oder Kürzel suchen: erst im Katalog, dann bei Yahoo Finance
    (Aktien, ETFs, Indizes, Krypto, Fonds, Devisen, Rohstoffe). → Liste {symbol, name, art, boerse}"""
    import unicodedata

    def einfach(t):
        return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")

    f = einfach(frage)
    treffer, gesehen = [], set()
    for gruppe, eintraege in AKTIEN_KATALOG:
        for sym, name in eintraege:
            if f in einfach(name) or f in sym.lower():
                treffer.append({"symbol": sym, "name": name, "art": gruppe, "boerse": ""})
                gesehen.add(sym)
    url = ("https://query2.finance.yahoo.com/v1/finance/search?" + urllib.parse.urlencode(
        {"q": frage, "quotesCount": 15, "newsCount": 0, "listsCount": 0, "lang": "de-DE", "region": "DE"}))
    try:
        for q in json.loads(read(url)).get("quotes") or []:
            sym = q.get("symbol") or ""
            art = _ART.get(q.get("quoteType") or "")
            if not art or sym in gesehen or not SYMBOL.fullmatch(sym):
                continue
            gesehen.add(sym)
            treffer.append({"symbol": sym, "name": (q.get("shortname") or q.get("longname") or sym)[:60],
                            "art": art, "boerse": (q.get("exchDisp") or "")[:20]})
    except (OSError, ValueError, AttributeError):
        if not treffer:
            raise
    return treffer[:25]


def stocks(symbols):
    rows, failed = [], 0
    for sym in symbols[:6]:
        url = ("https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(sym)
               + "?range=1d&interval=15m")
        try:
            res = json.loads(read(url))["chart"]["result"][0]
            meta = res["meta"]
            closes = [c for c in (res.get("indicators", {}).get("quote", [{}])[0].get("close") or []) if c is not None]
            price = meta.get("regularMarketPrice") or (closes[-1] if closes else None)
            prev = meta.get("chartPreviousClose") or meta.get("previousClose") or (closes[0] if closes else None)
            if price is None:
                raise ValueError
            rows.append({"symbol": sym, "name": (meta.get("shortName") or meta.get("longName") or sym)[:40],
                         "price": float(price), "currency": meta.get("currency") or "",
                         "change": (float(price) / float(prev) - 1) * 100 if prev else 0.0,
                         "points": [round(float(c), 4) for c in closes[-40:]]})
        except (OSError, ValueError, KeyError, IndexError, TypeError, ZeroDivisionError):
            failed += 1
    return {"quotes": rows}, [], tr("Einige Kurse konnten nicht geladen werden.") if failed else ""


# ---- Kino: Filme und Bewertungen aus TMDB (themoviedb.org, kostenloser eigener API-Schlüssel) ----
TMDB = "https://api.themoviedb.org/3/"
TMDB_BILD = "https://image.tmdb.org/t/p/w92"
TMDB_KEY = __import__("re").compile(r"[0-9a-fA-F]{32}|eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+")


def tmdb(pfad, schluessel, **params):
    """Ein TMDB-Aufruf; der Schlüssel ist entweder der kurze API-Schlüssel oder das lange Lese-Token."""
    headers = {"Accept": "application/json"}
    if schluessel.startswith("eyJ"):
        headers["Authorization"] = "Bearer " + schluessel
    else:
        params["api_key"] = schluessel
    params.setdefault("language", "de-DE")
    try:
        return json.loads(read(TMDB + pfad + "?" + urllib.parse.urlencode(params), headers))
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise ValueError(tr("Der TMDB-Schlüssel wird nicht angenommen.")) from exc
        raise


def filme(liste, anzahl=8):
    rows = []
    for f in liste:
        if not f.get("title") or f.get("adult"):
            continue
        datum = f.get("release_date") or ""
        rows.append({"id": int(f.get("id") or 0), "titel": f["title"][:80],
                     "original": (f.get("original_title") or "")[:80] if f.get("original_title") != f["title"] else "",
                     "jahr": datum[:4], "datum": datum,
                     "wertung": round(float(f.get("vote_average") or 0), 1),
                     "stimmen": int(f.get("vote_count") or 0),
                     "bild": TMDB_BILD + f["poster_path"] if f.get("poster_path") else "",
                     "link": "https://www.themoviedb.org/movie/%d" % int(f.get("id") or 0)})
        if len(rows) >= anzahl:
            break
    return rows


def kino(schluessel):
    """Aktuell in deutschen Kinos, beliebteste zuerst."""
    res = tmdb("movie/now_playing", schluessel, region="DE", page=1)
    liste = sorted(res.get("results") or [], key=lambda f: -(f.get("popularity") or 0))
    return {"kino": filme(liste)}, [], ""


def filmsuche(schluessel, frage):
    res = tmdb("search/movie", schluessel, query=frage, include_adult="false", page=1)
    liste = sorted(res.get("results") or [], key=lambda f: -(f.get("popularity") or 0))
    return filme(liste, 12)


class DesktopWidget(QObject):
    changed = Signal()
    _ready = Signal(object)
    placeFound = Signal(float, float)      # Wetter: Ort gefunden → Regenradar dorthin
    sucheChanged = Signal()                # Kino: Filmsuche
    _sucheFertig = Signal(object)

    def __init__(self, kind):
        super().__init__()
        self._key = "desktopWidget" + kind
        self._kind = kind
        self._weather = kind == "Weather"
        self._settings = config.load()[self._key]
        self._rows, self._message, self._data = [], "", {}
        self._busy = False
        self._suche, self._frage, self._sucheLaeuft, self._sucheMeldung = [], "", False, ""
        self._sucheFertig.connect(self._suche_fertig)
        self._ready.connect(self._apply)
        self._timer = QTimer(self)
        self._timer.setInterval(900_000)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        QTimer.singleShot(0, self.refresh)

    def _save(self, **changes):
        self._settings.update(changes)
        config.set_value(self._key, self._settings)
        self.changed.emit()

    @Slot()
    def toggle(self):
        self.setEnabled(not self.enabled)

    @Slot(bool)
    def setEnabled(self, enabled):
        if self.enabled != enabled:
            self._save(enabled=enabled)
            self.refresh()

    @Slot(float, float)
    def setPos(self, x, y):
        self._save(x=x, y=y)

    @Slot(str, result=str)
    def saveInput(self, value):
        value = value.strip()
        if self._kind == "Stocks":
            syms = list(dict.fromkeys(value.replace(",", " ").upper().split()))
            if not syms or len(syms) > BOERSE_MAX or any(not SYMBOL.fullmatch(x) for x in syms):
                return tr("Bis zu sechs Börsenkürzel eingeben, z. B. ^GDAXI AAPL BTC-EUR.")
            value = " ".join(syms)
        elif self._kind == "Movies":
            if not TMDB_KEY.fullmatch(value):
                return tr("Bitte den TMDB-API-Schlüssel (32 Zeichen) oder das Lese-Token einfügen.")
        elif self._kind == "Calendar":
            urls = list(dict.fromkeys(value.split()))
            if len(urls) > 5 or any(not u.startswith(("https://", "http://", "webcal://")) for u in urls):
                return tr("Bis zu fünf iCal-Adressen eingeben (https:// oder webcal://).")
            value = "\n".join(urls)
        elif not self._weather:
            urls = list(dict.fromkeys(value.split()))
            if len(urls) > 5 or any(not u.startswith(("https://", "http://")) for u in urls):
                return tr("Bis zu fünf HTTP- oder HTTPS-Feed-Adressen eingeben.")
            value = "\n".join(urls)
        self._rows = []
        self._message = ""
        self._save(value=value)
        self.refresh()
        return ""

    @Slot()
    def refresh(self):
        value = self.value
        # Kalender: auch ohne iCal-Adresse – dann nur die eigenen Termine
        if self._busy or not self.enabled or (not value and self._kind != "Calendar"):
            return
        self._busy = True
        self._message = tr("Wird geladen …")
        self.changed.emit()

        def run():
            try:
                data = {}
                if self._weather:
                    data, rows, message = weather(value)
                elif self._kind == "Calendar":
                    data, rows, message = calendar(value.split())
                elif self._kind == "Stocks":
                    data, rows, message = stocks(value.split())
                elif self._kind == "Movies":
                    data, rows, message = kino(value)
                else:
                    rows, message = rss(value.splitlines())
            except (OSError, ValueError, KeyError, IndexError) as exc:
                data, rows, message = {}, [], str(exc)
            post(self._ready.emit, (value, rows, message, data))

        threading.Thread(target=run, daemon=True).start()

    def _apply(self, result):
        self._busy = False
        value, rows, message, data = result
        if value != self.value:
            self._message = ""
            self.changed.emit()
            self.refresh()
            return
        if rows:
            self._rows = rows
        if data or self._kind == "Calendar":
            self._data = data
        self._message = message or (tr("Keine Einträge gefunden.") if not rows and not data and self._kind != "Calendar" else "")
        self.changed.emit()
        if self._weather and data.get("lat") is not None:
            self.placeFound.emit(float(data["lat"]), float(data["lon"]))

    # ---- Kino: Filmsuche (läuft im Hintergrund, Ergebnis in suche/frage) ----
    suche = Property("QVariantList", lambda self: self._suche, notify=sucheChanged)
    frage = Property(str, lambda self: self._frage, notify=sucheChanged)
    sucheLaeuft = Property(bool, lambda self: self._sucheLaeuft, notify=sucheChanged)
    sucheMeldung = Property(str, lambda self: self._sucheMeldung, notify=sucheChanged)

    # ---- Börse: Katalog, Suche, hinzufügen und entfernen (Einstellungsfenster) ----
    katalog = Property("QVariantList", lambda self: [
        {"gruppe": tr(g), "eintraege": [{"symbol": s, "name": n} for s, n in e]} for g, e in AKTIEN_KATALOG],
        constant=True)
    boerseMax = Property(int, lambda self: BOERSE_MAX, constant=True)

    @Slot(str, result=str)
    def aktieHinzu(self, symbol):
        """→ Fehlermeldung oder ""."""
        syms = self.value.split()
        symbol = symbol.strip().upper() if not symbol.strip().startswith("^") else symbol.strip()
        if symbol in syms:
            return ""
        if len(syms) >= BOERSE_MAX:
            return tr("Es passen höchstens sechs Werte ins Widget – nimm erst einen heraus.")
        return self.saveInput(" ".join(syms + [symbol]))

    @Slot(str)
    def aktieWeg(self, symbol):
        syms = [x for x in self.value.split() if x != symbol]
        if syms:
            self.saveInput(" ".join(syms))

    @Slot(str)
    def suchen(self, frage):
        frage = " ".join(frage.split())[:100]
        self._frage, self._suche = frage, []
        self._sucheMeldung = ""
        if self._kind == "Stocks":
            self._sucheLaeuft = bool(frage)
            self.sucheChanged.emit()
            if frage:
                def suche_boerse():
                    try:
                        rows = aktiensuche(frage)
                        meldung = "" if rows else tr("Nichts gefunden – versuch den Firmennamen oder das Kürzel.")
                    except (OSError, ValueError, KeyError, TypeError):
                        rows, meldung = [], tr("Die Suche ist gerade nicht erreichbar.")
                    post(self._sucheFertig.emit, (frage, rows, meldung))
                threading.Thread(target=suche_boerse, daemon=True).start()
            return
        if not frage or not self.value:
            self._sucheLaeuft = False
            self.sucheChanged.emit()
            return
        self._sucheLaeuft = True
        self.sucheChanged.emit()
        schluessel = self.value

        def run():
            try:
                rows, meldung = filmsuche(schluessel, frage), ""
                if not rows:
                    meldung = tr("Kein Film gefunden.")
            except (OSError, ValueError, KeyError, TypeError) as exc:
                rows, meldung = [], str(exc) or tr("Die Suche hat nicht geklappt.")
            post(self._sucheFertig.emit, (frage, rows, meldung))

        threading.Thread(target=run, daemon=True).start()

    def _suche_fertig(self, result):
        frage, rows, meldung = result
        if frage != self._frage:
            return
        self._suche, self._sucheMeldung, self._sucheLaeuft = rows, meldung, False
        self.sucheChanged.emit()

    @Slot(str)
    def oeffnen(self, link):
        if link.startswith("https://www.themoviedb.org/"):
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl(link))

    enabled = Property(bool, lambda self: bool(self._settings.get("enabled")), notify=changed)
    value = Property(str, lambda self: self._settings.get("value", "") or (STOCK_DEFAULT if self._kind == "Stocks" else ""),
                     notify=changed)
    data = Property("QVariantMap", lambda self: self._data, notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    posX = Property(float, lambda self: self._settings.get("x", -1.0), notify=changed)
    posY = Property(float, lambda self: self._settings.get("y", -1.0), notify=changed)
    rows = Property("QVariantList", lambda self: self._rows, notify=changed)
    message = Property(str, lambda self: self._message, notify=changed)


class TerminListe(QObject):
    """Alle Termine für die Kalender (Widget und Kalender im Schnellzugriff): Gibeons eigene Termine
    (auch vergangene, damit man zurückblättern kann) und die aus verbundenen iCal-Kalendern.
    Aktualisiert sich von selbst, sobald Gibeon etwas einträgt oder löscht."""
    changed = Signal()

    def __init__(self, kalender_widget=None, parent=None):
        super().__init__(parent)
        from . import termine
        self._termine = termine
        self._kalender = kalender_widget
        self._liste = []
        ordner = termine.datei().parent
        try:
            ordner.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        self._waechter = QFileSystemWatcher([str(ordner)], self)
        self._waechter.directoryChanged.connect(lambda _p: self._spaeter.start())
        self._spaeter = QTimer(self)
        self._spaeter.setSingleShot(True)
        self._spaeter.setInterval(200)
        self._spaeter.timeout.connect(self.neuLaden)
        if kalender_widget is not None:
            kalender_widget.changed.connect(self.neuLaden)
        self.neuLaden()

    @Slot()
    def neuLaden(self):
        eigene = [{"title": t["titel"], "start": t["start"], "allDay": bool(t.get("ganztag")), "lokal": True}
                  for t in self._termine.alle()]
        fremde = []
        if self._kalender is not None:
            fremde = [e for e in (self._kalender.data or {}).get("events") or [] if not e.get("lokal")]
        liste = sorted(eigene + fremde, key=lambda e: e["start"])
        if liste != self._liste:
            self._liste = liste
            self.changed.emit()

    eintraege = Property("QVariantList", lambda self: self._liste, notify=changed)
