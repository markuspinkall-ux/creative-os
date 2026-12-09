"""Neuerungen auf Englisch: Jeder Titel und Punkt der Neuerungen (Gibeon OS und Server) hat eine
Übersetzung in i18n/en.json – die englische Webseite und die englische Systemsteuerung zeigen sie."""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATEIEN = ("settings/creative_settings/neuerungen.json", "server-os/center/neuerungen.json")


class NeuerungenEnglischTest(unittest.TestCase):
    def test_alles_uebersetzt(self):
        en = json.loads((ROOT / "i18n" / "en.json").read_text(encoding="utf-8"))
        fehlt = []
        for datei in DATEIEN:
            for e in json.loads((ROOT / datei).read_text(encoding="utf-8")):
                for text in [e["titel"], *e.get("neu", []), *e.get("verbessert", []), *e.get("behoben", [])]:
                    if not en.get(text):
                        fehlt.append(f"{datei} {e['datum']}: {text[:70]}")
        self.assertFalse(fehlt, "Ohne englische Übersetzung (i18n/en.json):\n" + "\n".join(fehlt))


if __name__ == "__main__":
    unittest.main()
