"""Startmenü: alle eigenen App-Symbole im einheitlichen Gibeon-Stil.

Die Symbole aus dem Containerfile landen in hicolor und werden dort vom Theme (round-icons.py,
porzellan-icons.py) in die runde, einfarbige Form gebracht – aber nur, wenn sie creative-*, gibeon-*
oder orbit-* heißen und als Gibeon-Kachel gezeichnet sind (ein kleines Strichsymbol
geht auch, tile-icons.py legt es dann auf die Kachel)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KACHEL = re.compile(r'<rect\b[^>]*fill="#(?:232836|1c2029)"', re.I)
AUSNAHMEN = {"discord.svg"}   # wird im Containerfile eigens mit tile-icons.py zur Kachel


def kleine_viewbox(svg):
    m = re.search(r'viewBox="\s*[-\d.]+\s+[-\d.]+\s+([\d.]+)\s+([\d.]+)', svg)
    return bool(m) and max(float(m.group(1)), float(m.group(2))) <= 32


class Symbole(unittest.TestCase):
    def test_alle_eigenen_symbole_einheitlich(self):
        cf = (ROOT / "image" / "Containerfile").read_text(encoding="utf-8")
        paare = re.findall(r"COPY (\S+\.svg) /usr/share/icons/hicolor/scalable/apps/(\S+\.svg)", cf)
        self.assertGreater(len(paare), 20)
        for quelle, ziel in paare:
            if ziel in AUSNAHMEN:
                continue
            with self.subTest(ziel=ziel):
                self.assertRegex(ziel, r"^(creative|gibeon|orbit)-", "Name fällt aus der Symbol-Umwandlung")
                svg = (ROOT / quelle).read_text(encoding="utf-8")
                if kleine_viewbox(svg):   # Strichsymbol: tile-icons.py legt es auf die Kachel
                    continue
                self.assertRegex(svg, KACHEL, "nicht als Gibeon-Kachel gezeichnet")

    def test_theme_wandelt_orbit_symbole_mit_um(self):
        sh = (ROOT / "theme" / "install.sh").read_text(encoding="utf-8")
        self.assertGreaterEqual(sh.count("hicolor/scalable/apps/orbit-*.svg"), 3)


if __name__ == "__main__":
    unittest.main()
