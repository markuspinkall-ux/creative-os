"""Cut (neu, auf MLT): Projektmodell, Kataloge, Motor und Selbsttest."""
import os
import subprocess
import sys
from pathlib import Path

import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cut"))

from creative_cut import catalog  # noqa: E402
from creative_cut.model import Clip, EffectInst, History, MediaItem, Project, new_id  # noqa: E402

try:
    import mlt7  # noqa: F401
    HAS_MLT = True
except ImportError:
    HAS_MLT = False


def projekt():
    p = Project.new()
    m = MediaItem(new_id(), "/x/a.mp4", "a.mp4", duration=300)
    p.media.append(m)
    v1 = p.video_tracks()[-1]
    a = Clip(new_id(), v1.id, 0, 100, media=m.id)
    b = Clip(new_id(), v1.id, 100, 100, media=m.id, inpoint=50)
    p.clips += [a, b]
    return p, v1, a, b


def test_spuren_und_reihenfolge():
    p = Project.new()
    assert [t.name for t in p.tracks] == ["V2", "V1", "A1", "A2"]
    p.add_track("video")
    p.add_track("audio")
    assert [t.name for t in p.tracks] == ["V3", "V2", "V1", "A1", "A2", "A3"]


def test_teilen_kuerzen_ueberschreiben():
    p, v1, a, b = projekt()
    right = p.split(a, 40)
    assert (a.length, right.start, right.length, right.inpoint) == (40, 40, 60, 40)
    p.make_room(v1.id, 30, 120)                  # überschreibt: a gekürzt, right weg, b vorne gekürzt
    assert a.end == 30 and right not in p.clips and b.start == 120 and b.inpoint == 70
    p.trim_end(b, 10 ** 6)
    assert b.length == p.max_length(b) == 300 - 70


def test_uebergang_ueberlappt_und_laesst_sich_entfernen():
    p, v1, a, b = projekt()
    assert p.add_transition(b, "kreis", 20)
    assert b.start == 80 and b.trans_in == {"key": "kreis", "length": 20}
    p.add_transition(b, "kreis", 30)              # Dauer ändern
    assert b.start == 70
    p.remove_transition(b)
    assert b.start == 100 and not b.trans_in
    assert not p.add_transition(a, "blende", 10)  # nichts davor


def test_ripple_und_luecke():
    p, v1, a, b = projekt()
    p.ripple_delete(a)
    assert b.start == 0
    b.start = 50
    p.close_gap(v1.id, 10)
    assert b.start == 0


def test_speichern_laden_und_rueckgaengig():
    tmp_path = Path(tempfile.mkdtemp())
    p, v1, a, b = projekt()
    b.effects.append(EffectInst("eq", {"saettigung": 0.4}, {"helligkeit": [[0, 0], [50, 0.2]]}))
    b.title = {}
    f = tmp_path / "film.cutp"
    p.save(f)
    q = Project.load(f)
    assert q.clip(b.id).effects[0].keyframes["helligkeit"] == [[0, 0], [50, 0.2]]
    h = History()
    h.push(q, "Löschen")
    q.clips.clear()
    r, label = h.step(q, True)
    assert label == "Löschen" and len(r.clips) == 2
    try:
        Project.from_dict({"format": 1})
    except ValueError:
        pass
    else:
        raise AssertionError("alte Projektdatei wurde angenommen")


def test_kataloge_vollstaendig():
    keys = [e.key for e in catalog.EFFECTS]
    assert len(keys) == len(set(keys)) and len(keys) >= 25
    for e in catalog.EFFECTS:
        for prm in e.params:
            assert prm.kind in ("slider", "check", "color", "file", "choice")
            if prm.kind == "slider":
                assert prm.lo <= prm.default <= prm.hi, (e.key, prm.key)
    assert {"farbrad", "lut", "chroma", "stabil", "lautstaerke"} <= set(keys)
    assert len(catalog.TRANSITIONS) >= 10 and len(catalog.TITLE_TEMPLATES) >= 4


def test_im_system_eingebaut():
    cf = (ROOT / "image" / "Containerfile").read_text(encoding="utf-8")
    assert "dnf install -y --skip-unavailable mlt python3-mlt frei0r-plugins" in cf
    assert "COPY cut/creative_cut /usr/lib/creative-cut/creative_cut" in cf
    assert cf.count("/usr/bin/creative-cut --selftest") == 1        # nur der neue (nicht-fatale) Selbsttest
    launcher = (ROOT / "cut" / "creative-cut").read_text(encoding="utf-8")
    assert "python3 -m creative_cut" in launcher


@unittest.skipUnless(HAS_MLT, "MLT (python3-mlt) ist hier nicht installiert")
def test_selbsttest_mit_export():
    tmp_path = Path(tempfile.mkdtemp())
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", HOME=str(tmp_path), XDG_RUNTIME_DIR=str(tmp_path),
               PYTHONPATH=str(ROOT / "cut"))
    out = subprocess.run([sys.executable, "-m", "creative_cut", "--selftest"], capture_output=True, text=True,
                         env=env, timeout=300, cwd=str(ROOT / "cut"))
    assert "Selbsttest bestanden" in out.stdout, out.stderr[-3000:]


class CutTests(unittest.TestCase):
    """Für `python3 -m unittest` (im Build ohne pytest)."""


for _name, _fn in list(globals().items()):
    if _name.startswith("test_") and callable(_fn):
        setattr(CutTests, _name, staticmethod(_fn))
