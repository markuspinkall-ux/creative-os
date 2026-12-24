"""Die Lieder von Christmas Songs – klassische Weihnachtslieder mit gemeinfreien Texten –
und die Auswahl freier Aufnahmen auf Wikimedia Commons.

Die Melodien und Texte sind alle über 100 Jahre alt (gemeinfrei). Aufnahmen werden nur
genommen, wenn Commons sie als gemeinfrei (Public Domain, CC0) oder unter CC BY / CC BY-SA
führt – Künstler und Lizenz zeigt das Programm beim Abspielen an.
"""
import html
import json
import re
import unicodedata
from urllib.parse import urlencode

API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "GibeonChristmasSongs/1.0 (Gibeon OS; https://github.com/markuspinkall-ux/creative-os)"

# id, Titel, Herkunft, Suchbegriffe auf Commons, Stichwörter (alle Wörter einer Gruppe müssen im
# Dateinamen stehen), Liedtext der ersten Strophe
LIEDER = [
    ("stille-nacht", "Stille Nacht", "Franz Xaver Gruber · 1818",
     ["Stille Nacht", "Silent Night"], [["stille", "nacht"], ["silent", "night"]],
     "Stille Nacht, heilige Nacht,\nAlles schläft; einsam wacht\nNur das traute hochheilige Paar.\n"
     "Holder Knabe im lockigen Haar,\nSchlaf in himmlischer Ruh!\nSchlaf in himmlischer Ruh!"),
    ("o-tannenbaum", "O Tannenbaum", "Ernst Anschütz · 1824",
     ["O Tannenbaum", "O Christmas Tree"], [["tannenbaum"], ["christmas", "tree"]],
     "O Tannenbaum, o Tannenbaum,\nWie treu sind deine Blätter!\nDu grünst nicht nur zur Sommerzeit,\n"
     "Nein, auch im Winter, wenn es schneit.\nO Tannenbaum, o Tannenbaum,\nWie treu sind deine Blätter!"),
    ("o-du-froehliche", "O du fröhliche", "Johannes Daniel Falk · 1816",
     ["O du fröhliche"], [["du", "frohliche"], ["du", "froehliche"]],
     "O du fröhliche, o du selige,\nGnadenbringende Weihnachtszeit!\nWelt ging verloren,\n"
     "Christ ist geboren:\nFreue, freue dich, o Christenheit!"),
    ("leise-rieselt", "Leise rieselt der Schnee", "Eduard Ebel · 1895",
     ["Leise rieselt der Schnee"], [["leise", "rieselt"]],
     "Leise rieselt der Schnee,\nStill und starr ruht der See,\nWeihnachtlich glänzet der Wald:\n"
     "Freue dich, Christkind kommt bald!"),
    ("alle-jahre", "Alle Jahre wieder", "Wilhelm Hey · 1837",
     ["Alle Jahre wieder"], [["alle", "jahre", "wieder"]],
     "Alle Jahre wieder\nKommt das Christuskind\nAuf die Erde nieder,\nWo wir Menschen sind."),
    ("kling-gloeckchen", "Kling, Glöckchen", "Karl Enslin · 1854",
     ["Kling Glöckchen"], [["kling", "glockchen"], ["kling", "gloeckchen"]],
     "Kling, Glöckchen, klingelingeling,\nKling, Glöckchen, kling!\nLasst mich ein, ihr Kinder,\n"
     "Ist so kalt der Winter,\nÖffnet mir die Türen,\nLasst mich nicht erfrieren!\n"
     "Kling, Glöckchen, klingelingeling,\nKling, Glöckchen, kling!"),
    ("es-ist-ein-ros", "Es ist ein Ros entsprungen", "Michael Praetorius · 1609",
     ["Es ist ein Ros entsprungen", "Lo, How a Rose"], [["ros", "entsprungen"], ["rose", "blooming"]],
     "Es ist ein Ros entsprungen\nAus einer Wurzel zart,\nWie uns die Alten sungen,\n"
     "Von Jesse kam die Art\nUnd hat ein Blümlein bracht\nMitten im kalten Winter\nWohl zu der halben Nacht."),
    ("ihr-kinderlein", "Ihr Kinderlein, kommet", "Christoph von Schmid · 1798",
     ["Ihr Kinderlein kommet"], [["kinderlein", "kommet"]],
     "Ihr Kinderlein, kommet, o kommet doch all!\nZur Krippe her kommet in Bethlehems Stall\n"
     "Und seht, was in dieser hochheiligen Nacht\nDer Vater im Himmel für Freude uns macht."),
    ("jingle-bells", "Jingle Bells", "James Lord Pierpont · 1857",
     ["Jingle Bells"], [["jingle", "bells"]],
     "Dashing through the snow\nIn a one-horse open sleigh,\nO'er the fields we go,\nLaughing all the way.\n\n"
     "Jingle bells, jingle bells,\nJingle all the way!\nOh, what fun it is to ride\nIn a one-horse open sleigh!"),
    ("deck-the-halls", "Deck the Halls", "Wales · 18. Jh.",
     ["Deck the Halls"], [["deck", "halls"], ["deck", "hall"]],
     "Deck the halls with boughs of holly,\nFa la la la la, la la la la.\n'Tis the season to be jolly,\n"
     "Fa la la la la, la la la la."),
    ("we-wish-you", "We Wish You a Merry Christmas", "England · 16. Jh.",
     ["We Wish You a Merry Christmas"], [["wish", "merry", "christmas"]],
     "We wish you a Merry Christmas,\nWe wish you a Merry Christmas,\nWe wish you a Merry Christmas\n"
     "And a Happy New Year!"),
    ("joy-to-the-world", "Joy to the World", "Isaac Watts · 1719",
     ["Joy to the World"], [["joy", "world"]],
     "Joy to the world, the Lord is come!\nLet earth receive her King;\nLet every heart prepare Him room,\n"
     "And heaven and nature sing,\nAnd heaven and nature sing,\nAnd heaven, and heaven, and nature sing."),
]

