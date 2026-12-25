"""Medien: Eigenschaften lesen (ffprobe), Vorschaubilder, Wellenformen und Proxy-Clips (ffmpeg).

Alles läuft im Hintergrund; Ergebnisse liegen im Zwischenspeicher ~/.cache/creative-cut.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import hashlib
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Signal

from .model import MediaItem, new_id

VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mts", ".m2ts", ".mpg", ".mpeg", ".wmv", ".flv", ".3gp", ".ts"}
AUDIO = {".mp3", ".wav", ".flac", ".ogg", ".opus", ".m4a", ".aac", ".wma", ".aiff", ".aif"}
IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".svg"}
FILTER = tr("Medien ({v0})", v0=" ".join("*" + e for e in sorted(VIDEO | AUDIO | IMAGE)))


def cache(sub):
    base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "creative-cut" / sub
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError:                       # z. B. kein beschreibbares Zuhause (Build, Gastsitzung)
        import tempfile
        base = Path(tempfile.gettempdir()) / f"creative-cut-{os.getuid()}" / sub
        base.mkdir(parents=True, exist_ok=True)
    return base


def _key(path, extra=""):
    p = Path(path)
    try:
        st = p.stat()
        sig = f"{p.resolve()}|{st.st_size}|{int(st.st_mtime)}|{extra}"
    except OSError:
        sig = f"{p}|{extra}"
    return hashlib.sha1(sig.encode()).hexdigest()[:20]


def probe(path, fps):
    """Liest Dauer, Größe, Bildrate und Spuren. Dauer in Bildern der Projekt-Bildrate."""
    path = str(path)
    ext = Path(path).suffix.lower()
    name = Path(path).name
    if ext in IMAGE:
        w = h = 0
        try:
            from PySide6.QtGui import QImageReader
            size = QImageReader(path).size()
            w, h = size.width(), size.height()
        except Exception:  # noqa: BLE001
            pass
        return MediaItem(new_id(), path, name, kind="image", duration=0, width=w, height=h, has_audio=False)
    out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
                         capture_output=True, text=True, timeout=30)
    if out.returncode != 0:
        raise ValueError(tr("„{v0}“ lässt sich nicht lesen.", v0=name))
    d = json.loads(out.stdout or "{}")
    streams = d.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"
              and not (s.get("disposition") or {}).get("attached_pic")), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    seconds = float((d.get("format") or {}).get("duration") or (v or a or {}).get("duration") or 0)
    rate = 0.0
    if v:
        num, _, den = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1").partition("/")
        rate = float(num or 0) / float(den or 1) if float(den or 1) else 0.0
    kind = "video" if v else "audio"
    if v is None and a is None:
        raise ValueError(tr("„{v0}“ enthält weder Bild noch Ton.", v0=name))
    return MediaItem(new_id(), path, name, kind=kind, duration=max(1, round(seconds * fps)),
                     width=int((v or {}).get("width") or 0), height=int((v or {}).get("height") or 0),
                     fps=round(rate, 3), has_video=v is not None, has_audio=a is not None)


def thumbnail(path, seconds=0.0, height=180):
    """Ein Vorschaubild (JPEG) – für die Ablage und die Clips in der Zeitleiste."""
    target = cache("bilder") / f"{_key(path, f'{seconds:.2f}-{height}')}.jpg"
    if target.exists():
        return str(target)
    ext = Path(path).suffix.lower()
    if ext in IMAGE:
        args = ["ffmpeg", "-v", "error", "-y", "-i", str(path), "-vf", f"scale=-2:{height}", "-frames:v", "1", str(target)]
    else:
        args = ["ffmpeg", "-v", "error", "-y", "-ss", f"{seconds:.2f}", "-i", str(path), "-vf",
                f"thumbnail=12,scale=-2:{height}", "-frames:v", "1", str(target)]
    subprocess.run(args, capture_output=True, timeout=60)
    return str(target) if target.exists() else ""


def strip(path, seconds, count=12, height=72):
    """Filmstreifen: count Bilder gleichmäßig über die Länge (für Clips in der Zeitleiste)."""
    target = cache("streifen") / f"{_key(path, f'{count}-{height}')}.jpg"
    if target.exists():
        return str(target)
    fps = max(count / max(seconds, 0.1), 0.01)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-vf",
                    f"fps={fps:.5f},scale=-2:{height},tile={count}x1", "-frames:v", "1", str(target)],
                   capture_output=True, timeout=120)
    return str(target) if target.exists() else ""


def waveform(path, per_second=50):
    """Lautstärke-Spitzen (0–1), per_second Werte pro Sekunde – für die Tonspuren."""
    target = cache("wellen") / f"{_key(path, str(per_second))}.json"
    if target.exists():
        try:
            return json.loads(target.read_text())
        except ValueError:
            pass
    rate = per_second * 40
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"],
                         capture_output=True, timeout=300)
    data = out.stdout
    if not data:
        return []
    import array
    samples = array.array("h")
    samples.frombytes(data[: len(data) // 2 * 2])
    peaks = []
    for i in range(0, len(samples), 40):
        chunk = samples[i:i + 40]
        peaks.append(round(max(abs(min(chunk)), abs(max(chunk))) / 32768, 3) if chunk else 0)
    target.write_text(json.dumps(peaks))
    return peaks


def proxy_path(path):
    return str(cache("proxy") / f"{_key(path, 'p540')}.mp4")


def needs_proxy(item):
    return item.kind == "video" and (item.height > 1080 or item.width > 1920)


class Worker(QObject):
    """Hintergrundarbeiten: Einlesen, Bilder, Wellen. Ergebnisse als Signale (im Haupt-Thread)."""
    probed = Signal(object, str)              # MediaItem oder None, Fehlertext
    thumbReady = Signal(str, str)             # media id, Bildpfad
    stripReady = Signal(str, str)
    waveReady = Signal(str, object)
    proxyProgress = Signal(str, int)          # media id, Prozent (-1 = fertig, -2 = Fehler)

    def __init__(self):
        super().__init__()
        self.pool = ThreadPoolExecutor(max_workers=3)
        self.proxy_queue = []
        self.proxy_proc = None

    def import_files(self, paths, fps):
        for p in paths:
            def job(p=p):
                try:
                    item = probe(p, fps)
                    self.probed.emit(item, "")
                except (OSError, ValueError, subprocess.SubprocessError) as exc:
                    self.probed.emit(None, str(exc))
            self.pool.submit(job)

    def visuals(self, item, fps):
        def job():
            if item.has_video or item.kind == "image":
                t = thumbnail(item.path, min(2.0, item.duration / fps / 3) if item.duration else 0)
                if t:
                    self.thumbReady.emit(item.id, t)
                if item.kind == "video":
                    s = strip(item.path, item.duration / fps)
                    if s:
                        self.stripReady.emit(item.id, s)
            if item.has_audio:
                w = waveform(item.path)
                if w:
                    self.waveReady.emit(item.id, w)
        self.pool.submit(job)

    # ---- Proxy-Clips (eine Umwandlung nach der anderen) -------------------------------------
    def make_proxy(self, item):
        target = proxy_path(item.path)
        if os.path.exists(target):
            item.proxy = target
            self.proxyProgress.emit(item.id, -1)
            return
        if item.id not in [i.id for i in self.proxy_queue]:
            self.proxy_queue.append(item)
        self._next_proxy()

    def _next_proxy(self):
        if self.proxy_proc is not None or not self.proxy_queue:
            return
        item = self.proxy_queue.pop(0)
        target = proxy_path(item.path)
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        total = max(item.duration, 1)

        def read():
            text = bytes(proc.readAll()).decode(errors="ignore")
            for line in text.splitlines():
                if line.startswith("frame="):
                    try:
                        self.proxyProgress.emit(item.id, min(99, int(line.split("=")[1]) * 100 // total))
                    except ValueError:
                        pass

        def done(code, _status):
            self.proxy_proc = None
            if code == 0 and os.path.exists(target + ".neu.mp4"):
                os.replace(target + ".neu.mp4", target)
                item.proxy = target
                self.proxyProgress.emit(item.id, -1)
            else:
                self.proxyProgress.emit(item.id, -2)
            self._next_proxy()

        proc.readyRead.connect(read)
        proc.finished.connect(done)
        self.proxy_proc = proc
        proc.start("ffmpeg", ["-v", "error", "-progress", "pipe:1", "-y", "-i", item.path, "-vf", "scale=-2:540",
                              "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-g", "12", "-c:a", "aac",
                              "-b:a", "128k", target + ".neu.mp4"])
