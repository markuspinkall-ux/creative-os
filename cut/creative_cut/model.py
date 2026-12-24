"""Projektmodell von Cut: Spuren, Clips, Effekte mit Keyframes, Übergänge, Titel.

Alle Zeiten sind Bilder (Frames) in der Bildrate des Projekts. Die Reihenfolge der Spuren ist die
der Zeitleiste von oben nach unten: erst die Videospuren (V3, V2, V1), dann die Tonspuren (A1, A2 …).
Clips überlappen sich auf einer Spur nur, wenn der hintere einen Übergang hat (trans_in): dann ist
die Überlappung genau die Länge des Übergangs.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import copy
import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

FORMAT = 2
SUFFIX = ".cutp"


def new_id():
    return uuid.uuid4().hex[:10]


@dataclass
class MediaItem:
    id: str
    path: str
    name: str
    kind: str = "video"          # video | audio | image
    duration: int = 0            # Bilder (Projekt-Bildrate); Bilder-Dateien: 0 = beliebig lang
    width: int = 0
    height: int = 0
    fps: float = 0.0
    has_video: bool = True
    has_audio: bool = True
    proxy: str = ""              # kleinere Arbeitskopie für flüssige Vorschau


@dataclass
class EffectInst:
    key: str
    values: dict = field(default_factory=dict)          # Parameter → Wert
    keyframes: dict = field(default_factory=dict)       # Parameter → [[bild, wert], …]
    enabled: bool = True
    id: str = field(default_factory=new_id)


@dataclass
class Clip:
    id: str
    track: str                   # Spur-ID
    start: int                   # Position auf der Zeitleiste
    length: int
    kind: str = "media"          # media | title | color
    media: str = ""              # MediaItem-ID
    inpoint: int = 0             # Startbild in der Quelle
    speed: float = 1.0
    color: str = "#000000"
    title: dict = field(default_factory=dict)
    effects: list = field(default_factory=list)          # [EffectInst]
    # Bild: Position (Mitte, 0–1), Größe (1 = bildfüllend), Drehung (Grad), Deckkraft (0–1)
    transform: dict = field(default_factory=dict)
    transform_keys: dict = field(default_factory=dict)  # wie EffectInst.keyframes
    volume: float = 0.0          # dB
    muted: bool = False
    fade_in: int = 0
    fade_out: int = 0
    trans_in: dict = field(default_factory=dict)        # {"key": …, "length": …}
    label: str = ""

    @property
    def end(self):
        return self.start + self.length


@dataclass
class Track:
    id: str
    kind: str                    # video | audio
    name: str
    hidden: bool = False
    muted: bool = False
    locked: bool = False


@dataclass
class Project:
    name: str = tr("Unbenanntes Projekt")
    width: int = 1920
    height: int = 1080
    fps_num: int = 30
    fps_den: int = 1
    tracks: list = field(default_factory=list)
    clips: list = field(default_factory=list)
    media: list = field(default_factory=list)
    use_proxies: bool = True
    markers: list = field(default_factory=list)          # [[bild, text]]

    # ---- Grundlagen -------------------------------------------------------------------------
    @property
    def fps(self):
        return self.fps_num / self.fps_den

    @classmethod
    def new(cls, **kw):
        p = cls(**kw)
        p.tracks = [Track(new_id(), "video", "V2"), Track(new_id(), "video", "V1"),
                    Track(new_id(), "audio", "A1"), Track(new_id(), "audio", "A2")]
        return p

    def track(self, track_id):
        return next((t for t in self.tracks if t.id == track_id), None)

    def media_item(self, media_id):
        return next((m for m in self.media if m.id == media_id), None)

    def clip(self, clip_id):
        return next((c for c in self.clips if c.id == clip_id), None)

    def clips_on(self, track_id):
        return sorted((c for c in self.clips if c.track == track_id), key=lambda c: c.start)

    @property
    def duration(self):
        return max((c.end for c in self.clips), default=0)

    def video_tracks(self):
        return [t for t in self.tracks if t.kind == "video"]

    def audio_tracks(self):
        return [t for t in self.tracks if t.kind == "audio"]

    def add_track(self, kind):
        same = [t for t in self.tracks if t.kind == kind]
        name = ("V" if kind == "video" else "A") + str(len(same) + 1)
        t = Track(new_id(), kind, name)
        if kind == "video":
            self.tracks.insert(0, t)             # neue Videospur oben
        else:
            self.tracks.append(t)                # neue Tonspur unten
        return t

    def remove_track(self, track_id):
        self.clips = [c for c in self.clips if c.track != track_id]
        self.tracks = [t for t in self.tracks if t.id != track_id]

    # ---- Bearbeiten -------------------------------------------------------------------------
    def free_at(self, track_id, start, length, ignore=()):
        """Ist auf der Spur zwischen start und start+length Platz?"""
        end = start + length
        return all(c.end <= start or c.start >= end for c in self.clips_on(track_id) if c.id not in ignore)

    def overlapping(self, track_id, start, end, ignore=()):
        return [c for c in self.clips_on(track_id) if c.id not in ignore and c.start < end and c.end > start]

    def make_room(self, track_id, start, end, ignore=()):
        """Überschreiben: was zwischen start und end liegt, wird gekürzt, geteilt oder entfernt."""
        for c in list(self.overlapping(track_id, start, end, ignore)):
            if c.start >= start and c.end <= end:
                self.clips.remove(c)
            elif c.start < start and c.end > end:            # liegt drüber → teilen
                self.split(c, end)
                self.trim_end(c, start)
            elif c.start < start:
                self.trim_end(c, start)
            else:
                self.trim_start(c, end)

    def split(self, clip, at):
        """Teilt den Clip an der Zeitleisten-Position at; gibt den rechten Teil zurück."""
        if not (clip.start < at < clip.end):
            return None
        right = copy.deepcopy(clip)
        right.id = new_id()
        offset = at - clip.start
        right.start = at
        right.length = clip.length - offset
        right.inpoint = clip.inpoint + round(offset * clip.speed)
        right.trans_in = {}
        right.fade_in = 0
        clip.length = offset
        clip.fade_out = 0
        for e in right.effects:
            e.id = new_id()
            e.keyframes = {k: [[f - offset, v] for f, v in kf if f >= offset] or kf[-1:] for k, kf in e.keyframes.items()}
        right.transform_keys = {k: [[f - offset, v] for f, v in kf if f >= offset] or kf[-1:]
                                for k, kf in right.transform_keys.items()}
        self.clips.append(right)
        return right

    def max_length(self, clip):
        m = self.media_item(clip.media) if clip.kind == "media" else None
        if m is None or m.kind == "image" or not m.duration:
            return 10 ** 7
        return int((m.duration - clip.inpoint) / max(clip.speed, 0.01))

    def trim_start(self, clip, new_start):
        """Linke Kante verschieben (Inhalt bleibt stehen, Anfang wird gekürzt oder verlängert)."""
        new_start = max(0, min(new_start, clip.end - 1))
        delta = new_start - clip.start
        new_in = clip.inpoint + round(delta * clip.speed)
        if new_in < 0:
            delta -= int(new_in / clip.speed)
            new_in = 0
        clip.start += delta
        clip.length -= delta
        clip.inpoint = new_in

    def trim_end(self, clip, new_end):
        clip.length = max(1, min(new_end - clip.start, self.max_length(clip)))

    def ripple_delete(self, clip):
        """Löschen und alles Spätere auf derselben Spur nachrücken lassen."""
        self.clips.remove(clip)
        for c in self.clips:
            if c.track == clip.track and c.start >= clip.end:
                c.start -= clip.length

    def close_gap(self, track_id, at):
        later = [c for c in self.clips_on(track_id) if c.start >= at]
        before = [c for c in self.clips_on(track_id) if c.end <= at]
        if not later:
            return
        gap = later[0].start - (before[-1].end if before else 0)
        for c in later:
            c.start -= gap

    def add_transition(self, clip, key, length):
        """Übergang zum vorherigen Clip: der Clip rückt um length nach vorn (Überlappung)."""
        prev = [c for c in self.clips_on(clip.track) if c.end <= clip.start + (clip.trans_in or {}).get("length", 0)
                and c.id != clip.id]
        if not prev:
            return False
        p = prev[-1]
        length = max(2, min(length, p.length - 1, clip.length - 1))
        old = clip.trans_in.get("length", 0) if clip.trans_in else 0
        shift = (clip.start + old) - p.end            # Lücke zwischen den Clips
        if shift > 0:                                   # erst Lücke schließen
            for c in self.clips_on(clip.track):
                if c.start >= clip.start:
                    c.start -= shift
        delta = length - old
        for c in self.clips_on(clip.track):
            if c.start >= clip.start:
                c.start -= delta
        clip.trans_in = {"key": key, "length": length}
        return True

    def remove_transition(self, clip):
        if not clip.trans_in:
            return
        length = clip.trans_in.get("length", 0)
        clip.trans_in = {}
        for c in self.clips_on(clip.track):
            if c.start >= clip.start:
                c.start += length

    # ---- Speichern --------------------------------------------------------------------------
    def to_dict(self):
        d = asdict(self)
        d["format"] = FORMAT
        return d

    @classmethod
    def from_dict(cls, d):
        if not isinstance(d, dict) or d.get("format") != FORMAT:
            raise ValueError(tr("Das ist keine Projektdatei dieser Cut-Version."))
        p = cls(**{k: d[k] for k in ("name", "width", "height", "fps_num", "fps_den", "use_proxies", "markers")
                   if k in d})
        p.tracks = [Track(**t) for t in d.get("tracks", [])]
        p.media = [MediaItem(**m) for m in d.get("media", [])]
        for c in d.get("clips", []):
            c = dict(c)
            c["effects"] = [EffectInst(**e) for e in c.get("effects", [])]
            p.clips.append(Clip(**c))
        return p

    def save(self, path):
        path = Path(path)
        tmp = path.with_name(path.name + ".neu")
        tmp.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)

    @classmethod
    def load(cls, path):
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


class History:
    """Rückgängig/Wiederholen über Schnappschüsse des ganzen Projekts (klein, da nur Daten)."""

    def __init__(self, limit=200):
        self.undo, self.redo, self.limit = [], [], limit

    def push(self, project, label):
        self.undo.append((label, json.dumps(project.to_dict())))
        del self.undo[:-self.limit]
        self.redo.clear()

    def step(self, project, back):
        source, target = (self.undo, self.redo) if back else (self.redo, self.undo)
        if not source:
            return None, None
        label, state = source.pop()
        target.append((label, json.dumps(project.to_dict())))
        return Project.from_dict(json.loads(state)), label