ERLAUBTE_TYPEN = {"audio/ogg", "application/ogg", "audio/mpeg", "audio/mp3", "audio/flac", "audio/x-flac",
                  "audio/wav", "audio/x-wav", "audio/opus", "audio/webm"}
LIZENZ_OK = re.compile(r"(public\s*domain|^pd\b|^pd-|cc0|cc[ -]by[ -]\d|cc[ -]by-sa[ -]\d|^cc[ -]by(-sa)?$)", re.I)
GUT = re.compile(r"(chor|choir|chorus|band|orchest|ensemble|singers|sergeants|quartet|quartett|organ|orgel|kapelle)")
SCHLECHT = re.compile(r"(midi|synth|8.?bit|chiptune|ringtone|klingelton|karaoke instrumental|demo|test)")
MIN_BYTES, MAX_BYTES = 200_000, 40_000_000


def falten(text):
    """Kleinschreibung, Umlaute vereinfacht, nur Buchstaben/Ziffern: „Glöckchen“ → „glockchen“."""
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def lied_nach_id(lied_id):
    return next((l for l in LIEDER if l[0] == lied_id), None)


def such_url(begriff, anzahl=30):
    """Commons-Abfrage: Audiodateien zum Begriff, mit Adresse, Typ, Größe und Lizenzangaben."""
    return API + "?" + urlencode({
        "action": "query", "format": "json", "formatversion": "2",
        "generator": "search", "gsrsearch": f"{begriff} filetype:audio", "gsrnamespace": "6", "gsrlimit": str(anzahl),
        "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata",
        "iiextmetadatafilter": "LicenseShortName|Artist|Credit|UsageTerms|AttributionRequired",
    })


def _meta(ii, key):
    v = (ii.get("extmetadata") or {}).get(key, {}).get("value", "")
    return html.unescape(re.sub(r"<[^>]+>", "", str(v))).strip()


def kandidaten(antwort, lied):
    """Aus einer Commons-Antwort die passenden freien Aufnahmen, die beste zuerst."""
    if isinstance(antwort, (str, bytes)):
        antwort = json.loads(antwort)
    stichwoerter = lied[4]
    gefunden = []
    for seite in ((antwort or {}).get("query") or {}).get("pages", []):
        titel = seite.get("title", "")
        infos = seite.get("imageinfo") or []
        if not infos:
            continue
        ii = infos[0]
        name = falten(re.sub(r"^(File|Datei):", "", titel))
        woerter = set(name.split())
        if not any(all(w in woerter or w in name for w in gruppe) for gruppe in stichwoerter):
            continue
        mime = (ii.get("mime") or "").lower()
        groesse = int(ii.get("size") or 0)
        lizenz = _meta(ii, "LicenseShortName")
        if mime not in ERLAUBTE_TYPEN or not (MIN_BYTES <= groesse <= MAX_BYTES):
            continue
        if not LIZENZ_OK.search(lizenz) or re.search(r"\b(nc|nd)\b", lizenz.lower().replace("-", " ")):
            continue
        punkte = 0
        if "freie kirchenmusik" in name or "mitsingen" in name:
            punkte += 4
        if GUT.search(name):
            punkte += 3
        if SCHLECHT.search(name):
            punkte -= 4
        if groesse > 1_000_000:
            punkte += 1
        kuenstler = _meta(ii, "Artist") or _meta(ii, "Credit") or "unbekannt"
        gefunden.append({
            "titel": titel, "url": ii.get("url", ""), "seite": ii.get("descriptionurl", ""), "mime": mime,
            "groesse": groesse, "lizenz": lizenz, "kuenstler": kuenstler[:120], "punkte": punkte,
        })
    gefunden.sort(key=lambda k: (-k["punkte"], -k["groesse"]))
    doppelt, eindeutig = set(), []
    for k in gefunden:
        if k["url"] and k["url"] not in doppelt:
            doppelt.add(k["url"])
            eindeutig.append(k)
    return eindeutig


def endung(kandidat):
    url = kandidat.get("url", "").split("?")[0]
    m = re.search(r"\.(ogg|oga|opus|mp3|flac|wav|webm)$", url, re.I)
    return m.group(1).lower() if m else "ogg"


def rollen(anzahl, index):
    """Was ein Monitor zeigt: links die Liste, in der Mitte der Player, rechts der Liedtext.
    Ein Monitor: alles zusammen; zwei: Liste | Player + Liedtext; ab vier: außen nur das Dorf."""
    if anzahl <= 1:
        return {"liste": True, "player": True, "text": True}
    if anzahl == 2:
        return {"liste": index == 0, "player": index == 1, "text": index == 1}
    mitte = anzahl // 2
    return {"liste": index == mitte - 1, "player": index == mitte, "text": index == mitte + 1}
