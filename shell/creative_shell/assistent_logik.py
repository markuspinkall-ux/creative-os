"""Gibeon – der Sprachassistent: Was hat man gesagt, und was ist zu tun?

Ohne Qt und ohne Mikrofon, damit es sich gut prüfen lässt:
- weckwort(): Fängt der Satz mit „Gibeon“ an (die Spracherkennung hört auch „Gideon“, „Gibbon“ …)?
- verstehen(): Befehl (Webseite, Laufwerk, Ordner, Programm, Uhrzeit, Termin, Stopp) – oder eine Frage
  für Qwen 4 (art „frage“).
- datum_aus()/zeit_aus(): „am nächsten Samstag“, „morgen“, „am 24.12.“, „um 14 Uhr“, „um halb drei“ …
"""
# Gibeon spricht (vorerst) nur Deutsch – Spracherkennung und Stimme sind deutsch. Darum werden die
# gesprochenen Sätze bewusst nicht übersetzt.
def _de(text, **values):  # noqa: E302
    return text.format(**values) if values else text

import datetime as dt
import re
import unicodedata

# ---- Weckwort ------------------------------------------------------------------------------------
WECKWOERTER = {"gibeon", "gideon", "gibbon", "gibon", "giben", "gibbeon", "gibion", "gibeonn", "kibeon", "gibeom",
               "giveon", "jibeon", "dschibeon", "gebeon", "gibbion", "gimbeon", "gibeo", "gibbeon", "gideons"}
ANREDE = {"hey", "hei", "hallo", "ok", "okay", "he", "hi", "na"}


