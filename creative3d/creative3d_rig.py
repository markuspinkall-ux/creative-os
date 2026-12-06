"""3D Studio – Skelett für Figuren (nur numpy, läuft im System-Python).

- Vorlage: menschliches Skelett mit Mixamo-Namen („mixamorig:Hips“ …), die
  KI-Animationswerkzeuge und Engines kennen. Wird an die Größe der Figur angepasst.
- Gewichtung: jeder Punkt der Oberfläche folgt den (bis zu) 4 nächsten Knochen – gemessen
  entlang der Oberfläche, nicht in Luftlinie (wie „Automatische Gewichte“ in Blender, nur
  einfacher). So zieht das andere Bein nicht an der Hose und die Schulter nicht an Ohren oder
  Haaren. Danach werden die Übergänge geglättet. Ohne Dreiecke (Punktwolke): Luftlinie.
- Export: GLB 2.0 mit Netz, Farben, Skin und optional einer kurzen Probe-Bewegung.

Koordinaten wie im Export von 3D Studio: Y oben, die Figur schaut nach +Z,
ihre linke Seite liegt bei +X.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import math
import struct

import numpy as np

PREFIX = "mixamorig:"

# Name, Elternteil, Anzeigename
JOINTS = [
    ("Hips", None, tr("Hüfte")),
    ("Spine", "Hips", tr("Rücken unten")),
    ("Spine1", "Spine", tr("Rücken Mitte")),
    ("Spine2", "Spine1", "Brust"),
    ("Neck", "Spine2", "Hals"),
    ("Head", "Neck", "Kopf"),
    ("HeadTop_End", "Head", "Scheitel"),
    ("LeftShoulder", "Spine2", tr("Schlüsselbein links")),
    ("LeftArm", "LeftShoulder", "Schulter links"),
    ("LeftForeArm", "LeftArm", "Ellbogen links"),
    ("LeftHand", "LeftForeArm", "Hand links"),
    ("RightShoulder", "Spine2", tr("Schlüsselbein rechts")),
    ("RightArm", "RightShoulder", "Schulter rechts"),
    ("RightForeArm", "RightArm", "Ellbogen rechts"),
    ("RightHand", "RightForeArm", "Hand rechts"),
    ("LeftUpLeg", "Hips", tr("Hüftgelenk links")),
    ("LeftLeg", "LeftUpLeg", "Knie links"),
    ("LeftFoot", "LeftLeg", tr("Knöchel links")),
    ("LeftToeBase", "LeftFoot", "Zehen links"),
    ("RightUpLeg", "Hips", tr("Hüftgelenk rechts")),
    ("RightLeg", "RightUpLeg", "Knie rechts"),
    ("RightFoot", "RightLeg", tr("Knöchel rechts")),
    ("RightToeBase", "RightFoot", "Zehen rechts"),
]
NAMES = [j[0] for j in JOINTS]
PARENT = {j[0]: j[1] for j in JOINTS}
LABEL = {j[0]: j[2] for j in JOINTS}
INDEX = {name: i for i, name in enumerate(NAMES)}


def mirror_name(name):
    if name.startswith("Left"):
        return "Right" + name[4:]
    if name.startswith("Right"):
        return "Left" + name[5:]
    return None


def side(name):
    return 1 if name.startswith("Left") else -1 if name.startswith("Right") else 0


# ---- Vorlage einpassen -------------------------------------------------------------------

def fit_template(vertices):
    """Gelenke grob an die Figur anpassen → {Name: np.array([x, y, z])}.
    Proportionen eines Menschen relativ zur Höhe; ausgestreckte Arme (T-Pose)
    werden an der Breite der Figur erkannt."""
    v = np.asarray(vertices, dtype=np.float64)
    lo, hi = v.min(0), v.max(0)
    height = max(hi[1] - lo[1], 1e-6)
    cx, cz = float(np.median(v[:, 0])), float(np.median(v[:, 2]))
    half_width = max(hi[0] - cx, cx - lo[0])
    y = lambda f: lo[1] + f * height  # noqa: E731
    H = height
    j = {
        "Hips": (cx, y(0.52), cz), "Spine": (cx, y(0.59), cz), "Spine1": (cx, y(0.66), cz),
        "Spine2": (cx, y(0.73), cz), "Neck": (cx, y(0.83), cz), "Head": (cx, y(0.87), cz),
        "HeadTop_End": (cx, hi[1], cz),
    }
    t_pose = half_width > 0.33 * H
    for s, name in ((1, "Left"), (-1, "Right")):
        j[name + "Shoulder"] = (cx + s * 0.06 * H, y(0.80), cz)
        j[name + "Arm"] = (cx + s * 0.16 * H, y(0.80), cz)
        if t_pose:
            reach = max(half_width * 0.92, 0.30 * H)
            j[name + "ForeArm"] = (cx + s * (0.16 * H + (reach - 0.16 * H) * 0.5), y(0.80), cz)
            j[name + "Hand"] = (cx + s * reach, y(0.80), cz)
        else:
            j[name + "ForeArm"] = (cx + s * 0.19 * H, y(0.63), cz)
            j[name + "Hand"] = (cx + s * 0.21 * H, y(0.49), cz)
        j[name + "UpLeg"] = (cx + s * 0.09 * H, y(0.50), cz)
        j[name + "Leg"] = (cx + s * 0.09 * H, y(0.27), cz)
        j[name + "Foot"] = (cx + s * 0.09 * H, y(0.05), cz)
        j[name + "ToeBase"] = (cx + s * 0.09 * H, lo[1], cz + 0.07 * H)
    return {name: np.array(j[name], dtype=np.float64) for name in NAMES}


# ---- Haut-Gewichte ------------------------------------------------------------------------

def _segments(joints):
    """Ein Knochenstück je Gelenk mit Kindern (zum ersten/mittleren Kind), Blätter mit kurzem Fortsatz."""
    children = {n: [c for c in NAMES if PARENT[c] == n] for n in NAMES}
    segs = []
    for name in NAMES:
        a = joints[name]
        kids = children[name]
        if name == "Hips":
            b = joints["Spine"]
        elif name == "Spine2":
            b = joints["Neck"]
        elif kids:
            b = joints[kids[0]]
        else:
            parent = joints[PARENT[name]]
            d = a - parent
            b = a + d * 0.35
        segs.append((a, b))
    return segs


def _point_segment_distance(p, a, b):
    ab = b - a
    denom = float(ab @ ab)
    if denom < 1e-12:
        return np.linalg.norm(p - a, axis=1)
    t = np.clip(((p - a) @ ab) / denom, 0.0, 1.0)
    return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)


def _euclid_distances(v, joints, height):
    """Luftlinie Punkt → Knochenstück, Glieder der anderen Körperseite bekommen einen Aufschlag."""
    center = joints["Hips"][0]
    margin = 0.03 * height
    dist = np.empty((len(v), len(NAMES)))
    vside = np.where(v[:, 0] > center + margin, 1, np.where(v[:, 0] < center - margin, -1, 0))
    for i, (name, (a, b)) in enumerate(zip(NAMES, _segments(joints))):
        d = _point_segment_distance(v, a, b)
        if name == "Hips":                       # Becken: auch die Linie zwischen den Hüftgelenken
            d = np.minimum(d, _point_segment_distance(v, joints["LeftUpLeg"], joints["RightUpLeg"]))
            d = np.minimum(d, _point_segment_distance(v, a, (joints["LeftUpLeg"] + joints["RightUpLeg"]) / 2))
        s = side(name)
        if s:                                   # Glieder der anderen Körperseite meiden
            d = np.where(vside == -s, d * 4.0 + 0.1 * height, d)
        dist[:, i] = d
    return dist, vside


def _weld(v, faces, height):
    """Punkte an gleicher Stelle zusammenfassen (Nähte der Textur trennen das Netz sonst)."""
    key = np.round(v / max(1e-5 * height, 1e-9)).astype(np.int64)
    _u, first, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.reshape(-1)
    f = inverse[np.asarray(faces, dtype=np.int64).reshape(-1, 3)]
    edges = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    edges = edges[edges[:, 0] != edges[:, 1]]
    edges = np.unique(np.sort(edges, axis=1), axis=0)
    return v[first], inverse, edges


MAX_GRAPH = 60000


def _coarsen(points, edges, height, target=MAX_GRAPH):
    """Punkte in kleine Würfel zusammenfassen (TRELLIS liefert bis zu 1 Mio. Punkte) – die Wege
    entlang der Oberfläche bleiben erhalten, die Rechnung dauert Sekunden statt Minuten."""
    cell = height / 150
    for _ in range(8):
        key = np.floor(points / cell).astype(np.int64)
        _u, cid = np.unique(key, axis=0, return_inverse=True)
        cid = cid.reshape(-1)
        if cid.max() + 1 <= target:
            break
        cell *= 1.3
    n = cid.max() + 1
    centers = np.zeros((n, 3))
    np.add.at(centers, cid, points)
    centers /= np.bincount(cid, minlength=n)[:, None]
    e = cid[edges]
    e = e[e[:, 0] != e[:, 1]]
    e = np.unique(np.sort(e, axis=1), axis=0)
    return centers, cid, e


def remove_floaters(vertices, faces):
    """Lose Teilchen entfernen, die TRELLIS manchmal neben die Figur setzt (schwebende Platten,
    Kügelchen). Behalten wird alles, was groß ist oder im Bereich des Körpers liegt (Kopfhörer,
    Brille, Schmuck). → (Maske der behaltenen Punkte, neue Dreiecke mit neu nummerierten Punkten)"""
    v = np.asarray(vertices, dtype=np.float64)
    f = np.asarray(faces, dtype=np.int64).reshape(-1, 3)
    height = float(np.ptp(v[:, 1])) or 1.0
    points, inverse, edges = _weld(v, f, height)
    parent = np.arange(len(points))
    # Zusammenhang per wiederholtem Minimum über die Kanten (schnell in numpy)
    label = np.arange(len(points))
    while True:
        lo = np.minimum(label[edges[:, 0]], label[edges[:, 1]])
        new = label.copy()
        np.minimum.at(new, edges[:, 0], lo)
        np.minimum.at(new, edges[:, 1], lo)
        new = new[new]
        if np.array_equal(new, label):
            break
        label = new
    del parent
    sizes = np.bincount(label, minlength=len(points))
    main = int(np.argmax(sizes))
    body = points[label == main]
    rng = np.random.default_rng(0)
    probe = body[rng.choice(len(body), min(len(body), 30000), replace=False)]
    margin = 0.02 * height
    keep_comp = np.zeros(len(points), bool)
    for comp in np.unique(label):
        members = np.flatnonzero(label == comp)
        if comp == main or sizes[comp] >= 0.25 * sizes[main]:
            keep_comp[members] = True
            continue
        # Teile, die den Körper berühren (Kopfhörer, Brille, Gürtelschnalle), bleiben – Schwebendes nicht
        sample = points[members[rng.choice(len(members), min(len(members), 300), replace=False)]]
        gap = min(np.min(np.linalg.norm(probe - p, axis=1)) for p in sample)
        if gap <= margin:
            keep_comp[members] = True
    keep = keep_comp[inverse]
    good = keep[f].all(axis=1)
    remap = np.full(len(v), -1)
    remap[keep] = np.arange(keep.sum())
    return keep, remap[f[good]]


def _graph(points, edges):
    """Nachbarschaft als CSR (Startindex je Punkt, Nachbarn, Kantenlängen)."""
    both = np.concatenate([edges, edges[:, ::-1]])
    order = np.argsort(both[:, 0], kind="stable")
    both = both[order]
    length = np.linalg.norm(points[both[:, 0]] - points[both[:, 1]], axis=1)
    start = np.searchsorted(both[:, 0], np.arange(len(points) + 1))
    return start, both[:, 1], length


def geodesic(start, nbrs, length, seeds, seed_dist, cutoff):
    """Kürzeste Wege entlang der Oberfläche von mehreren Startpunkten aus (Dijkstra, bis cutoff)."""
    import heapq
    n = len(start) - 1
    dist = np.full(n, np.inf)
    st, nb, ln = start.tolist(), nbrs.tolist(), length.tolist()
    best = {}
    heap = []
    for s, d in zip(seeds.tolist(), seed_dist.tolist()):
        if d < best.get(s, math.inf):
            best[s] = d
            heap.append((d, s))
    heapq.heapify(heap)
    done = set()
    while heap:
        d, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        dist[u] = d
        for k in range(st[u], st[u + 1]):
            w = nb[k]
            nd = d + ln[k]
            if nd < cutoff and nd < best.get(w, math.inf) and w not in done:
                best[w] = nd
                heapq.heappush(heap, (nd, w))
    return dist


def _top_weights(dist, height, influences, soft=False):
    """Die nächsten Knochen gewichten. soft: weicher Übergang nach dem Abstand zum nächsten
    Knochen (für Abstände entlang der Oberfläche – auch weit entfernte Haarspitzen bleiben
    dann eindeutig beim Kopf)."""
    k = min(influences, dist.shape[1])
    idx = np.argsort(dist, axis=1)[:, :k]
    d = np.take_along_axis(dist, idx, axis=1)
    if soft:
        w = np.exp(-(d - d[:, :1]) / (0.04 * height))
    else:
        w = 1.0 / np.maximum(d, 1e-4 * height) ** 4
    w[~np.isfinite(d)] = 0.0
    w /= np.maximum(w.sum(axis=1, keepdims=True), 1e-30)
    return idx, w


def _dense(idx, w, n_bones):
    full = np.zeros((len(idx), n_bones))
    np.put_along_axis(full, idx, w, axis=1)
    return full


def skin_weights(vertices, joints, influences=4, faces=None):
    """→ (Gelenk-Indizes uint16 [N,4], Gewichte float32 [N,4], Summe je Zeile = 1).

    Mit faces: Abstand entlang der Oberfläche (siehe Kopf der Datei), sonst Luftlinie."""
    v = np.asarray(vertices, dtype=np.float64)
    height = max(joints["HeadTop_End"][1] - joints["LeftToeBase"][1], 1e-6)
    use_surface = faces is not None and len(faces) > 0 and len(v) > 3
    if not use_surface:
        dist, _ = _euclid_distances(v, joints, height)
        idx, w = _top_weights(dist, height, influences)
    else:
        points, inverse, edges = _weld(v, faces, height)
        if len(points) > MAX_GRAPH:            # große Netze: auf ein gröberes Raster zusammenfassen
            points, inverse2, edges = _coarsen(points, edges, height)
            inverse = inverse2[inverse]
        euclid, pside = _euclid_distances(points, joints, height)
        start, nbrs, length = _graph(points, edges)
        nearest = np.argmin(euclid, axis=1)
        geo = np.full_like(euclid, np.inf)
        cutoff = math.inf                       # ganze Oberfläche (lange Haare, Mäntel …)
        for b, name in enumerate(NAMES):
            mine = np.flatnonzero(nearest == b)
            s = side(name)
            if s:                                   # Startpunkte nur auf der eigenen Körperseite
                mine = mine[pside[mine] == s]
            if not len(mine):
                mine = np.array([int(np.argmin(euclid[:, b]))])
            # Startpunkte: die Haut direkt um den Knochen – nicht Haare oder Kleidung, die nur in seiner Nähe hängen
            near = euclid[mine, b]
            limit = min(np.quantile(near, 0.35), near.min() + 0.04 * height)
            seeds = mine[euclid[mine, b] <= limit]
            geo[:, b] = geodesic(start, nbrs, length, seeds, euclid[seeds, b], cutoff)
        # Teile ohne Verbindung zum Körper (lose Augen, Schmuck …): Luftlinie
        lonely = ~np.isfinite(geo).any(axis=1)
        geo[lonely] = euclid[lonely]
        idx, w = _top_weights(geo, height, influences, soft=True)
        full = _dense(idx, w, len(NAMES))
        # Übergänge glätten: zweimal mit den Nachbarn mitteln
        deg = np.maximum(np.diff(start), 1)
        src = np.repeat(np.arange(len(points)), np.diff(start))
        for _ in range(2):
            acc = np.zeros_like(full)
            np.add.at(acc, src, full[nbrs])
            full = 0.5 * full + 0.5 * acc / deg[:, None]
        k = min(influences, len(NAMES))
        idx = np.argsort(-full, axis=1)[:, :k]
        w = np.take_along_axis(full, idx, axis=1)
        w /= np.maximum(w.sum(axis=1, keepdims=True), 1e-30)
        idx, w = idx[inverse], w[inverse]
    w = np.array(w)
    w[w < 0.01] = 0.0                            # winzige Einflüsse weglassen
    w /= np.maximum(w.sum(axis=1, keepdims=True), 1e-30)
    return idx.astype(np.uint16), w.astype(np.float32)


# ---- GLB schreiben -------------------------------------------------------------------------

def _quat(axis, degrees):
    ax = np.asarray(axis, dtype=np.float64)
    ax = ax / np.linalg.norm(ax)
    h = math.radians(degrees) / 2
    return [*(ax * math.sin(h)), math.cos(h)]


def probe_animation():
    """Kurze Probe-Bewegung: linker Arm hebt sich und winkt, Kopf nickt."""
    t = [0.0, 0.6, 1.0, 1.4, 1.8, 2.4]
    return {
        "Winken": {
            "LeftArm": (t, [_quat([0, 0, 1], a) for a in (0, 75, 75, 75, 75, 0)]),
            "LeftForeArm": (t, [_quat([0, 0, 1], a) for a in (0, 40, 70, 40, 70, 0)]),
            "Head": (t, [_quat([1, 0, 0], a) for a in (0, 8, 0, 8, 0, 0)]),
        }
    }


class _Bin:
    def __init__(self):
        self.data = bytearray()
        self.views = []
        self.accessors = []

    def add(self, array, component, kind, target=None, normalized=False, minmax=False):
        array = np.ascontiguousarray(array)
        while len(self.data) % 4:
            self.data.append(0)
        view = {"buffer": 0, "byteOffset": len(self.data), "byteLength": array.nbytes}
        if target:
            view["target"] = target
        self.data += array.tobytes()
        self.views.append(view)
        acc = {"bufferView": len(self.views) - 1, "componentType": component,
               "count": int(array.shape[0]), "type": kind}
        if normalized:
            acc["normalized"] = True
        if minmax:
            flat = array.reshape(array.shape[0], -1)
            acc["min"] = [float(x) for x in flat.min(0)]
            acc["max"] = [float(x) for x in flat.max(0)]
        self.accessors.append(acc)
        return len(self.accessors) - 1


FLOAT, UBYTE, USHORT, UINT = 5126, 5121, 5123, 5125
ARRAY, ELEMENTS = 34962, 34963


def write_glb(path, vertices, faces, colors=None, normals=None, joints=None, animations=None, skin=None):
    """GLB schreiben. joints = {Name: Position} oder None (dann ohne Skelett).
    skin = fertiges Ergebnis von skin_weights (spart das zweite Berechnen)."""
    v = np.asarray(vertices, dtype=np.float32)
    f = np.asarray(faces, dtype=np.uint32).reshape(-1)
    b = _Bin()
    attributes = {"POSITION": b.add(v, FLOAT, "VEC3", ARRAY, minmax=True)}
    if normals is not None:
        n = np.asarray(normals, dtype=np.float32)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        attributes["NORMAL"] = b.add(n, FLOAT, "VEC3", ARRAY)
    if colors is not None:
        c = np.asarray(colors)
        if c.dtype != np.uint8:
            c = np.clip(np.asarray(c, dtype=np.float64) * (255 if c.max() <= 1.0 else 1), 0, 255).astype(np.uint8)
        if c.shape[1] == 3:
            c = np.concatenate([c, np.full((len(c), 1), 255, np.uint8)], axis=1)
        attributes["COLOR_0"] = b.add(c, UBYTE, "VEC4", ARRAY, normalized=True)
    gltf = {"asset": {"version": "2.0", "generator": "3D Studio"},
            "scene": 0, "scenes": [{"nodes": [0]}],
            "materials": [{"name": tr("Figur"), "pbrMetallicRoughness": {
                "baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": 0.85}}],
            "nodes": [{"name": tr("Figur"), "mesh": 0}]}
    if joints is not None:
        jidx, weights = skin if skin is not None else skin_weights(v, joints, faces=np.asarray(faces).reshape(-1, 3))
        attributes["JOINTS_0"] = b.add(jidx, USHORT, "VEC4", ARRAY)
        attributes["WEIGHTS_0"] = b.add(weights, FLOAT, "VEC4", ARRAY)
        first = 1                                   # Gelenk-Knoten folgen nach dem Netz-Knoten
        children = {n: [c for c in NAMES if PARENT[c] == n] for n in NAMES}
        for name in NAMES:
            pos = joints[name]
            local = pos - joints[PARENT[name]] if PARENT[name] else pos
            node = {"name": PREFIX + name, "translation": [float(x) for x in local]}
            if children[name]:
                node["children"] = [first + INDEX[c] for c in children[name]]
            gltf["nodes"].append(node)
        ibm = np.zeros((len(NAMES), 16), dtype=np.float32)
        for i, name in enumerate(NAMES):
            m = np.eye(4, dtype=np.float32)
            m[:3, 3] = -joints[name]
            ibm[i] = m.T.reshape(-1)                 # glTF: Spalten zuerst
        gltf["skins"] = [{"name": tr("Skelett"), "skeleton": first + INDEX["Hips"],
                          "joints": [first + i for i in range(len(NAMES))],
                          "inverseBindMatrices": b.add(ibm, FLOAT, "MAT4")}]
        gltf["nodes"][0]["skin"] = 0
        gltf["scenes"][0]["nodes"] = [0, first + INDEX["Hips"]]
        if animations:
            gltf["animations"] = []
            for anim_name, tracks in animations.items():
                samplers, channels = [], []
                for joint, (times, rotations) in tracks.items():
                    ti = b.add(np.asarray(times, np.float32), FLOAT, "SCALAR", minmax=True)
                    ro = b.add(np.asarray(rotations, np.float32), FLOAT, "VEC4")
                    samplers.append({"input": ti, "output": ro, "interpolation": "LINEAR"})
                    channels.append({"sampler": len(samplers) - 1,
                                     "target": {"node": first + INDEX[joint], "path": "rotation"}})
                gltf["animations"].append({"name": anim_name, "samplers": samplers, "channels": channels})
    indices = b.add(f, UINT, "SCALAR", ELEMENTS)
    gltf["meshes"] = [{"name": tr("Figur"), "primitives": [{"attributes": attributes, "indices": indices, "material": 0}]}]
    gltf["bufferViews"] = b.views
    gltf["accessors"] = b.accessors
    while len(b.data) % 4:
        b.data.append(0)
    gltf["buffers"] = [{"byteLength": len(b.data)}]
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(b.data)
    with open(path, "wb") as out:
        out.write(struct.pack("<III", 0x46546C67, 2, total))
        out.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        out.write(struct.pack("<II", len(b.data), 0x004E4942) + bytes(b.data))
    return path


def read_glb(path):
    """GLB → (JSON, Binärdaten). Zum Prüfen."""
    with open(path, "rb") as f:
        data = f.read()
    magic, version, total = struct.unpack_from("<III", data, 0)
    if magic != 0x46546C67 or version != 2 or total != len(data):
        raise ValueError(tr("kein gültiges GLB"))
    jlen, jtype = struct.unpack_from("<II", data, 12)
    gltf = json.loads(data[20:20 + jlen])
    blen, btype = struct.unpack_from("<II", data, 20 + jlen)
    if jtype != 0x4E4F534A or btype != 0x004E4942:
        raise ValueError("falsche Chunks")
    return gltf, data[28 + jlen:28 + jlen + blen]


def remove_hidden(vertices, faces, directions=64, resolution=1400):
    """Innenschichten entfernen, die von außen nie zu sehen sind. TRELLIS legt bei Figuren oft
    Haut unter die Kleidung; diese Schichten stechen als kleine Dreiecke durch und ziehen beim
    Bewegen mit. Die Figur wird aus vielen Richtungen betrachtet (Tiefenpuffer aus Punkten);
    ein Dreieck bleibt, wenn es aus mindestens einer Richtung vorne liegt.
    → (Maske der behaltenen Punkte, neue Dreiecke mit neu nummerierten Punkten)"""
    import numpy as np
    v = np.asarray(vertices, dtype=np.float64)
    f = np.asarray(faces, dtype=np.int64).reshape(-1, 3)
    if len(f) == 0:
        return np.ones(len(v), bool), f
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    samples = [(a + b + c) / 3, (4 * a + b + c) / 6, (a + 4 * b + c) / 6, (a + b + 4 * c) / 6]
    probe = samples[0]
    i = np.arange(directions) + 0.5
    phi = np.arccos(1 - 2 * i / directions)
    theta = np.pi * (1 + 5 ** 0.5) * i
    dirs = np.stack([np.cos(theta) * np.sin(phi), np.cos(phi), np.sin(theta) * np.sin(phi)], 1)
    size = float(np.max(v.max(0) - v.min(0))) or 1.0
    edge = float(np.median(np.linalg.norm(a - b, axis=1)))
    res = int(min(resolution, max(32, 0.7 * size / max(edge, 1e-9))))  # Dreieck ≈ 1–2 Pixel, keine Lücken
    eps = max(edge * 1.0, size * 0.0015)
    visible = np.zeros(len(f), bool)
    for d in dirs:
        e1 = np.cross(d, [0.0, 1.0, 0.0])
        if np.linalg.norm(e1) < 0.1:
            e1 = np.cross(d, [1.0, 0.0, 0.0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(d, e1)
        u0 = v @ e1
        w0 = v @ e2
        lo_u, lo_w = u0.min(), w0.min()
        scale = (res - 1) / max(u0.max() - lo_u, w0.max() - lo_w, 1e-9)

        def pix(points):
            px = ((points @ e1 - lo_u) * scale).astype(np.int64)
            py = ((points @ e2 - lo_w) * scale).astype(np.int64)
            return np.clip(py, 0, res - 1) * res + np.clip(px, 0, res - 1)

        depth = np.full(res * res, -np.inf)
        for s in samples + [a, b, c]:
            np.maximum.at(depth, pix(s), s @ d)
        hit = (probe @ d) >= depth[pix(probe)] - eps
        visible |= hit
    used = np.unique(f[visible])
    keep = np.zeros(len(v), bool)
    keep[used] = True
    remap = -np.ones(len(v), np.int64)
    remap[used] = np.arange(len(used))
    return keep, remap[f[visible]]
