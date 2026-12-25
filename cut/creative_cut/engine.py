"""Cut-Motor: baut aus dem Projekt eine MLT-Zeitleiste (Tractor) – dieselbe Engine wie Kdenlive.

Aufbau des Tractors (Spur 0 unten):
  0          schwarzer Hintergrund
  1 … a      Tonspuren (Bild ausgeblendet)
  a+1 … n    Videospuren V1 (unten) … Vn (oben), jede per Überblend-Übergang auf den Hintergrund
Alle Spuren werden zusätzlich mit „mix“ hörbar zusammengemischt.

Clips sind Ausschnitte (cuts) der Quellen; Effekte, Bildlage und Blenden hängen als Filter am
Ausschnitt. Übergänge zwischen zwei Clips einer Spur sind MLT-Mixe (wie in Kdenlive).
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import os
import time

import mlt7 as mlt

from . import catalog, titles

_REPO = None


def init():
    global _REPO
    if _REPO is None:
        _REPO = mlt.Factory.init()
    return _REPO


def available(kind, name):
    repo = init()
    lst = {"filter": repo.filters, "transition": repo.transitions, "consumer": repo.consumers,
           "producer": repo.producers}[kind]()
    return any(lst.get_name(i) == name for i in range(lst.count()))


def make_profile(project, width=None, height=None):
    init()
    prof = mlt.Profile()
    w, h = width or project.width, height or project.height
    prof.set_width(w)
    prof.set_height(h)
    prof.set_frame_rate(project.fps_num, project.fps_den)
    prof.set_sample_aspect(1, 1)
    prof.set_display_aspect(w, h)
    prof.set_progressive(1)
    prof.set_colorspace(709)
    prof.set_explicit(1)
    return prof


def interp(keys, frame, default):
    """Linearer Wert zwischen Keyframes [[bild, wert], …]."""
    if not keys:
        return default
    keys = sorted(keys)
    if frame <= keys[0][0]:
        return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f0 <= frame <= f1:
            return v0 + (v1 - v0) * (frame - f0) / max(1, f1 - f0)
    return keys[-1][1]


def anim(keys, fmt=lambda v: f"{v:.6g}"):
    """MLT-Animation „0=1;30=2“ (linear) aus Keyframes."""
    return ";".join(f"{int(f)}={fmt(v)}" for f, v in sorted(keys))


TRANSFORM_DEFAULT = {"x": 0.5, "y": 0.5, "scale": 1.0, "rotation": 0.0, "opacity": 1.0}


def transform_value(clip, key, frame):
    base = clip.transform.get(key, TRANSFORM_DEFAULT[key])
    return interp(clip.transform_keys.get(key), frame, base)


def compositor():
    """Überblendung der Videospuren: qtblend (schnell, Qt) mit Bildschirm, sonst cairoblend/composite."""
    if (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")) and available("transition", "qtblend"):
        return "qtblend"
    if available("transition", "frei0r.cairoblend"):
        return "frei0r.cairoblend"
    return "composite"


class Builder:
    def __init__(self, project, profile, proxies=True):
        self.p = project
        self.prof = profile
        self.proxies = proxies and project.use_proxies
        self._producers = {}
        self.missing = []

    # ---- Quellen ----------------------------------------------------------------------------
    def source(self, media, audio_only=False, speed=1.0):
        path = media.path
        if self.proxies and media.proxy and os.path.exists(media.proxy):
            path = media.proxy
        key = (path, audio_only, round(speed, 3))
        prod = self._producers.get(key)
        if prod is None:
            if abs(speed - 1) > 1e-3:              # Zeitlupe/Zeitraffer, negativ = rückwärts
                prod = mlt.Producer(self.prof, "timewarp", f"{speed:g}:{path}")
            else:
                prod = mlt.Producer(self.prof, path)
            if not prod.is_valid():
                self.missing.append(media.path)
                prod = mlt.Producer(self.prof, "color:#202020")
            if media.kind == "image":
                prod.set("length", 1000000)
                prod.set("out", 999999)
                prod.set("ttl", 1)
            if audio_only:
                prod.set("video_index", -1)
            self._producers[key] = prod
        return prod

    def clip_producer(self, clip, audio_track):
        if clip.kind == "title":
            png = titles.image_path(clip.title, self.p.width, self.p.height)
            prod = mlt.Producer(self.prof, "pixbuf", png) if available("producer", "pixbuf") else None
            if prod is None or not prod.is_valid():
                prod = mlt.Producer(self.prof, png)
            prod.set("length", 1000000)
            prod.set("out", 999999)
            return prod.cut(0, clip.length - 1)
        if clip.kind == "color":
            prod = mlt.Producer(self.prof, "color:" + clip.color)
            prod.set("length", 1000000)
            prod.set("out", 999999)
            return prod.cut(0, clip.length - 1)
        media = self.p.media_item(clip.media)
        if media is None:
            prod = mlt.Producer(self.prof, "color:#202020")
            prod.set("length", 1000000)
            return prod.cut(0, clip.length - 1)
        base = self.source(media, audio_only=audio_track, speed=clip.speed)
        start = round(clip.inpoint / clip.speed) if abs(clip.speed - 1) > 1e-3 else clip.inpoint
        if media.kind == "image":
            start = 0
        return base.cut(start, start + clip.length - 1)

    # ---- Filter am Clip ---------------------------------------------------------------------
    def attach_effects(self, cut, clip, audio_track):
        L = clip.length
        if clip.kind != "media" or not audio_track:
            self._attach_picture(cut, clip)
        # Ton: Lautstärke, Blenden, stumm
        if clip.muted:
            f = mlt.Filter(self.prof, "volume")
            f.set("gain", "0")
            cut.attach(f)
        elif clip.volume or clip.fade_in or clip.fade_out:
            keys = [[0, clip.volume]]
            if clip.fade_in:
                keys = [[0, -60.0], [clip.fade_in, clip.volume]]
            if clip.fade_out:
                keys += [[max(keys[-1][0] + 1, L - clip.fade_out), clip.volume], [L - 1, -60.0]]
            f = mlt.Filter(self.prof, "volume")
            f.set("level", anim(keys) if len(keys) > 1 else f"{clip.volume:g}")
            cut.attach(f)
        for inst in clip.effects:
            eff = catalog.BY_KEY.get(inst.key)
            if eff is None or not inst.enabled:
                continue
            if audio_track and not eff.audio:
                continue
            f = mlt.Filter(self.prof, eff.service)
            if not f.is_valid():
                continue
            for k, v in eff.fixed.items():
                f.set(k, str(v))
            for prm in eff.params:
                value = inst.values.get(prm.key, prm.default)
                if prm.kind == "color":
                    f.set(prm.prop, "0x%06x" % int(value))
                elif prm.kind == "file":
                    if value:
                        f.set(prm.prop, str(value))
                elif prm.kind == "check":
                    f.set(prm.prop, "1" if value else "0")
                else:
                    keys = inst.keyframes.get(prm.key)
                    f.set(prm.prop, anim([[fr, val * prm.scale] for fr, val in keys]) if keys and prm.animatable
                          else f"{float(value) * prm.scale:.6g}")
            cut.attach(f)

    def _attach_picture(self, cut, clip):
        """Bildlage (Position, Größe, Drehung, Deckkraft) und Bild-Blenden als affine-Filter."""
        L = clip.length
        frames = {0}
        for keys in clip.transform_keys.values():
            frames.update(int(f) for f, _ in keys if 0 <= f < L)
        motion = (clip.title or {}).get("bewegung", "") if clip.kind == "title" else ""
        blend = int((clip.title or {}).get("blende", 12)) if motion else 0
        fi, fo = clip.fade_in, clip.fade_out
        if motion == "blende":
            fi, fo = max(fi, blend), max(fo, blend)
        if fi:
            frames.update({fi})
        if fo:
            frames.update({max(0, L - fo), L - 1})
        default = all(abs(clip.transform.get(k, d) - d) < 1e-6 for k, d in TRANSFORM_DEFAULT.items())
        if default and not clip.transform_keys and not fi and not fo and motion != "hoch":
            return
        W, H = self.p.width, self.p.height
        rect, rot = [], []
        for fr in sorted(frames):
            sc = transform_value(clip, "scale", fr)
            w, h = W * sc, H * sc
            x = transform_value(clip, "x", fr) * W - w / 2
            y = transform_value(clip, "y", fr) * H - h / 2
            if motion == "hoch":                       # Abspann: von unten nach oben durchs Bild
                y += H - 2 * H * fr / max(1, L - 1)
            o = transform_value(clip, "opacity", fr)
            if fi and fr < fi:
                o *= fr / fi
            if fo and fr > L - 1 - fo:
                o *= max(0.0, (L - 1 - fr) / fo)
            rect.append(f"{fr}={x:.2f} {y:.2f} {w:.2f} {h:.2f} {o:.4f}")
            rot.append(f"{fr}={transform_value(clip, 'rotation', fr):.3f}")
        if motion == "hoch" and (L - 1) not in frames:
            sc = transform_value(clip, "scale", L - 1)
            rect.append(f"{L - 1}={W * (1 - sc) / 2:.2f} {-H:.2f} {W * sc:.2f} {H * sc:.2f} 1")
        f = mlt.Filter(self.prof, "affine")
        f.set("transition.rect", ";".join(rect))
        f.set("transition.fix_rotate_x", ";".join(rot))
        f.set("transition.fill", "1")
        f.set("transition.distort", "0")
        f.set("transition.valign", "middle")
        f.set("transition.halign", "center")
        f.set("background", "color:#00000000")
        f.set("use_normalised", "0")
        cut.attach(f)

    # ---- Spuren -----------------------------------------------------------------------------
    def playlist(self, track):
        pl = mlt.Playlist(self.prof)
        audio_track = track.kind == "audio"
        hide = (1 if audio_track or track.hidden else 0) | (2 if track.muted else 0)
        if hide:
            pl.set("hide", hide)
        pos = 0
        prev_index = -1
        for clip in self.p.clips_on(track.id):
            cut = self.clip_producer(clip, audio_track)
            self.attach_effects(cut, clip, audio_track)
            overlap = (clip.trans_in or {}).get("length", 0)
            if overlap and prev_index >= 0 and clip.start == pos - overlap:
                pl.append(cut)
                pl.mix(prev_index, overlap)
                mix_index = prev_index + 1
                key = clip.trans_in.get("key", "blende")
                _, _, service, props = catalog.TRANSITION_BY_KEY.get(key, catalog.TRANSITIONS[0])
                if not audio_track:
                    t = mlt.Transition(self.prof, service)
                    for k, v in props.items():
                        t.set(k, v)
                    pl.mix_add(mix_index, t)
                a = mlt.Transition(self.prof, "mix")
                a.set("start", "0")
                a.set("end", "1")
                pl.mix_add(mix_index, a)
                prev_index = pl.count() - 1
            else:
                if clip.start > pos:
                    pl.blank(clip.start - pos - 1)
                elif clip.start < pos:            # Überlappung ohne Übergang (sollte nicht vorkommen)
                    continue
                pl.append(cut)
                prev_index = pl.count() - 1
            pos = clip.end
        return pl

    def build(self):
        tractor = mlt.Tractor(self.prof)
        length = max(self.p.duration, 1) + self.prof.fps() * 2
        bg = mlt.Producer(self.prof, "color:#000000")
        bg.set("length", int(length) + 1)
        bg.set("out", int(length))
        bgpl = mlt.Playlist(self.prof)
        bgpl.append(bg, 0, int(length))
        order = [bgpl]
        audio = self.p.audio_tracks()
        video = list(reversed(self.p.video_tracks()))      # V1 zuerst (unten)
        for t in audio + video:
            order.append(self.playlist(t))
        for i, pl in enumerate(order):
            tractor.set_track(pl, i)
        comp = compositor()
        for i in range(1 + len(audio), len(order)):
            t = mlt.Transition(self.prof, comp)
            if comp == "composite":
                t.set("fill", "1")
            t.set("always_active", "1")
            t.set("internal_added", "237")
            tractor.plant_transition(t, 0, i)
        for i in range(1, len(order)):
            m = mlt.Transition(self.prof, "mix")
            m.set("always_active", "1")
            m.set("sum", "1")
            m.set("internal_added", "237")
            tractor.plant_transition(m, 0, i)
        self.keep = (order, bg)              # Python-Objekte am Leben halten
        return tractor


def build(project, profile, proxies=True):
    b = Builder(project, profile, proxies)
    t = b.build()
    t._builder = b
    return t


# ---- Export -----------------------------------------------------------------------------------

PRESETS = {
    "mp4": (tr("MP4 (H.264) – überall abspielbar"), ".mp4",
            {"f": "mp4", "vcodec": "libx264", "crf": "20", "preset": "medium", "acodec": "aac", "ab": "192k",
             "movflags": "+faststart", "pix_fmt": "yuv420p"}),
    "mp4_klein": (tr("MP4 klein – für Messenger und Web"), ".mp4",
                  {"f": "mp4", "vcodec": "libx264", "crf": "26", "preset": "faster", "acodec": "aac", "ab": "128k",
                   "movflags": "+faststart", "pix_fmt": "yuv420p"}),
    "hevc": (tr("MP4 (H.265) – halbe Dateigröße"), ".mp4",
             {"f": "mp4", "vcodec": "libx265", "crf": "24", "preset": "medium", "acodec": "aac", "ab": "192k",
              "tag:v": "hvc1", "pix_fmt": "yuv420p"}),
    "webm": (tr("WebM (VP9)"), ".webm",
             {"f": "webm", "vcodec": "libvpx-vp9", "crf": "32", "vb": "0", "acodec": "libopus", "ab": "160k"}),
    "prores": (tr("ProRes (für Weiterbearbeitung)"), ".mov",
               {"f": "mov", "vcodec": "prores_ks", "profile:v": "3", "acodec": "pcm_s16le"}),
    "mp3": (tr("Nur Ton (MP3)"), ".mp3", {"f": "mp3", "vn": "1", "acodec": "libmp3lame", "ab": "256k"}),
    "wav": (tr("Nur Ton (WAV)"), ".wav", {"f": "wav", "vn": "1", "acodec": "pcm_s16le"}),
}


def write_xml(project, path, proxies=False):
    """Projekt als MLT-XML (für den Export mit melt; nutzt die Originaldateien)."""
    prof = make_profile(project)
    tractor = build(project, prof, proxies=proxies)
    tractor.set_in_and_out(0, max(1, project.duration) - 1)
    c = mlt.Consumer(prof, "xml", str(path))
    c.set("no_meta", "1")
    c.connect(tractor)
    c.start()
    for _ in range(200):
        if c.is_stopped():
            break
        time.sleep(0.02)
    c.stop()
    return tractor._builder.missing


def melt_args(xml_path, target, preset, width=0, height=0):
    _, _, props = PRESETS[preset]
    args = [str(xml_path), "-consumer", f"avformat:{target}"]
    args += [f"{k}={v}" for k, v in props.items()]
    if width and height:
        args += [f"width={width}", f"height={height}"]
    args += ["real_time=-2", "threads=0", "-progress"]
    return args
