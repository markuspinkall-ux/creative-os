"""Kinder-App-Shop: nur kindgerechte Apps (Altersangabe, Bereich, Sperrliste), Liste des Kindes,
Startmenü zeigt die Kinder-Apps nicht."""

import gzip
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gamelauncher"))

KATALOG = """<?xml version="1.0"?>
<components version="0.8" origin="flathub">
 <component type="desktop-application"><id>org.example.Malen</id><name>Paint</name><name xml:lang="de">Malen</name>
  <summary xml:lang="de">Bunte Bilder malen</summary><categories><category>Graphics</category></categories>
  <content_rating type="oars-1.1"/></component>
 <component type="desktop-application"><id>org.example.Kart</id><name>Super Kart</name>
  <categories><category>Game</category></categories>
  <content_rating type="oars-1.1"><content_attribute id="violence-cartoon">mild</content_attribute></content_rating></component>
 <component type="desktop-application"><id>org.zdoom.GZDoom</id><name>GZDoom</name>
  <categories><category>Game</category></categories><content_rating type="oars-1.1"/></component>
 <component type="desktop-application"><id>org.example.Blut</id><name>Arena</name>
  <categories><category>Game</category></categories>
  <content_rating type="oars-1.1"><content_attribute id="violence-bloodshed">intense</content_attribute></content_rating></component>
 <component type="desktop-application"><id>org.example.OhneAngabe</id><name>Ohne Angabe</name>
  <categories><category>Game</category></categories></component>
 <component type="desktop-application"><id>org.example.Chat</id><name>Plauder</name>
  <categories><category>Game</category></categories>
  <content_rating type="oars-1.1"><content_attribute id="social-chat">intense</content_attribute></content_rating></component>
 <component type="desktop-application"><id>org.example.Terminal</id><name>Konsole</name>
  <categories><category>System</category><category>Education</category></categories><content_rating type="oars-1.1"/></component>
 <component type="desktop-application"><id>org.example.Mathe</id><name>Mathe</name>
  <categories><category>Education</category></categories><content_rating type="oars-1.1"/></component>
</components>
"""


class ShopTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        f = self.tmp / "appstream.xml.gz"
        with gzip.open(f, "wt", encoding="utf-8") as g:
            g.write(KATALOG)
        os.environ["CREATIVE_KINDERSHOP_APPSTREAM"] = str(f)
        os.environ["XDG_DATA_HOME"] = str(self.tmp / "data")
        from creative_gamelauncher import kindershop
        self.k = kindershop

    def test_nur_kindgerecht(self):
        apps = {a["id"]: a for a in self.k.katalog()}
        self.assertEqual(set(apps), {"org.example.Malen", "org.example.Kart", "org.example.Mathe"})
        self.assertEqual(apps["org.example.Malen"]["name"], "Malen")
        self.assertEqual(apps["org.example.Malen"]["bereich"], "malen")
        self.assertEqual(apps["org.example.Kart"]["alter"], 3)
        self.assertEqual(apps["org.example.Mathe"]["bereich"], "lernen")

    def test_alter(self):
        self.assertIsNone(self.k.alter(None))
        self.assertEqual(self.k.alter({}), 0)
        self.assertEqual(self.k.alter({"violence-bloodshed": "intense"}), 18)
        self.assertEqual(self.k.alter({"violence-cartoon": "none"}), 0)

    def test_liste_des_kindes(self):
        self.k.merken({"id": "org.example.Kart", "name": "Super Kart", "icon": ""}, True)
        self.assertEqual([a["id"] for a in self.k.installiert()], ["org.example.Kart"])
        self.assertEqual(self.k.desktop_ids(), {"org.example.Kart.desktop"})
        sys.path.insert(0, str(ROOT / "shell"))
        try:
            from creative_shell import apps
        except ImportError:
            apps = None
        if apps is not None:
            self.assertEqual(apps.kindershop_ids(), {"org.example.Kart.desktop"})
        self.k.merken({"id": "org.example.Kart"}, False)
        self.assertEqual(self.k.installiert(), [])

    def test_nur_fuer_das_kind(self):
        for befehl in (self.k.befehl_quelle(), self.k.befehl_katalog(), self.k.befehl_installieren("a.b.c"),
                       self.k.befehl_entfernen("a.b.c")):
            self.assertIn("--user", befehl)


if __name__ == "__main__":
    unittest.main()
