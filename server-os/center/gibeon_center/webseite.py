"""Gibeon-OS-Webseite auf den eigenen Server holen (Shop › Anwendungen › „Gibeon OS Webseite“).

Die Webseite liegt auf GitHub (Zweig gh-pages von creative-os). Der Server holt sie als statische
Dateien in eine vorhandene oder neue Webseite und gleicht sie danach selbst ab
(gibeon-webseite-aktualisieren.timer, alle 30 Minuten – nur, wenn es auf GitHub etwas Neues gibt).

Abgleich mit Liste: Gelöscht werden nur Dateien, die der Import selbst einmal angelegt hat. Eigene
Dateien und Anwendungen in Unterordnern (z. B. das Klassik Neo Forum unter /forum) bleiben stehen.
Den Ordner „forum“ der GitHub-Fassung (das alte Forum) übernimmt der Import nicht – /forum gehört
dem Forum auf dem Server.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text
import os
import shutil
import subprocess
import time

from . import sites
from .util import AUFTRAEGE, DRY, STATE, Fehler, lese_json, schreibe_json, web_kennzeichnen

ID = "gibeon-webseite"
QUELLE = os.environ.get("GIBEON_WEBSEITE_QUELLE", "https://github.com/markuspinkall-ux/creative-os")
ZWEIG = "gh-pages"
STAND = os.path.join(STATE, "gibeon-webseite.json")
OHNE = {"forum", ".git", ".github", "CNAME", ".nojekyll"}

EINTRAG = {
    "id": ID, "name": "Gibeon OS Webseite", "kurz": "G", "art": tr("Anwendungen"),
    "text": tr("Die Gibeon-OS-Webseite von GitHub auf deinen Server holen – neue Fassungen kommen automatisch. "
               "Das Forum dazu ist das Klassik Neo Forum im Unterordner /forum."),
}


def stand():
    return lese_json(STAND, {})


def _seite(st=None):
    st = stand() if st is None else st
    return next((s for s in sites.lade() if s["name"] == st.get("seite")), None) if st else None


def liste_eintrag():
    st = stand()
    s = _seite(st)
    return {**EINTRAG, "installiert": bool(s), "grund": False, "version": st.get("datum", "") if s else "",
            "braucht": None, "anwendung": True, "webseite": True, "aktualisierbar": True,
            "adressen": [{"adresse": s["adresse"], "https": s.get("https", True)}] if s else []}


# ---- GitHub ----------------------------------------------------------------------------------
def neuester_commit():
    if DRY:
        return "probe"
    p = subprocess.run(["git", "ls-remote", QUELLE, f"refs/heads/{ZWEIG}"], capture_output=True, text=True, timeout=120)
    if p.returncode != 0 or not p.stdout.strip():
        raise Fehler(tr("GitHub ist gerade nicht erreichbar: ") + (p.stderr.strip()[-300:] or "?"))
    return p.stdout.split()[0]


def holen(ziel, log):
    shutil.rmtree(ziel, ignore_errors=True)
    os.makedirs(os.path.dirname(ziel), exist_ok=True)
    log(tr("Die Gibeon-OS-Webseite wird von GitHub geladen …") + "\n")
    if DRY:
        os.makedirs(os.path.join(ziel, "en"), exist_ok=True)
        os.makedirs(os.path.join(ziel, "forum"), exist_ok=True)
        for rel, text in (("index.html", "<h1>Gibeon OS</h1><a href=\"forum/\">Forum</a>"), ("en/index.html", "<h1>Gibeon OS</h1>"),
                          ("forum/index.html", "altes Forum")):
            with open(os.path.join(ziel, rel), "w", encoding="utf-8") as f:
                f.write(text)
        return "probe", time.strftime("%Y-%m-%d")
    p = subprocess.run(["git", "clone", "--depth", "1", "--branch", ZWEIG, QUELLE, ziel],
                       capture_output=True, text=True, timeout=900)
    if p.returncode != 0:
        raise Fehler(tr("Download fehlgeschlagen: ") + (p.stdout + p.stderr).strip()[-400:])
    commit = subprocess.run(["git", "-C", ziel, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    datum = subprocess.run(["git", "-C", ziel, "log", "-1", "--format=%cs"], capture_output=True, text=True).stdout.strip()
    return commit, datum


# ---- Abgleich ------------------------------------------------------------------------------
def _dateien(quelle):
    out = []
    for wurzel, ordner, dateien in os.walk(quelle):
        rel = os.path.relpath(wurzel, quelle)
        if rel == ".":
            ordner[:] = [o for o in ordner if o not in OHNE]
            dateien = [d for d in dateien if d not in OHNE]
        else:
            ordner[:] = [o for o in ordner if o != ".git"]
        for d in dateien:
            out.append(os.path.normpath(os.path.join(rel, d)))
    return sorted(out)


def abgleichen(quelle, ziel, alte, geschuetzt=()):
    """Kopiert die Webseite nach ziel und löscht nur Dateien aus der alten Liste, die es nicht mehr gibt.
    geschuetzt: Unterordner (Anwendungen), die nie angefasst werden. Liefert die neue Dateiliste."""
    neue = [] if quelle is None else _dateien(quelle)
    schutz = {g.strip("/") for g in geschuetzt} | {"forum"}

    def geschuetzt_pfad(rel):
        return rel.split(os.sep, 1)[0] in schutz

    neue = [r for r in neue if not geschuetzt_pfad(r)]
    for rel in neue:
        zp = os.path.join(ziel, rel)
        os.makedirs(os.path.dirname(zp), exist_ok=True)
        shutil.copy2(os.path.join(quelle, rel), zp)
    weg = set(alte) - set(neue)
    for rel in sorted(weg, key=lambda r: -r.count(os.sep)):
        if geschuetzt_pfad(rel) or os.path.isabs(rel) or rel.startswith(".."):
            continue
        zp = os.path.join(ziel, rel)
        if os.path.isfile(zp) or os.path.islink(zp):
            os.unlink(zp)
        # leere Ordner, die nur der Import angelegt hat, mit aufräumen
        d = os.path.dirname(zp)
        while d.startswith(ziel.rstrip("/") + "/") and os.path.isdir(d) and not os.listdir(d):
            os.rmdir(d)
            d = os.path.dirname(d)
    return neue


def _unterordner(s):
    return [x["pfad"] for x in sites.lade() if x.get("eltern") == s["name"]]


# ---- Installieren, Aktualisieren, Entfernen -----------------------------------------------
def installiere(daten):
    daten = daten or {}
    if _seite():
        raise Fehler(tr("Die Gibeon-OS-Webseite ist schon installiert."))
    # „eltern“: ein noch offenes Server Center von vor dem Update schickt das Forum-Formular – dann
    # einfach in die gewählte Webseite übernehmen, Forum-Angaben (Admin, Unterordner) gelten hier nicht
    vorhanden = str(daten.get("seite") or daten.get("eltern") or "").strip()
    if vorhanden:
        s = next((x for x in sites.lade() if x["name"] == vorhanden), None)
        if not s or not sites.unterordner_moeglich(s):
            raise Fehler(tr("In diese Webseite lässt sich die Gibeon-OS-Webseite nicht übernehmen."))
    else:
        adresse = sites._adresse_ok(str(daten.get("adresse", "")).strip())
        if any(x["adresse"] == adresse for x in sites.lade()):
            raise Fehler(tr("Für diese Adresse gibt es schon eine Webseite."))
    download = os.path.join(STATE, "downloads", ID)
    merk = {}

    def laden(log):
        merk["commit"], merk["datum"] = holen(download, log)

    def einrichten(log):
        neu = False
        if vorhanden:
            s = next(x for x in sites.lade() if x["name"] == vorhanden)
        else:
            s = sites.anlegen({"art": "statisch", "adresse": adresse, "https": bool(daten.get("https", True)),
                               "anwendung": ID})
            neu = True
            # Beispielseite der neuen Webseite weg
            try:
                os.unlink(os.path.join(sites._ordner(s["name"]), "index.html"))
            except FileNotFoundError:
                pass
        ordner = sites._ordner(s["name"])
        try:
            dateien = abgleichen(download, ordner, [], _unterordner(s))
            sites._besitzer(ordner)
            web_kennzeichnen(ordner)
        except BaseException:
            if neu:
                sites.loeschen(s["name"], dateien_loeschen=True)
            raise
        finally:
            shutil.rmtree(download, ignore_errors=True)
        schreibe_json(STAND, {"seite": s["name"], "neu_angelegt": neu, "commit": merk["commit"],
                              "datum": merk["datum"], "dateien": dateien, "geprueft": int(time.time())})
        schema = "https" if s.get("https", True) else "http"
        log("\n" + tr("Fertig! Die Gibeon-OS-Webseite ist unter {v0} erreichbar ({v1} Dateien). "
                      "Neue Fassungen holt der Server ab jetzt selbst.", v0=f"{schema}://{s['adresse']}", v1=len(dateien)) + "\n")

    schritte = [laden, einrichten]
    # Liegt in der Webseite schon das Klassik Neo Forum (z. B. /forum), kommt es gleich mit aufs neue
    # Gibeon-Design – samt Knopf „Zur Webseite“. Beiträge, Mitglieder und Zugangsdaten bleiben.
    if vorhanden:
        from . import anwendungen
        foren = [x["name"] for x in sites.lade() if x.get("eltern") == vorhanden and x.get("anwendung")
                 and anwendungen.eintrag(x["anwendung"])]
        for aid in {x["anwendung"] for x in sites.lade() if x["name"] in foren}:
            schritte += anwendungen.aktualisier_schritte(aid, nur=foren)
    return AUFTRAEGE.starte(tr("Gibeon OS Webseite installieren"), schritte)


def aktualisiere_jetzt(log=print, erzwingen=False):
    """Holt die neueste Fassung, wenn es eine gibt. Läuft im Auftrag und über den Timer."""
    st = stand()
    s = _seite(st)
    if not s:
        log(tr("Die Gibeon-OS-Webseite ist nicht installiert.") + "\n")
        return False
    commit = neuester_commit()
    if commit == st.get("commit") and not erzwingen:
        st["geprueft"] = int(time.time())
        schreibe_json(STAND, st)
        log(tr("Die Gibeon-OS-Webseite ist aktuell.") + "\n")
        return False
    download = os.path.join(STATE, "downloads", ID)
    try:
        commit, datum = holen(download, log)
        ordner = sites._ordner(s["name"])
        dateien = abgleichen(download, ordner, st.get("dateien", []), _unterordner(s))
        sites._besitzer(ordner)
        web_kennzeichnen(ordner)
    finally:
        shutil.rmtree(download, ignore_errors=True)
    st.update({"commit": commit, "datum": datum, "dateien": dateien, "geprueft": int(time.time())})
    schreibe_json(STAND, st)
    log(tr("Die Gibeon-OS-Webseite ist jetzt auf dem Stand vom {v0}.", v0=datum) + "\n")
    return True


def aktualisiere():
    return AUFTRAEGE.starte(tr("Gibeon OS Webseite aktualisieren"), [lambda log: aktualisiere_jetzt(log, True)])


def entferne():
    st = stand()
    s = _seite(st)
    if not s:
        raise Fehler(tr("Die Gibeon-OS-Webseite ist nicht installiert."))

    def weg(log):
        if st.get("neu_angelegt") and not _unterordner(s):
            sites.loeschen(s["name"], dateien_loeschen=True)
            log(tr("Webseite {v0} mit allen Dateien entfernt.", v0=s["adresse"]) + "\n")
        else:
            abgleichen(None, sites._ordner(s["name"]), st.get("dateien", []), _unterordner(s))
            log(tr("Die Dateien der Gibeon-OS-Webseite sind aus {v0} entfernt – eigene Dateien und Anwendungen bleiben.",
                   v0=s["adresse"]) + "\n")
        try:
            os.unlink(STAND)
        except FileNotFoundError:
            pass
    return AUFTRAEGE.starte(tr("Gibeon OS Webseite entfernen"), [weg])
