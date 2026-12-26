"""Minigolf: Regeln allein und zu zweit, Strafschläge, Lösbarkeit aller 45 Bahnen (über Node) und Einbindung ins System."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "minigolf"
QML = APP / "gibeon_minigolf/qml"

NODE_TEST = r"""
const fs = require('fs');
function load(f, names) { const src = fs.readFileSync(f, 'utf8').replace('.pragma library', ''); return new Function(src + ';return {' + names + '};')(); }
const S = load(process.argv[1], 'neueRunde,schlagen,schritt,frei,aktuelleBahn,naechsteBahn,summe,MAX_SCHLAEGE');
const K = load(process.argv[2], 'KURSE').KURSE;
function seeded(s) { return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }; }
function rollen(st) { let n = 0; while (st.phase === 'rollt') { S.schritt(st, 1 / 180); if (++n > 20000) throw new Error('rollt endlos'); } }
if (K.length !== 5 || K.some(k => k.bahnen.length !== 9)) throw new Error('5 Kurse × 9 Bahnen erwartet');
// Abenteuerpark: große Bahnen, alles liegt innerhalb ihrer Größe
const park = K.find(k => k.id === 'park');
park.bahnen.forEach((b, i) => {
  const [W, H] = b.groesse;
  if (W * H < 880 * 600 * 1.8) throw new Error('Park-Bahn ' + (i + 1) + ' ist nicht groß');
  if (b.rand.some(p => p[0] < 0 || p[1] < 0 || p[0] > W || p[1] > H)) throw new Error('Park-Bahn ' + (i + 1) + ' ragt hinaus');
});

// Abwechselnd: erst schlagen beide ab, dann wer weiter vom Loch weg liegt
const k1 = { ...K[0], bahnen: [K[0].bahnen[0]] };
let st = S.neueRunde(k1, ['A', 'B'], ['#fff', '#ff0'], 'schlag');
S.schlagen(st, 0, 0.35); rollen(st);
if (st.dran !== 1) throw new Error('B muss abschlagen');
S.schlagen(st, 0, 0.15); rollen(st);
if (st.dran !== 1) throw new Error('B liegt weiter weg und ist wieder dran');
// Bahn für Bahn: A bleibt dran, bis eingelocht
st = S.neueRunde(k1, ['A', 'B'], ['#fff', '#ff0'], 'bahn');
S.schlagen(st, 0, 0.15); rollen(st);
if (st.dran !== 0) throw new Error('Bahn für Bahn: A bleibt dran');
// Allein: ein Spieler spielt die Bahn zu Ende, danach ist die Runde vorbei
let solo = S.neueRunde(k1, ['Du'], ['#fff'], 'bahn');
for (let i = 0; i < 12 && solo.phase !== 'bahnEnde'; i++) { S.schlagen(solo, 0, 0.12); rollen(solo); if (solo.dran !== 0) throw new Error('allein: falscher Spieler'); }
if (solo.phase !== 'bahnEnde') throw new Error('allein: Bahn endet nicht');
S.naechsteBahn(solo);
if (solo.phase !== 'ende' || S.summe(solo.spieler[0]) < 1) throw new Error('allein: Runde endet nicht');
// Höchstens 10 Schläge pro Bahn
for (let i = 0; i < 12 && st.phase !== 'bahnEnde'; i++) { S.schlagen(st, Math.PI, 0.05); rollen(st); }
if (!st.spieler[0].fertig || st.spieler[0].schlaege !== S.MAX_SCHLAEGE) throw new Error('Schlaggrenze fehlt');
// Wasser: Strafschlag und zurück an die alte Stelle
const kw = { ...K[0], bahnen: [K[0].bahnen[6]] };
st = S.neueRunde(kw, ['A', 'B'], ['#fff', '#ff0'], 'bahn');
S.schlagen(st, 0, 0.5); rollen(st);
const a = st.spieler[0];
if (a.schlaege !== 2 || Math.abs(a.x - kw.bahnen[0].abschlag[0]) > 0.1) throw new Error('Wasser ohne Strafschlag: ' + a.schlaege);

