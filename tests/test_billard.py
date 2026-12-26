"""Billard: Physik, 8-Ball-Regeln, Hilfslinie und Computergegner (über Node) und Einbindung ins System."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "billard"
PHYSIK = APP / "gibeon_billard/qml/physik.js"

NODE_TEST = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[1], 'utf8').replace('.pragma library', '');
const P = new Function(src + ';return {neuesSpiel,stossen,schritt,hilfslinie,computerStoss,computerLegen,weisseLegen,legenErlaubt,R,W,H};')();
function seeded(s) { return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }; }
function rollen(st) { let n = 0; while (st.phase === 'rollt') { P.schritt(st, 1 / 480); if (++n > 30000) throw new Error('rollt endlos'); } }

// Aufbau: 16 Kugeln, keine überlappt, die 8 in der Mitte des Dreiecks
const st0 = P.neuesSpiel('computer', 1, 4);
if (st0.kugeln.length !== 16 || new Set(st0.kugeln.map(k => k.n)).size !== 16) throw new Error('Aufbau falsch');
for (const a of st0.kugeln) for (const b of st0.kugeln)
  if (a !== b && Math.hypot(a.x - b.x, a.y - b.y) < 2 * P.R - 0.01) throw new Error('Kugeln überlappen');

// Hilfslinie: gerade aufs Dreieck → Geisterkugel genau 2R vor der Spitze
const h = P.hilfslinie(st0, 0, 0.5);
const spitze = st0.kugeln.find(k => k.n === h.kugel);
if (!h.geist || Math.abs(Math.hypot(h.geist[0] - spitze.x, h.geist[1] - spitze.y) - 2 * P.R) > 0.01) throw new Error('Geisterkugel falsch');
if (Math.abs(h.kugelRichtung[2] - 1) > 0.01) throw new Error('Volltreffer nicht erkannt');
// in die Bande zielen → Weg mit Abpraller
const h2 = P.hilfslinie(st0, Math.PI / 2, 0.5);
if (h2.weg.length < 2) throw new Error('Bande fehlt');

// Foul: keine Kugel getroffen → Gegner hat die Kugel in der Hand
const f = P.neuesSpiel('computer', 1, 9);
P.stossen(f, Math.PI, 0.05, 0); rollen(f);
if (f.phase !== 'legen' || f.dran !== 1) throw new Error('Foul nicht erkannt: ' + f.phase);
if (P.legenErlaubt(f, f.kugeln[1].x, f.kugeln[1].y)) throw new Error('Weiße auf eine Kugel gelegt');

// Ganze Partien Computer gegen Computer: alle enden, keine Kugel verlässt den Tisch
let ende = 0, sauber = 0;
for (let g = 0; g < 24; g++) {
  const st = P.neuesSpiel('zweit', 2, g + 1); st.stufe = 2; const r = seeded(g + 11);
  let n = 0;
  while (st.phase !== 'ende' && n++ < 200) {
    if (st.phase === 'legen') P.computerLegen(st, r);
    const s = P.computerStoss(st, r);
    P.stossen(st, s.winkel, s.kraft, (r() - 0.5) * 0.6); rollen(st);
    for (const k of st.kugeln)
      if (!k.drin && (!isFinite(k.x) || k.x < -0.5 || k.x > P.W + 0.5 || k.y < -0.5 || k.y > P.H + 0.5)) throw new Error('Kugel neben dem Tisch');
  }
  if (st.phase === 'ende') { ende++; if (st.meldung.t === 'Die 8 sauber versenkt') sauber++; }
}
if (ende < 22 || sauber < 16) throw new Error('Partien enden nicht richtig: ' + ende + '/' + sauber);
console.log('ok', ende, sauber);
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node fehlt")
def test_physik_und_regeln():
    out = subprocess.run(["node", "-e", NODE_TEST, str(PHYSIK)], capture_output=True, text=True, timeout=180)
    assert out.returncode == 0, out.stderr
    assert out.stdout.startswith("ok")


def test_einbindung():
    for f in ("bin/gibeon-billard", "gibeon-billard.desktop", "gibeon-billard.svg", "gibeon_billard/__main__.py",
              "gibeon_billard/qml/Main.qml", "gibeon_billard/qml/SpielerKarte.qml", "gibeon_billard/qml/KnopfHell.qml",
              "gibeon_billard/qml/physik.js", "gibeon_billard/qml/billard-symbol.svg", "gibeon_billard/qml/zahnrad.svg"):
        assert (APP / f).exists(), f
    desktop = (APP / "gibeon-billard.desktop").read_text(encoding="utf-8")
    assert "Exec=gibeon-billard" in desktop and "Categories=Game;" in desktop
    cf = (ROOT / "image/Containerfile").read_text(encoding="utf-8")
    assert "/usr/lib/gibeon-billard/gibeon_billard" in cf and "gibeon-billard.desktop" in cf
    assert "/usr/lib/gibeon-billard/gibeon_billard/qml/Main.qml" in cf
    assert '"gibeon-billard.desktop"' in (ROOT / "theme/apps/creative-apps-sync").read_text(encoding="utf-8")
    # Hilfslinie ist an und abschaltbar
    qml = (APP / "gibeon_billard/qml/Main.qml").read_text(encoding="utf-8")
    assert "property bool hilfe: true" in qml and "Hilfslinie anzeigen" in qml


def test_startmenue_spiele_und_symbol():
    import sys
    sys.path.insert(0, str(ROOT / "shell"))
    apps = pytest.importorskip("creative_shell.apps")
    e = apps.AppEntry("gibeon-billard.desktop", "", "gibeon-billard.desktop", "", "", "", "true", False)
    e.categories = ["Game", "SportsGame"]
    assert apps.category_of(e) == "Spiele"
    assert not apps.is_foreign(e)
    svg = (APP / "gibeon-billard.svg").read_text(encoding="utf-8")
    assert '<rect x="4" y="4" width="56" height="56" rx="16" fill="#232836" stroke="#8fb3ff" stroke-width="2"/>' in svg
    assert "Gradient" not in svg and "<text" not in svg
