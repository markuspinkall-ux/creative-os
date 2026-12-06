#!/usr/bin/python3
"""Gibeon-Namen und -Symbole in „Software“ (GNOME Software).

1. Die Programm-Beschreibungen (AppStream) der mitgelieferten Programme, die in
   Gibeon OS umbenannt sind, bekommen den Gibeon-Namen, das Gibeon-Symbol
   und keine Original-Bildschirmfotos mehr.
2. Die eigenen Gibeon-Apps bekommen eigene Beschreibungen, damit sie unter
   „Installiert“ mit Logo erscheinen.

Läuft beim Bauen des Abbilds (als root).
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import gzip
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

BASE = "Gibeon OS"
# AppStream-ID → (Name, Symbol, Kurzbeschreibung)
REBRAND = {
    "org.kde.konsole": ("Terminal", "creative-terminal", tr("Befehle eingeben – das Terminal von Gibeon OS")),
    "org.gnome.Ptyxis": ("Terminal", "creative-terminal", tr("Befehle eingeben – das Terminal von Gibeon OS")),
    "org.kde.spectacle": ("Bildschirmfoto-Dienst", "creative-shots", tr("Nimmt für Shots im Hintergrund auf")),
    "org.kde.ark": ("Entpacken", "creative-archive", tr("ZIP- und andere Archive öffnen und entpacken")),
    "org.gnome.DiskUtility": (tr("Laufwerke (Erweitert)"), "creative-drive", tr("Festplatten, SSDs und USB-Sticks für Fortgeschrittene")),
    "org.kde.partitionmanager": (tr("Laufwerke (Erweitert)"), "creative-drive", tr("Festplatten, SSDs und USB-Sticks für Fortgeschrittene")),
    "org.gnome.Software": ("Software", "creative-store", tr("Programme installieren, aktualisieren und entfernen")),
    "org.kde.kwrite": ("Notes", "creative-notes", tr("Texte und Code bearbeiten")),
    "org.kde.kate": ("Notes", "creative-notes", tr("Texte und Code bearbeiten")),
    "org.kde.kcalc": ("Taschenrechner", "creative-calculator", tr("Rechnen mit Verlauf")),
    "org.kde.gwenview": ("Pictures", "creative-pictures", tr("Fotos und Bilder ansehen")),
    "org.kde.plasma-systemmonitor": ("Taskmanager", "creative-taskmanager", tr("Prozesse und Leistung")),
    "org.kde.systemsettings": (tr("KDE-Einstellungen"), "creative-settings", tr("Erweiterte Einstellungen")),
    "org.kde.dolphin": (tr("Dateien"), "creative-files", tr("Ordner, Laufwerke und USB-Sticks")),
    "org.kde.elisa": ("Player", "creative-player", tr("Musik, Videos und Fernsehen")),
    "org.kde.plasma-welcome": ("Willkommen", "creative-settings", "Erste Schritte"),
}

# Eigene Apps: Desktop-Datei → (Name, Symbol, Kurzbeschreibung, Beschreibung, Kategorie)
OWN = {
    "creative-files": (tr("Dateien"), "creative-files", tr("Ordner, Laufwerke und USB-Sticks öffnen"),
                       tr("Der Dateimanager von Gibeon OS: Dieser PC, Schnellzugriff, Papierkorb, Laufwerke und USB-Sticks."), "System"),
    "creative-player": ("Player", "creative-player", tr("Musik, Videos, YouTube Music und Fernsehen"),
                        tr("Spielt Musik und Videos ab, zeigt die YouTube-Music-Top-10 mit Suche und Favoriten und deutsches Fernsehen (IPTV)."), "AudioVideo"),
    "creative-notes": ("Notes", "creative-notes", tr("Texte und Code bearbeiten"),
                       tr("Texteditor mit Reitern, Syntaxfarben, Suchen und Ersetzen – ungespeicherte Texte gehen nie verloren."), "Utility"),
    "creative-calculator": ("Taschenrechner", "creative-calculator", tr("Rechnen mit Verlauf"),
                            tr("Rechner mit exakten Ergebnissen, Prozent wie bei Windows und Verlauf."), "Utility"),
    "creative-taskmanager": ("Taskmanager", "creative-taskmanager", "Programme beenden, Leistung ansehen",
                             tr("Prozesse, Leistung von CPU, Speicher, Datenträgern, Netzwerk und Grafikkarte, Autostart-Apps."), "System"),
    "creative-pictures": ("Pictures", "creative-pictures", tr("Fotos und Bilder ansehen"),
                          tr("Sammlung nach Monaten, Favoriten, Zoom, Drehen, Diashow und Bildinfos."), "Graphics"),
    "creative-shots": ("Shots", "creative-shots", tr("Bildschirmfotos aufnehmen und beschriften"),
                       tr("Rechteck, Fenster, Vollbild oder Freihand – mit Stift, Textmarker, Pfeil und Zuschneiden."), "Graphics"),
    "creative-broadcast": ("Broadcast", "creative-broadcast", tr("Rauschfreies Mikrofon und virtueller Hintergrund"),
                           tr("KI-Rauschentfernung (DeepFilterNet) und virtueller Greenscreen (Robust Video Matting) als virtuelle Kamera für Discord, Teams, Zoom und Studio."), "AudioVideo"),
    "creative-settings": ("Systemsteuerung", "creative-settings", tr("Alle Einstellungen von Gibeon OS"),
                          tr("Netzwerk, Bildschirme, Ton, Laufwerke, Drucker, Mein Server, Aussehen und Updates."), "Settings"),
}


def _id(comp):
    el = comp.find("id")
    return re.sub(r"\.desktop$", "", el.text.strip()) if el is not None and el.text else ""


def _set_single(comp, tag, text):
    for el in comp.findall(tag):
        comp.remove(el)
    new = ET.SubElement(comp, tag)
    new.text = text
    return new


def rebrand(comp):
    cid = _id(comp)
    if cid not in REBRAND:
        return False
    name, icon, summary = REBRAND[cid]
    # Original merken – das Originalprogramm wird immer genannt (Dank an die Entwickler)
    orig = next((el.text for el in comp.findall("name") if el.text and not el.attrib), "") or cid
    dev = ""
    for el in comp.findall("developer_name"):
        if el.text and not el.attrib:
            dev = el.text.strip()
    d_el = comp.find("developer")
    if not dev and d_el is not None and d_el.find("name") is not None:
        dev = (d_el.find("name").text or "").strip()
    if not dev:
        dev = "KDE" if cid.startswith("org.kde.") else ("GNOME" if cid.startswith("org.gnome.") else "")
    based = f"{orig}" + (f" von {dev}" if dev else "")
    _set_single(comp, "name", name)
    _set_single(comp, "summary", summary)
    for el in comp.findall("icon"):
        comp.remove(el)
    ic = ET.SubElement(comp, "icon", {"type": "stock"})
    ic.text = icon
    for el in comp.findall("screenshots") + comp.findall("description"):
        comp.remove(el)
    d = ET.SubElement(comp, "description")
    ET.SubElement(d, "p").text = summary + "."
    ET.SubElement(d, "p").text = (tr("Grundlage ist {based}. Gibeon OS passt Namen, Aussehen und Bedienung an – vielen Dank an die Entwicklerinnen und Entwickler von {orig}!", based=based, orig=orig))
    for tag in ("developer_name", "developer"):
        for el in comp.findall(tag):
            comp.remove(el)
    dev_el = ET.SubElement(comp, "developer", {"id": "creativeos"})
    ET.SubElement(dev_el, "name").text = f"{BASE} · Grundlage: {based}"
    return True


def process(path):
    raw = path.read_bytes()
    gz = path.suffix == ".gz"
    data = gzip.decompress(raw) if gz else raw
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return 0
    comps = [root] if root.tag == "component" else root.findall("component")
    n = sum(1 for c in comps if rebrand(c))
    if n:
        out = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        path.write_bytes(gzip.compress(out) if gz else out)
    return n


def own_metainfo(target):
    target.mkdir(parents=True, exist_ok=True)
    for desk, (name, icon, summary, desc, cat) in OWN.items():
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<component type="desktop-application">
  <id>org.creativeos.{desk.split('-', 1)[1]}</id>
  <metadata_license>CC0-1.0</metadata_license>
  <project_license>GPL-3.0-or-later</project_license>
  <name>{name}</name>
  <summary>{summary}</summary>
  <description><p>{desc}</p></description>
  <launchable type="desktop-id">{desk}.desktop</launchable>
  <icon type="stock">{icon}</icon>
  <developer id="creativeos"><name>{BASE}</name></developer>
  <url type="homepage">https://github.com/markuspinkall-ux/creative-os</url>
  <categories><category>{cat}</category></categories>
  <compulsory_for_desktop>KDE</compulsory_for_desktop>
  <provides><binary>{desk}</binary></provides>
</component>
"""
        (target / f"org.creativeos.{desk.split('-', 1)[1]}.metainfo.xml").write_text(xml, encoding="utf-8")


def main():
    total = 0
    for d in (Path("/usr/share/metainfo"), Path("/usr/share/appdata"),
              Path("/usr/share/swcatalog/xml"), Path("/usr/share/app-info/xmls")):
        if not d.is_dir():
            continue
        for f in d.iterdir():
            if f.name.endswith((".xml", ".xml.gz")):
                try:
                    total += process(f)
                except OSError as exc:
                    print(f"übersprungen: {f} ({exc})", file=sys.stderr)
    own_metainfo(Path("/usr/share/metainfo"))
    print(f"Software: {total} Einträge auf Gibeon-Namen umgestellt, {len(OWN)} eigene Apps eingetragen.")


if __name__ == "__main__":
    main()
