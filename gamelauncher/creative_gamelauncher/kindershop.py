"""Kinder-App-Shop: Flathub-Katalog, gefiltert auf kindgerechte Apps (ohne Qt).

Kindgerecht heißt hier:
  * die App hat eine Altersangabe (OARS, wie im Gibeon-Software-Shop) und ist danach höchstens ab 12,
  * sie gehört zu Spielen, Lernen oder Malen/Kreativ (keine Systemwerkzeuge, Browser, Chats …),
  * sie steht nicht auf der Sperrliste (u. a. Doom-/Quake-Nachbauten: deren Programme bringen oft
    gar keine Altersangabe mit, die Spiele dazu sind aber ab 18).
Installiert wird nur für das Kinderkonto selbst (flatpak --user): Die Apps tauchen bei den Eltern
nirgends auf, und auch im Startmenü des Kinderkontos nicht – nur als Kachel im Kinder-Launcher.
"""
import gzip
import json
import os
import platform
import re
from pathlib import Path
from xml.etree import ElementTree

ALTER_MAX = int(os.environ.get("CREATIVE_KINDERSHOP_ALTER", "12"))
FLATHUB = "https://dl.flathub.org/repo/flathub.flatpakrepo"
ID = re.compile(r"^[A-Za-z0-9_.-]{3,255}$")
LANG = "{http://www.w3.org/XML/1998/namespace}lang"

# OARS-Angabe → Mindestalter (angelehnt an AppStream, as_content_rating_attribute_to_csm_age)
OARS_ALTER = {
    "violence-cartoon": (3, 4, 6), "violence-fantasy": (3, 7, 8), "violence-realistic": (4, 9, 14),
    "violence-bloodshed": (9, 11, 18), "violence-sexual": (18, 18, 18), "violence-desecration": (13, 15, 18),
    "violence-slavery": (13, 15, 18), "violence-worship": (13, 15, 18),
    "drugs-alcohol": (11, 13, 16), "drugs-narcotics": (12, 14, 16), "drugs-tobacco": (10, 13, 16),
    "sex-nudity": (12, 14, 18), "sex-themes": (13, 14, 18), "sex-prostitution": (18, 18, 18),
    "sex-adultery": (14, 14, 16), "sex-appearance": (13, 14, 16),
    "language-profanity": (8, 11, 14), "language-humor": (3, 8, 14), "language-discrimination": (9, 10, 11),
    "money-gambling": (18, 18, 18), "money-purchasing": (0, 12, 15),
    # Chat mit Fremden, Ortung, Weitergabe von Daten
    "social-chat": (4, 13, 14), "social-audio": (15, 15, 15), "social-contacts": (12, 12, 12),
    "social-info": (0, 13, 15), "social-location": (13, 13, 13),
}
STUFEN = {"mild": 0, "moderate": 1, "intense": 2}

# Bereiche im Kinder-Shop (Freedesktop-Kategorien → Reiter)
BEREICHE = (("spiele", "Spiele", {"Game"}), ("lernen", "Lernen", {"Education", "Science"}),
            ("malen", "Malen und Musik", {"Graphics", "Audio", "Music"}))
NIE = {"System", "Development", "Network", "WebBrowser", "Chat", "InstantMessaging", "Office", "Settings",
       "TerminalEmulator", "FileManager", "PackageManager", "Security"}
SPERRE = re.compile(r"doom|heretic|hexen|quake|wolfenstein|wolf3d|duke ?nukem|eduke|zandronum|odamex|"
                    r"prboom|chex|blood|shadow ?warrior|xonotic|nexuiz|openarena|assault ?cube|urban ?terror|"
                    r"unvanquished|warsow|red ?eclipse|cube ?2|sauerbraten|counter|cs2d|half-?life|xash|"
                    r"postal|horror|zombie|poker|casino|slot", re.I)


def alter(rating):
    """Mindestalter aus {attribut: wert}; None = keine Altersangabe."""
    if rating is None:
        return None
    a = 0
    for attr, wert in rating.items():
        if wert in STUFEN and attr in OARS_ALTER:
            a = max(a, OARS_ALTER[attr][STUFEN[wert]])
    return a


def kindgerecht(app):
    if app.get("alter") is None or app["alter"] > ALTER_MAX:
        return False
    if SPERRE.search(app["id"] + " " + (app.get("name") or "") + " " + (app.get("summary") or "")):
        return False
    cats = set(app.get("categories") or ())
    if cats & NIE:
        return False
    return bereich(cats) is not None


