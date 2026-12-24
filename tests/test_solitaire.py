"""Solitaire: Spielregeln (über Node, falls vorhanden) und Einbindung ins System."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "solitaire"
LOGIC = APP / "gibeon_solitaire/qml/logic.js"

NODE_TEST = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[1], 'utf8').replace('.pragma library', '');
const L = new Function(src + ';return {newGame,grab,canDrop,move,drawCards,hint,won,canAutoFinish,autoStep,clone,timeBonus};')();
function check(st) {
  const all = [].concat(st.stock, st.waste, ...st.found, ...st.tab);
  if (all.length !== 52 || new Set(all).size !== 52) throw new Error('Karten verloren');
}
let wins = 0;
for (let g = 0; g < 120; g++) {
  const st = L.newGame(g % 2 ? 3 : 1, g + 1);
  check(st);
  if (st.tab[6].length !== 7 || st.stock.length !== 24) throw new Error('Austeilen falsch');
  let n = 0, d = 0;
  while (!L.won(st) && n++ < 3000) {
    if (L.canAutoFinish(st)) { const a = L.autoStep(st); L.move(st, a.ids, a.target); continue; }
    const h = L.hint(st);
    if (!h) break;
    if (h.draw) { if (++d > 60) break; L.drawCards(st); }
    else { if (!L.canDrop(st, h.ids, h.target)) throw new Error('Tipp ungültig'); L.move(st, h.ids, h.target); d = 0; }
    check(st);
  }
  if (L.won(st)) wins++;
}
const s = L.newGame(1, 5), c = L.clone(s);
c.tab = [[], [], [], [], [], [], []]; c.cards.forEach(x => x.up = true);
c.tab[0] = [12]; c.tab[1] = [24];          // K♠, Q♥
const ok = L.canDrop(c, [24], 't0') && L.canDrop(c, [10], 't1') && !L.canDrop(c, [10], 't0')
  && L.canDrop(c, [12], 't2') && L.canDrop(c, [0], 'f0') && !L.canDrop(c, [1], 'f0')
  && L.timeBonus(100) === 7000 && L.timeBonus(20) === 0;
if (!ok) throw new Error('Regeln falsch');
if (wins < 5) throw new Error('kaum gewonnen: ' + wins);
console.log('ok', wins);
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node fehlt")
def test_spielregeln():
    out = subprocess.run(["node", "-e", NODE_TEST, str(LOGIC)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.startswith("ok")


def test_dateien_und_einbindung():
    for f in ("bin/gibeon-solitaire", "gibeon-solitaire.desktop", "gibeon-solitaire.svg",
              "gibeon_solitaire/__main__.py", "gibeon_solitaire/qml/Main.qml", "gibeon_solitaire/qml/Card.qml",
              "gibeon_solitaire/qml/gibeon-g.svg"):
        assert (APP / f).exists(), f
    desktop = (APP / "gibeon-solitaire.desktop").read_text(encoding="utf-8")
    assert "Categories=Game;CardGame;" in desktop and "Name[en]=Solitaire" in desktop
    cf = (ROOT / "image/Containerfile").read_text(encoding="utf-8")
    assert "/usr/lib/gibeon-solitaire/gibeon_solitaire" in cf and "gibeon-solitaire.desktop" in cf
    assert "/usr/lib/gibeon-solitaire/gibeon_solitaire/qml/Main.qml" in cf
    assert '"gibeon-solitaire.desktop"' in (ROOT / "theme/apps/creative-apps-sync").read_text(encoding="utf-8")
    # Kartenrückseite mit dem Gibeon-G
    assert 'source: "gibeon-g.svg"' in (APP / "gibeon_solitaire/qml/Card.qml").read_text(encoding="utf-8")


def test_startmenue_gruppe_spiele():
    import sys
    sys.path.insert(0, str(ROOT / "shell"))
    apps = pytest.importorskip("creative_shell.apps")
    e = apps.AppEntry("gibeon-solitaire.desktop", "", "gibeon-solitaire.desktop", "", "", "", "true", False)
    e.categories = ["Game", "CardGame"]
    assert apps.category_of(e) == "Spiele"
    assert not apps.is_foreign(e)          # eigene App: kein Stern im Startmenü


def test_bemalen_im_hellen_design():
    root = Path(__file__).resolve().parents[1]
    prog = (root / "malen3d" / "gibeon-3dmalen").read_text(encoding="utf-8")
    assert 'if f.name == "malen.html":' in prog and "_themed(" in prog
    html = (root / "malen3d" / "malen.html").read_text(encoding="utf-8")
    import sys
    sys.path.insert(0, str(root / "shell"))
    from creative_shell.look import themed
    hell = themed(html)
    assert "--bg:#eef0f8" in hell and "--text:#1b1f3a" in hell     # Graphit-Farben werden hell
    assert "rgba(0,0,0,0.45)" not in html and "#0d1220" not in html
def test_symbole_im_kachel_stil():
    """Qwen 4 und Solitaire sehen im Startmenü aus wie die übrigen Gibeon-Apps: Graphit-Kachel mit
    blauem Rand und Strichsymbol, ohne eigene Farbverläufe – hell, rund und Graphit macht das System daraus."""
    root = Path(__file__).resolve().parents[1]
    for datei in (root / "solitaire" / "gibeon-solitaire.svg", root / "ki" / "creative-ki.svg"):
        svg = datei.read_text(encoding="utf-8")
        assert '<rect x="4" y="4" width="56" height="56" rx="16" fill="#232836" stroke="#8fb3ff" stroke-width="2"/>' in svg
        assert "Gradient" not in svg and "<text" not in svg