def _ohne_akzente(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _abstand(a, b):
    """Levenshtein-Abstand (kurze Wörter)."""
    vor = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        jetzt = [i]
        for j, cb in enumerate(b, 1):
            jetzt.append(min(vor[j] + 1, jetzt[j - 1] + 1, vor[j - 1] + (ca != cb)))
        vor = jetzt
    return vor[-1]


def _ist_weckwort(wort):
    w = _ohne_akzente(wort.lower()).strip(".,!?;:'\"„“")
    return w in WECKWOERTER or (len(w) >= 5 and _abstand(w, "gibeon") <= 2 and w[0] in "gjkd")


def weckwort(text):
    """→ (angesprochen, Rest ohne Weckwort). „Hey Gibeon, öffne YouTube“ → (True, „öffne YouTube“)."""
    woerter = (text or "").strip().split()
    for i, w in enumerate(woerter[:3]):
        if _ist_weckwort(w):
            if all(_ohne_akzente(x.lower()).strip(".,!?") in ANREDE for x in woerter[:i]):
                return True, " ".join(woerter[i + 1:]).strip(" ,.!?")
        if _ohne_akzente(w.lower()).strip(".,!?") not in ANREDE:
            break
    return False, (text or "").strip()


def norm(text):
    """klein, ohne Satzzeichen am Rand, mehrfache Leerzeichen weg – Umlaute bleiben."""
    t = (text or "").lower().replace("ß", "ss")
    t = re.sub(r"[„“\"'!?;]", " ", t)
    t = re.sub(r"(?<!\d)[.,](?!\d)", " ", t)
    return " ".join(t.split())


# ---- Datum und Uhrzeit ---------------------------------------------------------------------------
WOCHENTAGE = {"montag": 0, "dienstag": 1, "mittwoch": 2, "donnerstag": 3, "freitag": 4, "samstag": 5, "sonnabend": 5,
              "sonntag": 6}
MONATE = {"januar": 1, "jänner": 1, "februar": 2, "märz": 3, "maerz": 3, "april": 4, "mai": 5, "juni": 6, "juli": 7,
          "august": 8, "september": 9, "oktober": 10, "november": 11, "dezember": 12}
ZAHLWOERTER = {"eins": 1, "ein": 1, "eine": 1, "einem": 1, "einen": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "fuenf": 5,
               "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "elf": 11, "zwölf": 12, "zwoelf": 12,
               "dreizehn": 13, "vierzehn": 14, "fünfzehn": 15, "sechzehn": 16, "siebzehn": 17, "achtzehn": 18,
               "neunzehn": 19, "zwanzig": 20, "einundzwanzig": 21, "zweiundzwanzig": 22, "dreiundzwanzig": 23}
_ZAHL = r"(\d{1,2}|" + "|".join(sorted(ZAHLWOERTER, key=len, reverse=True)) + r")"


def _zahl(s):
    return int(s) if s.isdigit() else ZAHLWOERTER.get(s)


def datum_aus(text, heute):
    """→ (datum oder None, Text ohne die Datumsangabe). text: norm()-Text."""
    t = " " + text + " "
    regeln = [
        (r" (?:am |für )?übermorgen ", lambda m: heute + dt.timedelta(days=2)),
        (r" (?:am |für )?morgen ", lambda m: heute + dt.timedelta(days=1)),
        (r" (?:für )?heute ", lambda m: heute),
        (r" in " + _ZAHL + r" (?:tagen|tag) ", lambda m: heute + dt.timedelta(days=_zahl(m.group(1)) or 0)),
        (r" in (?:einer|1) woche ", lambda m: heute + dt.timedelta(days=7)),
        (r" (?:am |für |den )?(\d{1,2})\.(\d{1,2})\.?(\d{2,4})? ", lambda m: _tag_monat(heute, int(m.group(1)), int(m.group(2)), m.group(3))),
        (r" (?:am |für |den )?(\d{1,2})\.? (" + "|".join(MONATE) + r")(?: (\d{4}))? ",
         lambda m: _tag_monat(heute, int(m.group(1)), MONATE[m.group(2)], m.group(3))),
        (r" (?:am |für |den )?(nächsten|naechsten|kommenden|diesen|übernächsten) (" + "|".join(WOCHENTAGE) + r") ",
         lambda m: _wochentag(heute, WOCHENTAGE[m.group(2)], m.group(1))),
        (r" (?:am |für )?(" + "|".join(WOCHENTAGE) + r") ", lambda m: _wochentag(heute, WOCHENTAGE[m.group(1)], "")),
    ]
    for muster, fn in regeln:
        m = re.search(muster, t)
        if m:
            try:
                d = fn(m)
            except ValueError:
                continue
            if d:
                rest = (t[:m.start()] + " " + t[m.end():]).strip()
                return d, " ".join(rest.split())
    return None, text


def _tag_monat(heute, tag, monat, jahr):
    if jahr:
        j = int(jahr)
        j = j + 2000 if j < 100 else j
        return dt.date(j, monat, tag)
    d = dt.date(heute.year, monat, tag)
    return d if d >= heute else dt.date(heute.year + 1, monat, tag)


def _wochentag(heute, wtag, art):
    """„Samstag“/„diesen Samstag“: der nächste Samstag ab heute (heute zählt nicht).
    „nächsten Samstag“: ebenso – so meinen es die meisten. „übernächsten“: eine Woche später."""
    tage = (wtag - heute.weekday()) % 7 or 7
    if art == "übernächsten":
        tage += 7
    return heute + dt.timedelta(days=tage)


def zeit_aus(text):
    """→ ((stunde, minute) oder None, Text ohne die Zeitangabe). „um 14 Uhr“, „um 14:30“, „um halb drei“,
    „um viertel nach acht“, „um 9 uhr morgens“. Ohne Tageszeit gelten 1–7 Uhr als Nachmittag."""
    t = " " + text + " "
    tageszeit = re.search(r" (morgens|früh|vormittags|mittags|nachmittags|abends|nachts) ", t)
    zeit = None
    regeln = [
        (r" um (\d{1,2})[:.](\d{2})(?: uhr)? ", lambda m: (int(m.group(1)), int(m.group(2)))),
        (r" um " + _ZAHL + r" uhr " + _ZAHL + r" ", lambda m: (_zahl(m.group(1)), _zahl(m.group(2)))),
        (r" um halb " + _ZAHL + r" ", lambda m: ((_zahl(m.group(1)) - 1) % 24, 30)),
        (r" um viertel nach " + _ZAHL + r" ", lambda m: (_zahl(m.group(1)), 15)),
        (r" um viertel vor " + _ZAHL + r" ", lambda m: ((_zahl(m.group(1)) - 1) % 24, 45)),
        (r" um " + _ZAHL + r"(?: uhr)? ", lambda m: (_zahl(m.group(1)), 0)),
    ]
    for muster, fn in regeln:
        m = re.search(muster, t)
        if m:
            h, mi = fn(m)
            if h is None or mi is None or not (0 <= h <= 24 and 0 <= mi < 60):
                continue
            zeit = (h % 24, mi)
            t = t[:m.start()] + " " + t[m.end():]
            break
    if zeit:
        h, mi = zeit
        art = tageszeit.group(1) if tageszeit else ""
        if art in ("nachmittags", "abends") and h < 12:
            h += 12
        elif art == "nachts" and 6 <= h < 12:
            h += 12
        elif not art and 1 <= h <= 7:
            h += 12
        zeit = (h, mi)
        if tageszeit:
            t = t.replace(" " + art + " ", " ", 1)
    return zeit, " ".join(t.split())


def datum_text(d, heute):
    tage = (d - heute).days
    namen = [_de("Montag"), _de("Dienstag"), _de("Mittwoch"), _de("Donnerstag"), _de("Freitag"), _de("Samstag"), _de("Sonntag")]
    monate = [_de("Januar"), _de("Februar"), _de("März"), _de("April"), _de("Mai"), _de("Juni"), _de("Juli"), _de("August"),
              _de("September"), _de("Oktober"), _de("November"), _de("Dezember")]
    lang = f"{namen[d.weekday()]}, {d.day}. {monate[d.month - 1]}"
    if tage == 0:
        return _de("heute")
    if tage == 1:
        return _de("morgen") + f" ({lang})"
    return lang


def zeit_text(h, m):
    return _de("{h} Uhr", h=h) if m == 0 else f"{h}:{m:02d} " + _de("Uhr")


# ---- Termine -------------------------------------------------------------------------------------
TERMIN = re.compile(r"(\btermin\w*|\w+termin\b|\beintrag\b|\berinnerung\b|\bverabredung\b)")
EINTRAGEN = re.compile(r"\b(eintragen|trag\w*|notier\w*|speicher\w*|leg\w* .*an|anlegen|mach\w* .*termin|"
                       r"plan\w*|setz\w*|erstell\w*|hinzufüg\w*)\b")
LOESCHEN = re.compile(r"\b(lösch\w*|loesch\w*|entfern\w*|streich\w*|absag\w*|sag\w* .*ab|stornier\w*)\b")
_FUELL_TERMIN = re.compile(
    r"\b(bitte|mir|mal|einen|ein|eine|den|die|das|meinen|meine|termin|termine|eintrag|eintragen|trag|trage|ein|"
    r"in den kalender|in meinen kalender|im kalender|kalender|notier\w*|speicher\w*|anlegen|leg\w*|an|mach\w*|"
    r"setz\w*|erstell\w*|plan\w*|hinzufüg\w*|ich habe|ich hab|habe|hab|für|um|uhr|am|kannst du|könntest du|du|dir|"
    r"bitte)\b")


def termin_titel(text):
    """„ein termin beim zahnarzt“ → „Zahnarzt“; „friseur termin“ → „Friseur“."""
    m = re.search(r"\b(?:beim|bei der|bei dem|bei|mit|zum|zur|für)\s+(.+)$", text)
    roh = m.group(1) if m else _FUELL_TERMIN.sub(" ", text)
    roh = re.sub(r"\b(der|die|das|dem|den|einem|einer|ein|eine|meinem|meiner|meinen)\b", " ", roh)
    roh = re.sub(r"[-\s]*termin\b", " ", roh)
    worte = [w for w in roh.split() if w not in ("bitte", "ein", "eintragen", "trag", "an", "uhr", "termin", "dir", "mir")]
    titel = " ".join(worte).strip(" ,.-")
    return (titel[:1].upper() + titel[1:]) if titel else _de("Termin")


# ---- Webseiten, Ordner -----------------------------------------------------------------------------
SEITEN = {
    "youtube": "https://www.youtube.com", "you tube": "https://www.youtube.com", "google": "https://www.google.de",
    "wikipedia": "https://de.wikipedia.org", "netflix": "https://www.netflix.com", "amazon": "https://www.amazon.de",
    "ebay": "https://www.ebay.de", "twitch": "https://www.twitch.tv", "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com", "gmail": "https://mail.google.com", "google mail": "https://mail.google.com",
    "google maps": "https://maps.google.de", "maps": "https://maps.google.de", "karte": "https://maps.google.de",
    "spotify": "https://open.spotify.com", "github": "https://github.com", "reddit": "https://www.reddit.com",
    "tagesschau": "https://www.tagesschau.de", "wetter": "https://www.wetter.com", "chefkoch": "https://www.chefkoch.de",
    "disney plus": "https://www.disneyplus.com", "disney": "https://www.disneyplus.com", "prime video": "https://www.primevideo.com",
    "zdf": "https://www.zdf.de", "ard": "https://www.ardmediathek.de", "x": "https://x.com", "twitter": "https://x.com",
    "tiktok": "https://www.tiktok.com", "whatsapp web": "https://web.whatsapp.com", "chat gpt": "https://chatgpt.com",
    "chatgpt": "https://chatgpt.com", "claude": "https://claude.ai", "kleinanzeigen": "https://www.kleinanzeigen.de",
}
ANZEIGE = {"youtube": "YouTube", "you tube": "YouTube", "github": "GitHub", "gmail": "Gmail", "tiktok": "TikTok",
           "chatgpt": "ChatGPT", "chat gpt": "ChatGPT", "ebay": "eBay", "zdf": "ZDF", "ard": "ARD Mediathek",
           "x": "X", "google maps": "Google Maps", "maps": "Google Maps", "karte": "Google Maps"}
ORDNER = {
    "downloads": "DOWNLOAD", "download": "DOWNLOAD", "bilder": "PICTURES", "fotos": "PICTURES",
    "dokumente": "DOCUMENTS", "musik": "MUSIC", "videos": "VIDEOS", "filme": "VIDEOS", "schreibtisch": "DESKTOP",
    "desktop": "DESKTOP", "persönlichen ordner": "HOME", "persönlicher ordner": "HOME", "home": "HOME",
    "papierkorb": "TRASH",
}
OEFFNEN = re.compile(r"^(?:kannst du |könntest du |würdest du )?(?:mir )?(?:bitte )?"
                     r"(?:öffne|oeffne|öffnen|starte|starten|start|zeig|zeige|zeigen|geh auf|gehe auf|geh zu|gehe zu|"
                     r"mach|mache|ruf|rufe|lade|spiel|spiele)\b\s*(.*)$")
_FUELL_ZIEL = re.compile(r"^(?:mir |bitte |doch |mal |schnell )*(?:den |die |das |dem |der |meine |meinen |mein |"
                         r"meiner |einen |eine )?(.*?)(?: bitte| auf| mal| an)*$")
STOPP = re.compile(r"^(stopp|stop|halt|ruhe|sei still|still|hör auf|hoer auf|aufhören|schweig|danke das reicht|"
                   r"das reicht|abbrechen|pause)$")
SCHLAF = re.compile(r"^(schlaf|geh schlafen|aus|ausschalten|tschüss|tschuess|bis später|gute nacht|"
                    r"hör auf zuzuhören|du kannst aufhören)$")
UHRZEIT = re.compile(r"\b(wie spät|wieviel uhr|wie viel uhr|uhrzeit)\b")
DATUM = re.compile(r"\b(welcher tag|welches datum|der wievielte|den wievielten|welchen tag haben|datum)\b")


def _finde(name, liste, schwelle=0.34):
    """Unscharfe Suche: [(anzeigename, wert, [weitere namen])] → bester wert oder None."""
    n = norm(name)
    if not n:
        return None
    best, best_wert = None, 1.0
    for anzeige, wert, weitere in liste:
        for kand in [anzeige] + list(weitere or []):
            k = norm(kand)
            if not k:
                continue
            if n == k:
                return wert
            if len(n) >= 4 and (k.startswith(n) or n in k.split()):
                rel = 0.05
            else:
                rel = _abstand(n, k) / max(len(n), len(k))
            if rel < best_wert:
                best, best_wert = wert, rel
    return best if best_wert <= schwelle else None


def verstehen(text, kontext=None):
    """→ {"art": …} – siehe Modulkopf. kontext: {"heute": date, "laufwerke": [(name, pfad)],
    "apps": [(name, desktop_id, [stichwörter])]}."""
    kontext = kontext or {}
    heute = kontext.get("heute") or dt.date.today()
    t = norm(text)
    if not t:
        return {"art": "leer"}
    if STOPP.match(t):
        return {"art": "stopp"}
    if SCHLAF.match(t):
        return {"art": "aus"}

    # --- Termine ---
    eintragen_satz = re.search(r"\b(trag\w*|schreib\w*)\b.*\bein$", t) or re.search(r"\b(eintragen|notier\w*)\b", t)
    if TERMIN.search(t) or eintragen_satz or (LOESCHEN.search(t) and re.search(r"\b(am|morgen|heute|übermorgen)\b", t)):
        datum, rest = datum_aus(t, heute)
        zeit, rest = zeit_aus(rest)
        if re.search(r"\b(welche|was|habe ich|hab ich|zeig\w*|stehen|gibt es|sag mir)\b", t) and not EINTRAGEN.search(t) \
                and not LOESCHEN.search(t):
            return {"art": "termine_sagen", "datum": datum}
        if LOESCHEN.search(t):
            alle = bool(re.search(r"\b(alle|sämtliche|saemtliche)\b", t))
            rest2 = LOESCHEN.sub(" ", rest)
            if alle:
                rest2 = re.sub(r"\b(alle|sämtliche|saemtliche|meine|die)\b", " ", rest2)
            titel = termin_titel(rest2)
            return {"art": "termin_loeschen", "datum": datum, "zeit": zeit, "alle": alle,
                    "titel": "" if titel == _de("Termin") else titel}
        if EINTRAGEN.search(t) or datum or zeit:
            if not datum:
                return {"art": "sagen", "text": _de("Für welchen Tag soll ich den Termin eintragen?")}
            titel = termin_titel(EINTRAGEN.sub(" ", rest))
            return {"art": "termin_neu", "datum": datum, "zeit": zeit, "titel": titel}
    if re.search(r"\btermine?\b", t) and re.search(r"\b(welche|was|habe ich|hab ich|zeig|stehen|gibt es)\b", t):
        if True:
            datum, _ = datum_aus(t, heute)
            return {"art": "termine_sagen", "datum": datum}

    if re.fullmatch(r"(was steht|was habe ich|was hab ich|was ist)( \w+)* (an|vor|geplant)", t) or \
            re.fullmatch(r"(was steht|was habe ich|was hab ich) (heute|morgen|übermorgen|am \w+)( \w+)?( an| vor)?", t):
        datum, _ = datum_aus(t, heute)
        return {"art": "termine_sagen", "datum": datum}

    # --- Uhrzeit, Datum ---
    if UHRZEIT.search(t):
        return {"art": "uhrzeit"}
    if DATUM.search(t) and not OEFFNEN.match(t):
        return {"art": "datum"}

    # --- öffnen ---
    m = OEFFNEN.match(t)
    if m:
        ziel = _FUELL_ZIEL.match(m.group(1).strip()).group(1).strip()
        ziel = re.sub(r"\b(im browser|in firefox|im internet|webseite|website|seite)\b", " ", ziel).strip()
        ziel = " ".join(ziel.split())
        if not ziel:
            return {"art": "frage", "text": text}
        # Webadresse („tagesschau punkt de“)
        adr = re.sub(r"\s*punkt\s*", ".", ziel).replace(" ", "")
        if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)*\.(de|com|org|net|eu|at|ch|tv|io|info)", adr):
            return {"art": "url", "url": "https://" + adr, "name": adr}
        for name, url in sorted(SEITEN.items(), key=lambda kv: -len(kv[0])):
            if ziel == name or ziel in (name + " seite",) or re.fullmatch(re.escape(name) + r"( com| de)?", ziel):
                return {"art": "url", "url": url, "name": ANZEIGE.get(name, name.title() if len(name) > 3 else name.upper())}
        # Festplatte / Laufwerk / USB-Stick
        lw = re.match(r"^(?:festplatte|platte|laufwerk|partition|usb stick|usb-stick|stick|speicher)\s+(.+)$", ziel) \
            or re.match(r"^(.+?)\s+(?:festplatte|platte|laufwerk)$", ziel)
        if lw:
            pfad = _finde(lw.group(1), [(n, p, []) for n, p in kontext.get("laufwerke", [])])
            if pfad:
                name = next(n for n, p in kontext.get("laufwerke", []) if p == pfad)
                return {"art": "ordner", "pfad": pfad, "name": name}
            return {"art": "sagen", "text": _de("Ich finde keine Festplatte mit dem Namen „{name}“.", name=lw.group(1))}
        ordner = ziel.replace("ordner ", "").replace(" ordner", "")
        if ordner in ORDNER:
            return {"art": "xdg", "ordner": ORDNER[ordner], "name": ordner.title()}
        # Laufwerk auch ohne das Wort „Festplatte“, wenn der Name genau passt
        for n, p in kontext.get("laufwerke", []):
            if norm(n) == ziel:
                return {"art": "ordner", "pfad": p, "name": n}
        app = _finde(ziel, kontext.get("apps", []))
        if app:
            name = next(a[0] for a in kontext.get("apps", []) if a[1] == app)
            return {"art": "app", "desktop": app, "name": name}
        if " " not in ziel and len(ziel) >= 3:
            return {"art": "sagen", "text": _de("Ich habe kein Programm und keine Seite mit dem Namen „{name}“ gefunden.", name=ziel)}
    return {"art": "frage", "text": text.strip()}
