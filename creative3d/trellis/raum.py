"""3D Studio – Raum für Point-and-Click: aus einem Bild Kulisse, Tiefe, Laufbereich und Figurengröße.

Läuft im TRELLIS-Container (PyTorch und Grafikkarte sind dort schon da). Die Tiefe schätzt MoGe-2
von Microsoft (Code und Modell unter MIT-Lizenz). MoGe selbst liegt nicht im Container, sondern wird
beim Einrichten nach /cache/moge-lib geladen – so muss niemand den großen Container neu laden.

  raum.py --prepare                         MoGe-2 und das Modell laden (beim Einrichten, mit Internet)
  raum.py --image /out/bild.png --out /out  Raum berechnen
  raum.py --selftest                        Hilfsfunktionen prüfen (ohne Grafikkarte und ohne MoGe)

Ergebnis im Ausgabeordner:
  raum.glb / .obj / .stl / .ply   das Bild als Kulisse mit echter Tiefe (Kamera im Ursprung)
  tiefe.png                       Tiefe je Bildpunkt in Millimetern (16 Bit, 0 = unbekannt)
  tiefe-vorschau.png              dasselbe zum Anschauen (hell = nah)
  boden.png                       Laufbereich: weiß = Boden, auf dem die Figur laufen darf
  raum.json                       Kamera, Boden-Ebene und Figurengröße je Bildzeile
Ausgabe: Zeilen „P <prozent> <text>“, am Ende „OK <json>“ oder „ERR <text>“.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

MOGE_COMMIT = "07444410f1e33f402353b99d6ccd26bd31e469e8"
UTILS3D_COMMIT = "3fab839f0be9931dac7c8488eb0e1600c236e183"
LIB = Path(os.environ.get("MOGE_LIB", "/cache/moge-lib"))
MODEL = os.environ.get("RAUM_MODELL", "Ruicheng/moge-2-vitl-normal")
FIGUR_M = 1.75          # Größe der Bezugsfigur für die Größentabelle
BODEN_TOLERANZ_M = 0.06
MAX_NETZ = 640          # längste Seite des Netzes in Punkten


def say(kind, text):
    print(f"{kind} {text}", flush=True)


def progress(pct, text):
    say("P", f"{int(pct)} {text}")


# ---- Geometrie (nur numpy, im Selbsttest prüfbar) ------------------------------------

def up_vector(normals, valid):
    """Richtung „oben“ in Kamera-Koordinaten (OpenCV: y zeigt nach unten) aus nach oben zeigenden Flächen."""
    import numpy as np
    n = normals[valid]
    cand = n[n[:, 1] < -0.6]
    if len(cand) < 50:
        return np.array([0.0, -1.0, 0.0])
    u = cand.mean(axis=0)
    return u / np.linalg.norm(u)


def find_floor(points, normals, valid, tolerance=BODEN_TOLERANZ_M):
    """→ (Maske des Bodens, Normale nach oben, Abstand der Ebene). Der Boden ist die tiefste große
    waagerechte Fläche; danach wird die Ebene genau eingepasst."""
    import numpy as np
    u = up_vector(normals, valid)
    height = points @ u                                     # größer = weiter oben
    flat = valid & ((normals @ u) > 0.85)
    if flat.sum() < 100:
        return np.zeros(valid.shape, bool), u, 0.0
    h = height[flat]
    low = h[h <= np.percentile(h, 50)]
    bins = np.arange(low.min(), low.max() + 0.03, 0.03)
    if len(bins) < 2:
        floor_h = float(np.median(low))
    else:
        counts, edges = np.histogram(low, bins=bins)
        k = int(np.argmax(counts))
        floor_h = float((edges[k] + edges[k + 1]) / 2)
    sel = flat & (np.abs(height - floor_h) < 2 * tolerance)
    pts = points[sel]
    if len(pts) >= 30:                                      # Ebene genau einpassen
        center = pts.mean(axis=0)
        _s, _v, vt = np.linalg.svd(pts - center, full_matrices=False)
        normal = vt[2] if vt[2] @ u > 0 else -vt[2]
        u, floor_h = normal / np.linalg.norm(normal), float(center @ normal)
        height = points @ u
    mask = valid & (np.abs(height - floor_h) < tolerance) & ((normals @ u) > 0.7)
    return mask, u, floor_h


def clean_mask(mask):
    """Löcher schließen, Krümel entfernen, nur größere zusammenhängende Flächen behalten."""
    import numpy as np
    try:
        import cv2
    except ImportError:
        return mask
    m = mask.astype(np.uint8) * 255
    k = max(3, int(min(mask.shape) * 0.01) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, kernel)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, kernel, iterations=2)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    if n <= 1:
        return m > 0
    areas = stats[1:, cv2.CC_STAT_AREA]
    keep = [i + 1 for i, a in enumerate(areas) if a >= max(areas.max() * 0.15, mask.size * 0.002)]
    return np.isin(labels, keep)


def project(p, intrinsics, width, height):
    """Kamerapunkt (OpenCV) → Bildpunkt in Pixeln (Intrinsik normiert wie bei MoGe)."""
    fx, fy, cx, cy = intrinsics[0, 0], intrinsics[1, 1], intrinsics[0, 2], intrinsics[1, 2]
    return (fx * p[0] / p[2] + cx) * width, (fy * p[1] / p[2] + cy) * height


def figure_scale(points, floor, up, intrinsics, step=8):
    """Je Bildzeile mit Boden: wie viele Pixel ein Meter dort hoch ist (für die Figurengröße)."""
    import numpy as np
    h, w = floor.shape
    rows = []
    for y in range(0, h, step):
        xs = np.flatnonzero(floor[y])
        if len(xs) < 3:
            continue
        p = np.median(points[y, xs], axis=0)
        head = p + FIGUR_M * up
        if head[2] <= 0.01 or p[2] <= 0.01:
            continue
        _x0, y0 = project(p, intrinsics, w, h)
        _x1, y1 = project(head, intrinsics, w, h)
        px_per_m = (y0 - y1) / FIGUR_M
        if px_per_m > 0:
            rows.append([int(y), round(float(px_per_m), 2), round(float(p[2]), 3)])
    return rows


def grid_mesh(points, valid, step, depth_jump=0.06):
    """Bildraster → Dreiecke. Zellen über Tiefensprünge (Kante Tisch → Wand) bleiben offen."""
    import numpy as np
    p = points[::step, ::step]
    ok = valid[::step, ::step]
    gh, gw = ok.shape
    idx = np.arange(gh * gw).reshape(gh, gw)
    a, b, c, d = idx[:-1, :-1], idx[:-1, 1:], idx[1:, :-1], idx[1:, 1:]
    z = np.where(ok, p[..., 2], np.nan)
    zz = np.stack([z[:-1, :-1], z[:-1, 1:], z[1:, :-1], z[1:, 1:]])
    with np.errstate(invalid="ignore"):
        good = np.all(np.isfinite(zz), axis=0) & (np.nanmax(zz, axis=0) / np.nanmin(zz, axis=0) < 1 + depth_jump)
    faces = np.concatenate([np.stack([a[good], c[good], b[good]], 1), np.stack([b[good], c[good], d[good]], 1)])
    verts = np.where(ok[..., None], p, 0).reshape(-1, 3)
    ys, xs = np.mgrid[0:gh, 0:gw]
    uv = np.stack([(xs * step + 0.5) / points.shape[1], (ys * step + 0.5) / points.shape[0]], -1).reshape(-1, 2)
    used = np.unique(faces)
    remap = np.full(len(verts), -1)
    remap[used] = np.arange(len(used))
    return verts[used], remap[faces], uv[used]


def to_gltf(v):
    """OpenCV (x rechts, y unten, z vorne) → glTF (x rechts, y oben, z zur Kamera)."""
    import numpy as np
    return np.stack([v[:, 0], -v[:, 1], -v[:, 2]], 1)


# ---- Einrichten ------------------------------------------------------------------------

def prepare():
    progress(5, tr("Lade MoGe-2 (Microsoft, MIT) …"))
    LIB.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "pip", "install", "--quiet", "--no-deps", "--upgrade", "--target", str(LIB),
           f"git+https://github.com/microsoft/MoGe.git@{MOGE_COMMIT}",
           f"git+https://github.com/EasternJournalist/utils3d.git@{UTILS3D_COMMIT}"]
    if subprocess.run(cmd).returncode != 0:
        say("ERR", tr("MoGe-2 ließ sich nicht laden."))
        return 1
    sys.path.insert(0, str(LIB))
    progress(40, tr("Lade das Raum-Modell (≈ 1,3 GB) …"))
    from huggingface_hub import hf_hub_download
    path = hf_hub_download(MODEL, "model.pt")
    import importlib
    importlib.import_module("moge.model.v2")
    say("OK", json.dumps({"model": MODEL, "file": str(path)}))
    return 0


# ---- Raum berechnen ----------------------------------------------------------------------

def generate(image_path, out):
    import numpy as np
    import torch
    from PIL import Image
    sys.path.insert(0, str(LIB))
    try:
        from moge.model.v2 import MoGeModel
    except ImportError:
        say("ERR", tr("Der Raum-Modus ist noch nicht eingerichtet. Bitte in 3D Studio „Raum einrichten“ wählen."))
        return 1
    started = time.time()
    out = Path(out)
    image = Image.open(image_path).convert("RGB")
    longest = 1600
    if max(image.size) > longest:
        image.thumbnail((longest, longest), Image.LANCZOS)
    image.save(out / "eingabe.png")
    w, h = image.size
    device = "cuda" if torch.cuda.is_available() else "cpu"
    progress(10, tr("Lade das Raum-Modell …"))
    model = MoGeModel.from_pretrained(MODEL).to(device).eval()
    progress(30, tr("Schätze die Raumtiefe …"))
    tensor = torch.tensor(np.asarray(image) / 255.0, dtype=torch.float32, device=device).permute(2, 0, 1)
    with torch.no_grad():
        result = model.infer(tensor, use_fp16=device == "cuda")
    points = result["points"].cpu().numpy().astype(np.float64)
    depth = result["depth"].cpu().numpy()
    valid = result["mask"].cpu().numpy() & np.isfinite(depth)
    normals = result["normal"].cpu().numpy() if "normal" in result else np.zeros_like(points)
    intrinsics = result["intrinsics"].cpu().numpy()
    del model, result
    if device == "cuda":
        torch.cuda.empty_cache()
    points[~valid] = 0

    progress(55, tr("Suche den Boden …"))
    floor, up, floor_h = find_floor(points, normals, valid)
    floor = clean_mask(floor) & valid
    scale = figure_scale(points, floor, up, intrinsics)

    progress(65, tr("Speichere Tiefe und Laufbereich …"))
    mm = np.where(valid, np.clip(depth * 1000, 1, 65535), 0).astype(np.uint16)
    Image.fromarray(mm).save(out / "tiefe.png")
    if valid.any():
        d = np.where(valid, depth, np.nan)
        near, far = np.nanpercentile(d, 1), np.nanpercentile(d, 99)
        vis = np.where(valid, 255 * (1 - np.clip((d - near) / max(far - near, 1e-6), 0, 1)), 0)
        Image.fromarray(np.nan_to_num(vis).astype(np.uint8)).save(out / "tiefe-vorschau.png")
    Image.fromarray((floor * 255).astype(np.uint8)).save(out / "boden.png")

    progress(75, tr("Baue die Kulisse als 3D-Modell …"))
    import trimesh
    step = max(1, int(np.ceil(max(w, h) / MAX_NETZ)))
    verts, faces, uv = grid_mesh(points, valid, step)
    mesh = trimesh.Trimesh(to_gltf(verts), faces, process=False)
    mesh.visual = trimesh.visual.TextureVisuals(uv=np.stack([uv[:, 0], 1 - uv[:, 1]], 1),
                                                material=trimesh.visual.material.PBRMaterial(
                                                    baseColorTexture=image, metallicFactor=0.0,
                                                    roughnessFactor=1.0))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from run import export_all
    files = export_all(mesh, out, "raum")
    files.pop("npz", None)                                  # kein Skelett für Räume
    files.update({"tiefe": "tiefe.png", "boden": "boden.png", "raum": "raum.json"})
    if (out / "tiefe-vorschau.png").exists():
        files["tiefe_vorschau"] = "tiefe-vorschau.png"
    fov_x = float(np.degrees(2 * np.arctan(0.5 / intrinsics[0, 0])))
    info = {
        "bild": "eingabe.png", "breite": w, "hoehe": h,
        "kamera": {"fov_x_grad": round(fov_x, 2), "intrinsik_normiert": intrinsics.round(6).tolist(),
                   "koordinaten": tr("OpenCV: x rechts, y unten, z nach vorne, Meter")},
        "boden": {"normale_oben": up.round(5).tolist(), "abstand": round(float(floor_h), 4),
                  "anteil": round(float(floor.mean()), 4)},
        "figur": {"bezugsgroesse_m": FIGUR_M,
                  "zeilen": "[Bildzeile, Pixel pro Meter, Entfernung in m] – Figurgröße in Pixeln = Größe in m × Pixel pro Meter",
                  "pixel_pro_meter": scale},
        "tiefe": {"datei": "tiefe.png", "einheit": "Millimeter", "unbekannt": 0},
        "laufbereich": {"datei": "boden.png", "weiss": "begehbar"},
        "modell": "MoGe-2 (Microsoft, MIT)",
    }
    (out / "raum.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))
    seconds = round(time.time() - started)
    progress(100, tr("Fertig in {seconds} s", seconds=seconds))
    say("OK", json.dumps({"files": files, "input": "eingabe.png", "faces": int(len(faces)), "seconds": seconds,
                          "model": "MoGe-2", "kind": "raum", "floor": round(float(floor.mean()), 3)}))
    return 0


def selftest():
    """Künstlicher Raum: Boden, Rückwand und ein Tisch – Boden muss gefunden, Tisch ausgespart werden."""
    import numpy as np
    w, h = 160, 120
    fx = 0.8
    intr = np.array([[fx, 0, 0.5], [0, fx * w / h, 0.5], [0, 0, 1]])
    ys, xs = np.mgrid[0:h, 0:w]
    rays = np.stack([((xs + 0.5) / w - 0.5) / intr[0, 0], ((ys + 0.5) / h - 0.5) / intr[1, 1], np.ones((h, w))], -1)
    cam_h, wall_z = 1.6, 6.0                       # Kamera 1,6 m über dem Boden (y nach unten: Boden bei y = +1,6)
    t_floor = np.where(rays[..., 1] > 1e-6, cam_h / np.maximum(rays[..., 1], 1e-6), np.inf)
    t_wall = wall_z / rays[..., 2]
    t = np.minimum(t_floor, t_wall)
    pts = rays * t[..., None]
    normals = np.where((t_floor < t_wall)[..., None], [0.0, -1.0, 0.0], [0.0, 0.0, -1.0])
    # Tisch: waagerechte Platte 0,75 m hoch, 2,5–3,5 m entfernt
    table_y = cam_h - 0.75
    t_tab = np.where(rays[..., 1] > 1e-6, table_y / np.maximum(rays[..., 1], 1e-6), np.inf)
    p_tab = rays * t_tab[..., None]
    on_tab = (t_tab < t) & (np.abs(p_tab[..., 0]) < 0.6) & (p_tab[..., 2] > 2.5) & (p_tab[..., 2] < 3.5)
    pts[on_tab] = p_tab[on_tab]
    normals[on_tab] = [0.0, -1.0, 0.0]
    valid = np.ones((h, w), bool)
    floor, up, _ = find_floor(pts, normals, valid)
    truth = (t_floor < t_wall) & ~on_tab
    assert up[1] < -0.99, up
    assert floor[truth].mean() > 0.95 and floor[on_tab].mean() < 0.05 and not floor[~(t_floor < t_wall)].any()
    scale = figure_scale(pts, floor, up, intr)
    assert scale and all(a[1] > b[1] for a, b in zip(scale[1:], scale[:-1])), tr("vorne muss die Figur größer sein")
    near = scale[-1]                               # unterste Zeile: Figur steht nah → passt die Projektion?
    assert near[1] * FIGUR_M > 0 and near[2] > 0
    verts, faces, uv = grid_mesh(pts, valid, 2)
    assert len(faces) > 1000 and uv.min() >= 0 and uv.max() <= 1 and faces.max() < len(verts)
    print("Raum-Rechenteil: Selbsttest bestanden")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--image")
    parser.add_argument("--out")
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    if args.prepare:
        return prepare()
    if not (args.image and args.out):
        parser.error("--image und --out fehlen")
    try:
        return generate(args.image, args.out)
    except Exception as error:  # noqa: BLE001 – Meldung für 3D Studio
        say("ERR", tr("Raum ließ sich nicht berechnen: {error}", error=error))
        raise


if __name__ == "__main__":
    sys.exit(main())