def bereich(cats):
    for key, _name, wanted in BEREICHE:
        if cats & wanted:
            return key
    return None


def appstream_pfade():
    eigen = os.environ.get("CREATIVE_KINDERSHOP_APPSTREAM")
    if eigen:
        yield Path(eigen)
        return
    user_data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    for root in (user_data / "flatpak", Path("/var/lib/flatpak")):
        for name in ("appstream.xml.gz", "appstream.xml"):
            yield root / "appstream/flathub" / platform.machine() / "active" / name


def _text(node, tag):
    fallback = None
    for child in node.findall(tag):
        lang = child.get(LANG)
        if lang in ("de", "de_DE"):
            return (child.text or "").strip()
        if lang is None and fallback is None:
            fallback = (child.text or "").strip()
    return fallback or ""


def katalog():
    """Alle kindgerechten Apps aus dem Flathub-Katalog: [{id, name, summary, icon, alter, bereich}]."""
    for path in appstream_pfade():
        if not path.is_file():
            continue
        icons = path.parent / "icons"
        out = []
        try:
            opener = gzip.open if path.suffix == ".gz" else open
            with opener(path, "rb") as stream:
                for event, node in ElementTree.iterparse(stream, events=("end",)):
                    if node.tag != "component":
                        continue
                    if node.get("type") not in (None, "desktop", "desktop-application"):
                        node.clear()
                        continue
                    app_id = (node.findtext("id") or "").removesuffix(".desktop")
                    rating = None
                    cr = node.find("content_rating")
                    if cr is not None and (cr.get("type") or "").startswith("oars"):
                        rating = {a.get("id"): (a.text or "").strip() for a in cr.findall("content_attribute")}
                    cats = [c.text for c in node.findall("./categories/category") if c.text]
                    icon = ""
                    for el in node.findall("icon"):
                        if el.get("type") == "cached" and el.text:
                            for size in (el.get("width") or "128", "128", "64"):
                                f = icons / f"{size}x{size}" / el.text.strip()
                                if f.is_file():
                                    icon = str(f)
                                    break
                        if icon:
                            break
                    app = {"id": app_id, "name": _text(node, "name") or app_id, "summary": _text(node, "summary"),
                           "categories": cats, "icon": icon, "alter": alter(rating)}
                    node.clear()
                    if ID.fullmatch(app_id) and kindgerecht(app):
                        app["bereich"] = bereich(set(cats))
                        del app["categories"]
                        out.append(app)
        except (OSError, EOFError, ElementTree.ParseError):
            continue
        out.sort(key=lambda a: a["name"].casefold())
        return out
    return []


# ---- Was das Kind installiert hat --------------------------------------------------------------------
def liste_pfad():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "gibeon-kinder" / "apps.json"


def installiert():
    """Im Kinder-Shop installierte Apps: [{id, name, icon}] (so, wie sie beim Installieren hießen)."""
    try:
        data = json.loads(liste_pfad().read_text(encoding="utf-8"))
        return [a for a in data if isinstance(a, dict) and ID.fullmatch(str(a.get("id", "")))]
    except (OSError, ValueError):
        return []


def merken(app, an):
    apps = [a for a in installiert() if a["id"] != app["id"]]
    if an:
        apps.append({"id": app["id"], "name": app.get("name") or app["id"], "icon": app.get("icon") or ""})
    p = liste_pfad()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(apps, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def desktop_ids():
    """Für das Startmenü: diese Apps dort nicht zeigen (nur im Kinder-Launcher)."""
    return {a["id"] + ".desktop" for a in installiert()}


# Befehle (laufen als das Kind selbst – flatpak --user braucht kein Administrator-Passwort)
def befehl_quelle():
    return ["flatpak", "remote-add", "--user", "--if-not-exists", "flathub", FLATHUB]


def befehl_katalog():
    return ["flatpak", "update", "--user", "--appstream", "flathub"]


def befehl_installieren(app_id):
    return ["flatpak", "install", "--user", "-y", "--noninteractive", "flathub", app_id]


def befehl_entfernen(app_id):
    return ["flatpak", "uninstall", "--user", "-y", "--noninteractive", app_id]


def befehl_starten(app_id):
    return ["flatpak", "run", "--user", app_id]