// Wegabstand zum Loch über ein Raster, damit Probeschläge um Kurven herum besser werden
function karte(b) {
  const G = 8, gr = b.groesse || [880, 600], w = Math.ceil(gr[0] / G) + 1, h = Math.ceil(gr[1] / G) + 1;
  const d = new Float32Array(w * h).fill(1e9), q = [];
  const cx = Math.round(b.loch[0] / G), cy = Math.round(b.loch[1] / G); d[cy * w + cx] = 0; q.push([cx, cy]);
  for (let k = 0; k < q.length; k++) {
    const [x, y] = q[k], v = d[y * w + x];
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nx = x + dx, ny = y + dy;
      if (nx < 0 || ny < 0 || nx >= w || ny >= h || d[ny * w + nx] <= v + 1 || !S.frei(b, nx * G, ny * G)) continue;
      d[ny * w + nx] = v + 1; q.push([nx, ny]);
    }
  }
  return (x, y) => { const v = d[Math.round(y / G) * w + Math.round(x / G)]; return v >= 1e9 ? Math.hypot(x - b.loch[0], y - b.loch[1]) + 5000 : v * G; };
}
// Jede Bahn: Abschlag und Loch frei und mit Probeschlägen in höchstens Par + 4 lösbar
const probleme = [];
for (const kurs of K) kurs.bahnen.forEach((b, bi) => {
  if (!S.frei(b, b.abschlag[0], b.abschlag[1]) || !S.frei(b, b.loch[0], b.loch[1])) probleme.push(kurs.id + ' ' + (bi + 1) + ' blockiert');
  const r = seeded(bi * 97 + kurs.id.length * 13 + 1), kk = { ...kurs, bahnen: [b] }, weg = karte(b);
  let t = S.neueRunde(kk, ['A'], ['#fff'], 'schlag');
  for (let n = 0; n < b.par + 4 && !t.spieler[0].fertig; n++) {
    let best = null, bs = 1e9; const snap = JSON.stringify(t);
    for (let v = 0; v < 140; v++) {
      const u = JSON.parse(snap); u.kurs = kk;
      S.schlagen(u, r() * Math.PI * 2, 0.08 + r() * 0.92); rollen(u);
      const s = u.spieler[0], sc = s.fertig ? -s.schlaege : weg(s.x, s.y) + s.schlaege * 40;
      if (sc < bs) { bs = sc; best = u; }
      if (s.fertig) break;
    }
    t = best;
  }
  if (!t.spieler[0].fertig || t.spieler[0].schlaege > b.par + 4) probleme.push(kurs.id + ' ' + (bi + 1) + ' kaum lösbar');
});
if (probleme.length) throw new Error(probleme.join('; '));
console.log('ok');
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node fehlt")
def test_regeln_und_bahnen():
    out = subprocess.run(["node", "-e", NODE_TEST, str(QML / "spiel.js"), str(QML / "kurse.js")],
                         capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr
    assert out.stdout.startswith("ok")


def test_einbindung():
    for f in ("bin/gibeon-minigolf", "gibeon-minigolf.desktop", "gibeon-minigolf.svg", "gibeon_minigolf/__main__.py",
              "gibeon_minigolf/qml/Main.qml", "gibeon_minigolf/qml/Punktezeile.qml", "gibeon_minigolf/qml/KnopfHell.qml",
              "gibeon_minigolf/qml/spiel.js", "gibeon_minigolf/qml/kurse.js", "gibeon_minigolf/qml/minigolf-symbol.svg"):
        assert (APP / f).exists(), f
    desktop = (APP / "gibeon-minigolf.desktop").read_text(encoding="utf-8")
    assert "Exec=gibeon-minigolf" in desktop and "Categories=Game;" in desktop
    cf = (ROOT / "image/Containerfile").read_text(encoding="utf-8")
    assert "/usr/lib/gibeon-minigolf/gibeon_minigolf" in cf and "/usr/lib/gibeon-minigolf/gibeon_minigolf/qml/Main.qml" in cf
    assert '"gibeon-minigolf.desktop"' in (ROOT / "theme/apps/creative-apps-sync").read_text(encoding="utf-8")


def test_startmenue_spiele_und_symbol():
    import sys
    sys.path.insert(0, str(ROOT / "shell"))
    apps = pytest.importorskip("creative_shell.apps")
    e = apps.AppEntry("gibeon-minigolf.desktop", "", "gibeon-minigolf.desktop", "", "", "", "true", False)
    e.categories = ["Game", "SportsGame"]
    assert apps.category_of(e) == "Spiele"
    assert not apps.is_foreign(e)
    svg = (APP / "gibeon-minigolf.svg").read_text(encoding="utf-8")
    assert '<rect x="4" y="4" width="56" height="56" rx="16" fill="#232836" stroke="#8fb3ff" stroke-width="2"/>' in svg
    assert "Gradient" not in svg and "<text" not in svg
