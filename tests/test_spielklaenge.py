"""Billard und Minigolf: Die Physik meldet Geräusche, alle Klangdateien sind da, Minigolf-Schlag per Maus."""
import shutil
import subprocess
import wave
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BILLARD = ROOT / "billard/gibeon_billard/qml"
MINIGOLF = ROOT / "minigolf/gibeon_minigolf/qml"

NODE = r"""
const fs = require('fs');
function load(f, names) { const src = fs.readFileSync(f, 'utf8').replace('.pragma library', ''); return new Function(src + ';return {' + names + '};')(); }
const P = load(process.argv[1], 'neuesSpiel,stossen,schritt,kopie');
let st = P.neuesSpiel('training', 1, 3);
P.stossen(st, 0, 1, 0);
const alle = [];
function leeren(x) { (x.klaenge || []).forEach(k => alle.push(k)); x.klaenge = []; }
const b = new Set();
leeren(st);
for (let i = 0; i < 6000 && st.phase === 'rollt'; i++) { P.schritt(st, 1 / 600); (st.klaenge || []).forEach(k => b.add(k.art)); leeren(st); }
alle.forEach(k => b.add(k.art));
const S = load(process.argv[2], 'neueRunde,schlagen,schritt');
const K = load(process.argv[3], 'KURSE').KURSE;
const m = S.neueRunde({ ...K[0], bahnen: [K[0].bahnen[0]] }, ['A'], ['#fff'], 'schlag');
S.schlagen(m, Math.PI, 1);              // mit voller Kraft gegen die Bande hinter dem Abschlag
const g = new Set();
for (let i = 0; i < 6000 && m.phase === 'rollt'; i++) { S.schritt(m, 1 / 180); (m.klaenge || []).forEach(k => { g.add(k.art); alle.push(k); }); m.klaenge = []; }
(m.klaenge || []).forEach(k => g.add(k.art));
if (alle.some(k => !(k.staerke >= 0 && k.staerke <= 1))) throw new Error('Stärke außerhalb 0…1');
console.log(JSON.stringify({ billard: [...b], minigolf: [...g] }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node fehlt")
def test_physik_meldet_geraeusche():
    r = subprocess.run(["node", "-e", NODE, str(BILLARD / "physik.js"), str(MINIGOLF / "spiel.js"), str(MINIGOLF / "kurse.js")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    import json
    a = json.loads(r.stdout)
    assert {"stoss", "kugel", "bande"} <= set(a["billard"])
    assert {"schlag", "wand"} <= set(a["minigolf"])


def test_alle_klaenge_vorhanden():
    for qml, ordner in ((BILLARD, BILLARD / "klang"), (MINIGOLF, MINIGOLF / "klang")):
        text = (qml / "Main.qml").read_text(encoding="utf-8")
        arten = text.split("Klaenge { id: klaenge; an: prefs.ton; arten: [")[1].split("]")[0]
        for art in [x.strip().strip('"') for x in arten.split(",")]:
            with wave.open(str(ordner / f"{art}.wav")) as w:
                assert w.getframerate() == 48000 and w.getnchannels() == 2 and 0.03 < w.getnframes() / 48000 < 1.0, art
        assert "klaenge.abspielen(win.st)" in text and "property bool ton: true" in text


def test_minigolf_schlag_merkt_kraft_vor_dem_zuruecksetzen():
    text = (MINIGOLF / "Main.qml").read_text(encoding="utf-8")
    los = text.index("onReleased: (mouse) => {")
    block = text[los:text.index("}", text.index("S.schlagen", los))]
    assert block.index("var kraft = win.zielKraft") < block.index("win.zielt = false"), \
        "zielKraft ist an zielt gebunden – nach zielt = false wäre sie 0 und der Ball bliebe liegen"
