"""Eigene Ordnung im Startmenü (Startmenü-Editor: Strg + Rechtsklick im Startmenü).

Gespeichert in shell.json unter „startMenuLayout“:

    {"kategorien": ["Internet", …, "Meine Spiele", "Sonstige"],   # None/fehlt = Standard-Reihenfolge
     "zuordnung":  {"steam.desktop": "Meine Spiele", …},           # App → Kategorie (statt der automatischen)
     "ordner":     [{"id": "o1", "name": "Emulatoren", "kategorie": "Spiele",
                     "apps": ["retroarch.desktop", …]}],
     "reihenfolge": {"Spiele": ["steam.desktop", "ordner-1", …]}}  # eigene Reihenfolge in einer Kategorie
                                                                   # (Eintrag gedrückt halten und ziehen)

„Sonstige“ gibt es immer: Apps, deren Kategorie gelöscht wurde, landen dort.
"""
import re

SONSTIGE = "Sonstige"
MAX_NAME = 40


def leer():
    return {"kategorien": None, "zuordnung": {}, "ordner": [], "reihenfolge": {}}


def lade(roh):
    """Gespeicherten Wert prüfen und auf eine saubere Form bringen (kaputte Einträge fallen weg)."""
    lay = leer()
    if not isinstance(roh, dict):
        return lay
    kat = roh.get("kategorien")
    if isinstance(kat, list):
        namen = []
        for k in kat:
            if isinstance(k, str) and k.strip() and k.strip() not in namen:
                namen.append(k.strip()[:MAX_NAME])
        lay["kategorien"] = namen or None
    zu = roh.get("zuordnung")
    if isinstance(zu, dict):
        lay["zuordnung"] = {d: k for d, k in zu.items() if isinstance(d, str) and isinstance(k, str) and k}
    rf = roh.get("reihenfolge")
    if isinstance(rf, dict):
        for k, ids in rf.items():
            if isinstance(k, str) and isinstance(ids, list):
                sauber = list(dict.fromkeys(i for i in ids if isinstance(i, str)))
                if sauber:
                    lay["reihenfolge"][k] = sauber
    gesehen = set()
    for o in roh.get("ordner") or []:
        if not isinstance(o, dict) or not isinstance(o.get("id"), str) or o["id"] in gesehen:
            continue
        gesehen.add(o["id"])
        apps = [a for a in o.get("apps") or [] if isinstance(a, str)]
        lay["ordner"].append({"id": o["id"], "name": str(o.get("name") or "Ordner")[:MAX_NAME],
                              "kategorie": str(o.get("kategorie") or SONSTIGE), "apps": apps})
    return lay


def kategorien(lay, standard):
    """Alle Kategorien in Reihenfolge – „Sonstige“ ist immer dabei (am Ende, falls nicht verschoben)."""
    liste = list(lay["kategorien"]) if lay["kategorien"] else list(standard)
    if SONSTIGE not in liste:
        liste.append(SONSTIGE)
    return liste


def kategorie(lay, desktop_id, automatisch, liste):
    """Kategorie einer App: eigene Zuordnung vor der automatischen; gelöschte Kategorien → Sonstige.
    Liegt die App in einem Ordner, gilt die Kategorie des Ordners."""
    o = ordner_von(lay, desktop_id)
    k = o["kategorie"] if o else lay["zuordnung"].get(desktop_id, automatisch)
    return k if k in liste else SONSTIGE


def rang(lay, kat, desktop_id):
    """Platz in der eigenen Reihenfolge der Kategorie – None, wenn noch nicht von Hand sortiert."""
    ids = lay.get("reihenfolge", {}).get(kat) or []
    return ids.index(desktop_id) if desktop_id in ids else None


def einreihen(lay, kat, ids, desktop_id, ziel_id, dahinter=False):
    """desktop_id vor (oder hinter) ziel_id stellen. ids: die Einträge der Kategorie, wie sie gerade stehen.
    Gespeichert wird die ganze Reihenfolge der Kategorie, damit sie auch beim nächsten Start so bleibt."""
    ids = [i for i in ids if i != desktop_id]
    if desktop_id == ziel_id or ziel_id not in ids:
        raise ValueError("Nur innerhalb derselben Kategorie verschiebbar.")
    ids.insert(ids.index(ziel_id) + (1 if dahinter else 0), desktop_id)
    lay.setdefault("reihenfolge", {})[kat] = ids


def ordner_von(lay, desktop_id):
    return next((o for o in lay["ordner"] if desktop_id in o["apps"]), None)


def ordner(lay, ordner_id):
    return next((o for o in lay["ordner"] if o["id"] == ordner_id), None)


def _name(name):
    name = re.sub(r"\s+", " ", str(name or "")).strip()
    if not name:
        raise ValueError("Bitte einen Namen eingeben.")
    return name[:MAX_NAME]


