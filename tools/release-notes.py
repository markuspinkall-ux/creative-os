#!/usr/bin/env python3
"""Patch Notes für die GitHub-Release-Seite aus settings/creative_settings/neuerungen.json.

  python3 tools/release-notes.py <seit JJJJ-MM-TT> "<5 · Jolly Jupiter>" "<JJJJ.MM.TT>" [git-bereich]

Nimmt alle Einträge aus „Neuerungen ansehen“ ab dem Datum der letzten Freigabe (einschließlich,
weil an einem Tag mehrfach freigegeben werden kann) – erst auf Deutsch, darunter auf Englisch
(Übersetzungen aus i18n/en.json, fehlt eine, bleibt der deutsche Text). Mit git-bereich kommen
die technischen Änderungen (Commit-Überschriften) eingeklappt ans Ende.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECTIONS = (("neu", "Neu", "New"), ("verbessert", "Verbessert", "Improved"), ("behoben", "Behoben", "Fixed"))
MONTHS_DE = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
             "November", "Dezember")
MONTHS_EN = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
             "November", "December")


def day(datum, en):
    y, m, d = (int(x) for x in datum.split("-"))
    return f"{MONTHS_EN[m - 1]} {d}, {y}" if en else f"{d}. {MONTHS_DE[m - 1]} {y}"


def block(entries, en, table):
    t = (lambda s: table.get(s) or s) if en else (lambda s: s)
    out = []
    for e in entries:
        head = f"### {day(e['datum'], en)}"
        if e.get("titel"):
            head += f" – {t(e['titel'])}"
        out += [head, ""]
        for key, de_name, en_name in SECTIONS:
            items = e.get(key) or []
            if items:
                out += [f"**{en_name if en else de_name}**", ""]
                out += [f"- {t(x)}" for x in items]
                out.append("")
    return out


def commits(rng):
    try:
        log = subprocess.run(["git", "log", "--no-merges", "--pretty=%s", rng], cwd=ROOT, check=True,
                             capture_output=True, text=True).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError):
        return []
    skip = ("Werkzeug", "Probe", "wip", "Bauen für")
    return [l.replace(" [skip ci]", "").replace(" [freigeben]", "") for l in log if not l.startswith(skip)][:80]


def main(argv):
    since, name, date = argv[1], argv[2], argv[3]
    rng = argv[4] if len(argv) > 4 else ""
    entries = json.loads((ROOT / "settings/creative_settings/neuerungen.json").read_text(encoding="utf-8"))
    entries = sorted((e for e in entries if isinstance(e, dict) and str(e.get("datum", "")) >= since),
                     key=lambda e: e["datum"], reverse=True)
    try:
        table = json.loads((ROOT / "i18n/en.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        table = {}
    lines = [f"## Neu in Gibeon OS {name} ({date})", ""]
    if entries:
        lines += block(entries, False, table)
    else:
        lines += ["Kleinere Verbesserungen und Fehlerbehebungen.", ""]
    lines += ["Update: Systemsteuerung › Software & Updates › Nach Updates suchen.", "", "---", "",
              f"## What's new in Gibeon OS {name} ({date})", ""]
    if entries:
        lines += block(entries, True, table)
    else:
        lines += ["Minor improvements and bug fixes.", ""]
    lines += ["Update: Control Panel › Software & Updates › Check for updates.", ""]
    log = commits(rng) if rng else []
    if log:
        lines += ["<details><summary>Technische Änderungen / Technical changes</summary>", ""]
        lines += [f"- {l}" for l in log]
        lines += ["", "</details>", ""]
    sys.stdout.write("\n".join(lines))


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(sys.argv)
