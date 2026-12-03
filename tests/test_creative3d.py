"""Tests für 3D Studio: Skelett (Vorlage, Gewichte, GLB mit Skin).

python3 -m unittest tests/test_creative3d.py   (braucht numpy)
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "creative3d"))

try:
    import numpy as np
    HAVE = True
except ImportError:
    HAVE = False


try:
    import creative3d_rig as R
except ImportError:
    R = None


def stick_figure(t_pose=False):
    """Einfache Punktwolke in Menschenform (Y oben, 2 m hoch)."""
    pts = []
    def line(a, b, n=80, r=0.06):
        a, b = np.array(a), np.array(b)
        for t in np.linspace(0, 1, n):
            c = a + t * (b - a)
            for ang in np.linspace(0, 2 * np.pi, 8, endpoint=False):
                pts.append(c + [r * np.cos(ang), 0, r * np.sin(ang)])
    line((0, 1.0, 0), (0, 1.85, 0), r=0.15)
    for s in (1, -1):
        line((s * 0.1, 0.0, 0), (s * 0.1, 0.98, 0))
        line((s * 0.3, 1.58, 0), (s * 0.9, 1.58, 0)) if t_pose else line((s * 0.3, 1.58, 0), (s * 0.4, 0.95, 0))
    return np.array(pts)


def tube(centers, radii, seg=10):
    """Röhre als Dreiecksnetz entlang von Mittelpunkten (Ringe in der XZ-Ebene)."""
    verts, faces = [], []
    for c, r in zip(centers, radii):
        for k in range(seg):
            a = 2 * np.pi * k / seg
            verts.append([c[0] + r * np.cos(a), c[1], c[2] + r * np.sin(a)])
    for i in range(len(centers) - 1):
        for k in range(seg):
            a, b = i * seg + k, i * seg + (k + 1) % seg
            faces += [[a, b, a + seg], [b, b + seg, a + seg]]
    return np.array(verts), np.array(faces)


def figure_with_hair():
    """Figur aus Röhren; eine lange Haarsträhne hängt vom Kopf bis neben den linken Oberarm."""
    parts = []
    ys = np.linspace(1.0, 1.85, 18)
    parts.append(tube([(0, y, 0) for y in ys], [0.15] * len(ys)))
    hair = [(0, 1.85, 0)] + [(x, 1.85, 0.12) for x in (0.1, 0.2, 0.3)] + [(0.3, y, 0.12) for y in np.linspace(1.78, 1.42, 9)]
    parts.append(tube(hair, [0.15] + [0.035] * (len(hair) - 1)))
    for s in (1, -1):
        ys = np.linspace(0.0, 0.98, 20)
        parts.append(tube([(s * 0.1, y, 0) for y in ys], [0.06] * len(ys)))
        arm = [(s * (0.3 + 0.1 * t), 1.58 - 0.63 * t, 0) for t in np.linspace(0, 1, 14)]
        parts.append(tube(arm, [0.05] * len(arm)))
    verts, faces, off = [], [], 0
    for v, f in parts:
        verts.append(v)
        faces.append(f + off)
        off += len(v)
    return np.concatenate(verts), np.concatenate(faces)


@unittest.skipUnless(HAVE and R, "numpy fehlt")
class Skeleton(unittest.TestCase):
    def test_hair_follows_head_not_arm(self):
        v, f = figure_with_hair()
        joints = R.fit_template(v)
        for s, name in ((1, "Left"), (-1, "Right")):            # Gelenke auf die Arme der Röhrenfigur setzen
            joints[name + "Shoulder"] = np.array([s * 0.15, 1.58, 0.0])
            joints[name + "Arm"] = np.array([s * 0.3, 1.58, 0.0])
            joints[name + "ForeArm"] = np.array([s * 0.35, 1.27, 0.0])
            joints[name + "Hand"] = np.array([s * 0.4, 0.95, 0.0])
        tip = (np.abs(v[:, 0] - 0.3) < 0.05) & (np.abs(v[:, 2] - 0.12) < 0.05) & (v[:, 1] < 1.52) & (v[:, 1] > 1.4)
        self.assertGreater(tip.sum(), 5)
        names = np.array(R.NAMES)
        idx, w = R.skin_weights(v, joints)                       # Luftlinie: der Arm zieht mit
        self.assertTrue(any(n.startswith("Left") for n in names[idx[tip, 0]]))
        idx, w = R.skin_weights(v, joints, faces=f)               # entlang der Oberfläche: Kopf
        self.assertTrue(np.allclose(w.sum(1), 1, atol=1e-5))
        for row_idx, row_w in zip(idx[tip], w[tip]):
            arm = sum(wt for j, wt in zip(row_idx, row_w) if names[j].startswith(("LeftShoulder", "LeftArm", "LeftFore", "LeftHand")))
            self.assertLess(arm, 0.05)

    def test_geodesic_follows_surface(self):
        # U-Form: zwei Stäbe, nur oben verbunden – unten nah beieinander, über die Fläche aber weit weg
        pts = [(x, y, 0) for x in (0.0, 0.05) for y in np.linspace(0, 1, 21)]
        pts = np.array(pts)
        edges = [(i, i + 1) for i in range(20)] + [(21 + i, 22 + i) for i in range(20)] + [(20, 41)]
        start, nbrs, length = R._graph(pts, np.array(edges))
        d = R.geodesic(start, nbrs, length, np.array([0]), np.array([0.0]), 10.0)
        self.assertAlmostEqual(d[20], 1.0, 5)
        self.assertAlmostEqual(d[21], 2.05, 5)                   # Luftlinie wären nur 0,05

    def test_template_follows_pose(self):
        down = R.fit_template(stick_figure(False))
        tpose = R.fit_template(stick_figure(True))
        self.assertLess(down["LeftHand"][1], down["LeftArm"][1] - 0.3)          # Arme hängen
        self.assertAlmostEqual(tpose["LeftHand"][1], tpose["LeftArm"][1], 2)    # Arme waagerecht
        self.assertGreater(tpose["LeftHand"][0], 0.7)
        self.assertLess(down["RightHand"][0], 0)                                # rechts = −X

    def test_weights_stay_on_their_side(self):
        v = stick_figure(False)
        joints = R.fit_template(v)
        idx, w = R.skin_weights(v, joints)
        self.assertTrue(np.allclose(w.sum(1), 1, atol=1e-5))
        left_arm = v[:, 0] > 0.33
        names = np.array(R.NAMES)[idx[left_arm, 0]]
        self.assertTrue(all(n.startswith("Left") for n in names))

    def test_glb_with_skin_and_animation(self):
        import tempfile, os
        v = stick_figure(False)
        faces = np.array([[i, i + 1, i + 2] for i in range(0, len(v) - 3, 3)])
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "f.glb")
            R.write_glb(path, v, faces, np.full((len(v), 3), 200, np.uint8), None,
                        R.fit_template(v), R.probe_animation())
            gltf, binary = R.read_glb(path)
        self.assertEqual(len(gltf["skins"][0]["joints"]), len(R.NAMES))
        self.assertTrue(all(gltf["nodes"][j]["name"].startswith("mixamorig:") for j in gltf["skins"][0]["joints"]))
        self.assertEqual(gltf["animations"][0]["name"], "Winken")
        attrs = gltf["meshes"][0]["primitives"][0]["attributes"]
        self.assertTrue({"POSITION", "COLOR_0", "JOINTS_0", "WEIGHTS_0"} <= set(attrs))
        self.assertEqual(gltf["buffers"][0]["byteLength"], len(binary))
        for view in gltf["bufferViews"]:
            self.assertEqual(view["byteOffset"] % 4, 0)

    def test_glb_without_skeleton(self):
        import tempfile, os
        v = stick_figure(False)
        faces = np.array([[0, 1, 2]])
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "f.glb")
            R.write_glb(path, v, faces)
            gltf, _ = R.read_glb(path)
        self.assertNotIn("skins", gltf)
        self.assertEqual(len(gltf["nodes"]), 1)


class Innenschichten(unittest.TestCase):
    @staticmethod
    def _wuerfel(groesse, n=40):
        import numpy as np
        g = np.linspace(-groesse, groesse, n)
        verts, faces = [], []
        for achse in range(3):
            for seite in (-groesse, groesse):
                start = len(verts)
                for a in g:
                    for b in g:
                        p = [0.0, 0.0, 0.0]
                        p[achse] = seite
                        p[(achse + 1) % 3] = a
                        p[(achse + 2) % 3] = b
                        verts.append(p)
                for i in range(n - 1):
                    for j in range(n - 1):
                        k = start + i * n + j
                        faces += [[k, k + 1, k + n], [k + 1, k + n + 1, k + n]]
        return np.array(verts), np.array(faces)

    def test_innerer_wuerfel_faellt_weg(self):
        import numpy as np
        import creative3d_rig as R
        va, fa = self._wuerfel(1.0)
        vb, fb = self._wuerfel(0.6)
        v = np.concatenate([va, vb])
        f = np.concatenate([fa, fb + len(va)])
        keep, faces = R.remove_hidden(v, f, directions=32)
        self.assertTrue(keep[: len(va)].all())
        self.assertFalse(keep[len(va):].any())
        self.assertEqual(len(faces), len(fa))