# ---- Kategorien -----------------------------------------------------------------------------
def neue_kategorie(lay, standard, name):
    name = _name(name)
    liste = kategorien(lay, standard)
    if name in liste:
        raise ValueError("Diese Kategorie gibt es schon.")
    liste.insert(liste.index(SONSTIGE) if liste[-1] == SONSTIGE else len(liste), name)
    lay["kategorien"] = liste
    return name


def kategorie_umbenennen(lay, standard, alt, neu, effektiv):
    """effektiv: {desktop_id: aktuelle Kategorie} aller Apps – deren Zuordnung zieht mit um."""
    neu = _name(neu)
    liste = kategorien(lay, standard)
    if alt not in liste:
        raise ValueError("Diese Kategorie gibt es nicht.")
    if alt == SONSTIGE:
        raise ValueError("„Sonstige“ lässt sich nicht umbenennen.")
    if neu == alt:
        return neu
    if neu in liste:
        raise ValueError("Diese Kategorie gibt es schon.")
    for d, k in effektiv.items():
        if k == alt and not ordner_von(lay, d):
            lay["zuordnung"][d] = neu
    for o in lay["ordner"]:
        if o["kategorie"] == alt:
            o["kategorie"] = neu
    liste[liste.index(alt)] = neu
    lay["kategorien"] = liste
    rf = lay.setdefault("reihenfolge", {})
    if alt in rf:
        rf[neu] = rf.pop(alt)
    return neu


def kategorie_loeschen(lay, standard, name, effektiv):
    """Die Apps (und Ordner) der Kategorie wandern nach „Sonstige“ – gelöscht wird keine App."""
    liste = kategorien(lay, standard)
    if name == SONSTIGE:
        raise ValueError("„Sonstige“ lässt sich nicht löschen.")
    if name not in liste:
        return
    for d, k in effektiv.items():
        if k == name and not ordner_von(lay, d):
            lay["zuordnung"][d] = SONSTIGE
    for o in lay["ordner"]:
        if o["kategorie"] == name:
            o["kategorie"] = SONSTIGE
    liste.remove(name)
    lay["kategorien"] = liste


def kategorie_verschieben(lay, standard, name, schritt):
    liste = kategorien(lay, standard)
    if name not in liste:
        return
    i = liste.index(name)
    j = max(0, min(len(liste) - 1, i + int(schritt)))
    liste.insert(j, liste.pop(i))
    lay["kategorien"] = liste


# ---- Apps und Ordner ------------------------------------------------------------------------
def app_verschieben(lay, standard, desktop_id, ziel_kategorie, ordner_id=""):
    """App in eine Kategorie legen – oder, mit ordner_id, in einen Ordner (dessen Kategorie gilt)."""
    for o in lay["ordner"]:
        if desktop_id in o["apps"]:
            o["apps"].remove(desktop_id)
    if ordner_id:
        o = ordner(lay, ordner_id)
        if o is None:
            raise ValueError("Diesen Ordner gibt es nicht.")
        o["apps"].append(desktop_id)
        lay["zuordnung"][desktop_id] = o["kategorie"]
        return
    if ziel_kategorie not in kategorien(lay, standard):
        raise ValueError("Diese Kategorie gibt es nicht.")
    lay["zuordnung"][desktop_id] = ziel_kategorie


def neuer_ordner(lay, standard, ziel_kategorie, name="Neuer Ordner"):
    if ziel_kategorie not in kategorien(lay, standard):
        raise ValueError("Diese Kategorie gibt es nicht.")
    vorhanden = {o["id"] for o in lay["ordner"]}
    n = 1
    while f"ordner-{n}" in vorhanden:
        n += 1
    lay["ordner"].append({"id": f"ordner-{n}", "name": _name(name), "kategorie": ziel_kategorie, "apps": []})
    return f"ordner-{n}"


def ordner_umbenennen(lay, ordner_id, name):
    o = ordner(lay, ordner_id)
    if o is None:
        raise ValueError("Diesen Ordner gibt es nicht.")
    o["name"] = _name(name)


def ordner_verschieben(lay, standard, ordner_id, ziel_kategorie):
    o = ordner(lay, ordner_id)
    if o is None or ziel_kategorie not in kategorien(lay, standard):
        raise ValueError("Ziel nicht gefunden.")
    o["kategorie"] = ziel_kategorie
    for d in o["apps"]:
        lay["zuordnung"][d] = ziel_kategorie


def ordner_loeschen(lay, ordner_id):
    """Der Ordner verschwindet, seine Apps bleiben in derselben Kategorie."""
    o = ordner(lay, ordner_id)
    if o is None:
        return
    for d in o["apps"]:
        lay["zuordnung"][d] = o["kategorie"]
    lay["ordner"].remove(o)
