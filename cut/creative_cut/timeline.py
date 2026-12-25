"""Mehrspur-Zeitleiste: Spuren, Clips mit Filmstreifen und Wellenform, Übergänge, Blenden,
Werkzeuge (Auswahl, Rasierklinge, Slip), Einrasten, Zoomen und Ziehen aus der Ablage."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import math

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QMenu, QScrollBar, QWidget, QGridLayout, QInputDialog

from .style import CLIP_AUDIO, CLIP_IMAGE, CLIP_TITLE, CLIP_VIDEO, ICONS, color, icon

HEADER_W = 156
RULER_H = 30
VIDEO_H = 66
AUDIO_H = 54
EDGE = 7               # Greifbreite an Clip-Kanten
SNAP_PX = 9
MIME_MEDIA = "application/x-cut-media"
MIME_EFFECT = "application/x-cut-effect"
MIME_TRANSITION = "application/x-cut-transition"
MIME_TITLE = "application/x-cut-title"


def timecode(frame, fps, frames=True):
    frame = max(0, int(frame))
    fps_i = max(1, round(fps))
    s, f = divmod(frame, fps_i)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" + (f":{f:02d}" if frames else "")


class TimelineView(QWidget):
    zoomChanged = Signal()

    def __init__(self, host):
        super().__init__()
        self.host = host
        self.ppf = 2.0                      # Pixel pro Bild
        self.sx = 0
        self.sy = 0
        self.drag = None
        self.drop_hint = None               # (Rechteck, Text) während Ziehen aus der Ablage
        self.snap_x = None
        self.rubber = None
        self.hover_clip = None
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumHeight(180)

    # ---- Geometrie --------------------------------------------------------------------------
    @property
    def p(self):
        return self.host.project

    def track_height(self, t):
        return VIDEO_H if t.kind == "video" else AUDIO_H

    def track_top(self, track_id):
        y = RULER_H
        for t in self.p.tracks:
            if t.id == track_id:
                return y - self.sy
            y += self.track_height(t)
        return y - self.sy

    def content_height(self):
        return RULER_H + sum(self.track_height(t) for t in self.p.tracks) + 40

    def track_at(self, y):
        yy = RULER_H - self.sy
        for t in self.p.tracks:
            h = self.track_height(t)
            if yy <= y < yy + h:
                return t
            yy += h
        return None

    def fx(self, frame):
        return HEADER_W + frame * self.ppf - self.sx

    def frame_at(self, x):
        return max(0, round((x - HEADER_W + self.sx) / self.ppf))

    def clip_rect(self, c):
        top = self.track_top(c.track)
        t = self.p.track(c.track)
        h = self.track_height(t) if t else VIDEO_H
        return QRectF(self.fx(c.start), top + 3, max(2.0, c.length * self.ppf), h - 6)

    def clip_at(self, pos):
        t = self.track_at(pos.y())
        if t is None or pos.x() < HEADER_W:
            return None
        # bei Überlappung (Übergang) gewinnt der hintere Clip
        hits = [c for c in self.p.clips_on(t.id) if self.clip_rect(c).contains(QPointF(pos))]
        return hits[-1] if hits else None

    def content_width(self):
        return HEADER_W + (self.p.duration + self.p.fps * 30) * self.ppf

    # ---- Zoom & Scroll ----------------------------------------------------------------------
    def set_zoom(self, ppf, anchor_x=None):
        ppf = max(0.01, min(24.0, ppf))
        if anchor_x is None:
            anchor_x = self.fx(self.host.pos) if HEADER_W <= self.fx(self.host.pos) <= self.width() else HEADER_W
        frame = (anchor_x - HEADER_W + self.sx) / self.ppf
        self.ppf = ppf
        self.sx = max(0, frame * ppf - (anchor_x - HEADER_W))
        self.zoomChanged.emit()
        self.update()

    def fit(self):
        dur = max(self.p.duration, self.p.fps * 10)
        self.ppf = max(0.01, (self.width() - HEADER_W - 40) / dur)
        self.sx = 0
        self.zoomChanged.emit()
        self.update()

    def ensure_visible(self, frame):
        x = self.fx(frame)
        if x > self.width() - 30:
            self.sx += x - (self.width() - 30) + (self.width() - HEADER_W) * 0.6
            self.zoomChanged.emit()
        elif x < HEADER_W:
            self.sx = max(0, frame * self.ppf - 40)
            self.zoomChanged.emit()

    def wheelEvent(self, e):
        d = e.angleDelta().y() or e.angleDelta().x()
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.set_zoom(self.ppf * (1.25 if d > 0 else 0.8), e.position().x())
        elif e.modifiers() & Qt.KeyboardModifier.ShiftModifier or e.angleDelta().x():
            self.sx = max(0, self.sx - d)
            self.zoomChanged.emit()
            self.update()
        else:
            maxy = max(0, self.content_height() - self.height())
            self.sy = max(0, min(maxy, self.sy - d / 2))
            self.zoomChanged.emit()
            self.update()

    # ---- Zeichnen ---------------------------------------------------------------------------
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()
        bg = color("#1c2029")
        lane_a, lane_b = color("#171a22"), color("#161920")
        line = color("#2a303d")
        text = color("#dce6ff")
        p.fillRect(self.rect(), bg)
        # Spuren
        y = RULER_H - self.sy
        for i, t in enumerate(self.p.tracks):
            h = self.track_height(t)
            p.fillRect(QRectF(HEADER_W, y, W - HEADER_W, h), lane_a if i % 2 else lane_b)
            p.setPen(line)
            p.drawLine(HEADER_W, int(y + h - 1), W, int(y + h - 1))
            if t.kind == "audio" and i > 0 and self.p.tracks[i - 1].kind == "video":
                p.setPen(QPen(color("#3a4252"), 2))
                p.drawLine(0, int(y), W, int(y))
            y += h
        # Clips
        p.setClipRect(QRect(HEADER_W, RULER_H, W - HEADER_W, H - RULER_H))
        first, last = self.frame_at(HEADER_W), self.frame_at(W)
        for c in self.p.clips:
            if c.end < first or c.start > last:
                continue
            self.paint_clip(p, c)
        # Übergänge (über den Clips)
        for c in self.p.clips:
            if c.trans_in and c.start <= last and c.start + c.trans_in.get("length", 0) >= first:
                self.paint_transition(p, c)
        # Spurschloss
        for t in self.p.tracks:
            if t.locked:
                top = self.track_top(t.id)
                p.fillRect(QRectF(HEADER_W, top, W - HEADER_W, self.track_height(t)),
                           QBrush(QColor(128, 128, 128, 40), Qt.BrushStyle.BDiagPattern))
        if self.drop_hint:
            r, label = self.drop_hint
            p.setPen(QPen(color("#8fb3ff"), 2, Qt.PenStyle.DashLine))
            p.setBrush(QColor(143, 179, 255, 50))
            p.drawRoundedRect(r, 6, 6)
            p.setPen(text)
            p.drawText(r.adjusted(8, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)
        if self.rubber:
            p.setPen(QPen(color("#8fb3ff"), 1, Qt.PenStyle.DashLine))
            p.setBrush(QColor(143, 179, 255, 35))
            p.drawRect(self.rubber.normalized())
        if self.snap_x is not None:
            p.setPen(QPen(color("#f2d58a"), 1.5))
            p.drawLine(QPointF(self.snap_x, RULER_H), QPointF(self.snap_x, H))
        p.setClipping(False)
        self.paint_headers(p)
        self.paint_ruler(p)
        # Abspielkopf
        x = self.fx(self.host.pos)
        if x >= HEADER_W:
            red = QColor("#e5484d")
            p.setPen(QPen(red, 1.6))
            p.drawLine(QPointF(x, RULER_H - 6), QPointF(x, H))
            p.setBrush(red)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPolygon(QPolygonF([QPointF(x - 7, RULER_H - 14), QPointF(x + 7, RULER_H - 14), QPointF(x, RULER_H - 4)]))
        p.end()

    def paint_ruler(self, p):
        W = self.width()
        p.fillRect(QRectF(0, 0, W, RULER_H), color("#1c2029"))
        p.setPen(color("#2a303d"))
        p.drawLine(0, RULER_H - 1, W, RULER_H - 1)
        fps = self.p.fps
        steps = [1, 2, 5, 10, round(fps / 2)] + [round(fps * s) for s in (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800, 3600)]
        step = next((s for s in steps if s * self.ppf >= 78), steps[-1])
        minor = step / 5 if step >= 5 else step
        f = QFont(self.font())
        f.setPixelSize(10)
        p.setFont(f)
        start = self.frame_at(HEADER_W)
        v = math.floor(start / minor) * minor
        end = self.frame_at(W) + step
        show_frames = step < fps
        while v <= end:
            x = self.fx(v)
            if x >= HEADER_W:
                major = abs(v / step - round(v / step)) < 1e-6
                p.setPen(color("#9aa6c4") if major else color("#3a4252"))
                p.drawLine(QPointF(x, RULER_H - (11 if major else 5)), QPointF(x, RULER_H - 1))
                if major:
                    p.drawText(QPointF(x + 4, 13), timecode(v, fps, show_frames)[3 if v < fps * 3600 else 0:])
            v += minor
        # Marker
        for frame, label in self.p.markers:
            x = self.fx(frame)
            if x >= HEADER_W:
                p.setBrush(color("#ffb07a"))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawPolygon(QPolygonF([QPointF(x - 5, 2), QPointF(x + 5, 2), QPointF(x + 5, 10), QPointF(x, 15), QPointF(x - 5, 10)]))
        p.fillRect(QRectF(0, 0, HEADER_W, RULER_H), color("#1c2029"))
        p.setPen(color("#8fb3ff"))
        f.setPixelSize(12)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(12, 0, HEADER_W - 12, RULER_H), Qt.AlignmentFlag.AlignVCenter, timecode(self.host.pos, fps))

    def paint_headers(self, p):
        y = RULER_H - self.sy
        f = QFont(self.font())
        for t in self.p.tracks:
            h = self.track_height(t)
            r = QRectF(0, y, HEADER_W, h)
            p.fillRect(r, color("#1c2029"))
            p.setPen(color("#2a303d"))
            p.drawLine(int(HEADER_W - 1), int(y), int(HEADER_W - 1), int(y + h))
            p.drawLine(0, int(y + h - 1), HEADER_W, int(y + h - 1))
            badge = QRectF(10, y + h / 2 - 10, 28, 20)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(CLIP_VIDEO if t.kind == "video" else CLIP_AUDIO))
            p.drawRoundedRect(badge, 5, 5)
            p.setPen(QColor("#ffffff"))
            f.setPixelSize(10)
            f.setBold(True)
            p.setFont(f)
            p.drawText(badge, Qt.AlignmentFlag.AlignCenter, t.name[:4])
            for name, rect, on in self.header_buttons(t, y, h):
                icon(ICONS[name], 16, "#9aa6c4" if not on else "#8fb3ff").paint(p, rect.toRect())
            y += h

    def header_buttons(self, t, y, h):
        cy = y + h / 2 - 9
        vis = ("eye-off" if t.hidden else "eye") if t.kind == "video" else ("mute" if t.muted else "speaker")
        out = [(vis, QRectF(HEADER_W - 88, cy, 18, 18), False)]
        if t.kind == "video":
            out.append(("mute" if t.muted else "speaker", QRectF(HEADER_W - 62, cy, 18, 18), False))
        out.append(("lock" if t.locked else "unlock", QRectF(HEADER_W - 36, cy, 18, 18), t.locked))
        return out

    def clip_color(self, c):
        if c.kind == "title":
            return QColor(CLIP_TITLE)
        if c.kind == "color":
            return QColor(c.color)
        t = self.p.track(c.track)
        m = self.p.media_item(c.media)
        if t and t.kind == "audio":
            return QColor(CLIP_AUDIO)
        if m and m.kind == "image":
            return QColor(CLIP_IMAGE)
        return QColor(CLIP_VIDEO)

    def paint_clip(self, p, c):
        r = self.clip_rect(c)
        t = self.p.track(c.track)
        audio = t is not None and t.kind == "audio"
        base = self.clip_color(c)
        sel = c.id in self.host.selected
        path = QPainterPath()
        path.addRoundedRect(r, 6, 6)
        p.save()
        p.setClipPath(path, Qt.ClipOperation.IntersectClip)
        grad = QLinearGradient(r.topLeft(), r.bottomLeft())
        grad.setColorAt(0, base.lighter(112))
        grad.setColorAt(1, base.darker(118))
        p.fillRect(r, grad)
        m = self.p.media_item(c.media) if c.kind == "media" else None
        if m and not audio:
            strip = self.host.strips.get(m.id)
            if strip is not None and not strip.isNull() and m.duration:
                sw = strip.width()
                src_x = c.inpoint / m.duration * sw
                src_w = c.length * c.speed / m.duration * sw
                p.setOpacity(0.92)
                p.drawPixmap(QRectF(r.x(), r.y() + 16, r.width(), r.height() - 16), strip,
                             QRectF(src_x, 0, max(1.0, src_w), strip.height()))
                p.setOpacity(1)
            elif m.kind == "image":
                thumb = self.host.thumbs.get(m.id)
                if thumb is not None:
                    th = r.height() - 16
                    tw = thumb.width() * th / max(1, thumb.height())
                    x = r.x()
                    while x < r.right():
                        p.drawPixmap(QRectF(x, r.y() + 16, tw, th), thumb, QRectF(thumb.rect()))
                        x += tw + 2
        if m and audio or (c.kind == "media" and m and not m.has_video):
            self.paint_wave(p, c, m, QRectF(r.x(), r.y() + 14, r.width(), r.height() - 16))
        # Blenden
        for frames, left in ((c.fade_in, True), (c.fade_out, False)):
            if frames:
                w = frames * self.ppf
                x0 = r.left() if left else r.right() - w
                poly = QPolygonF([QPointF(x0, r.top()), QPointF(x0 + w, r.top()), QPointF(x0 if left else x0 + w, r.bottom())]) if left \
                    else QPolygonF([QPointF(x0, r.top()), QPointF(x0 + w, r.top()), QPointF(x0 + w, r.bottom())])
                if not left:
                    poly = QPolygonF([QPointF(x0, r.top()), QPointF(x0 + w, r.top()), QPointF(x0 + w, r.bottom())])
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(0, 0, 0, 90))
                p.drawPolygon(poly)
        # Kopfzeile mit Name
        p.fillRect(QRectF(r.x(), r.y(), r.width(), 16), QColor(0, 0, 0, 70))
        f = QFont(self.font())
        f.setPixelSize(10)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        name = c.label or (c.title.get("text", "Titel").split("\n")[0] if c.kind == "title"
                           else (m.name if m else tr("Farbe") if c.kind == "color" else "?"))
        extra = []
        if abs(c.speed - 1) > 1e-3:
            extra.append(f"×{c.speed:g}")
        if c.muted:
            extra.append(tr("stumm"))
        badges = ("  ·  " + "  ".join(extra)) if extra else ""
        p.drawText(QRectF(r.x() + 6, r.y(), r.width() - 30, 16), Qt.AlignmentFlag.AlignVCenter, name + badges)
        if c.effects:
            fxr = QRectF(r.right() - 22, r.y() + 2, 18, 12)
            p.setBrush(QColor(255, 255, 255, 220))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(fxr, 3, 3)
            p.setPen(base.darker(140))
            f.setPixelSize(8)
            p.setFont(f)
            p.drawText(fxr, Qt.AlignmentFlag.AlignCenter, "fx")
        p.restore()
        # Griffe für Blenden (bei Hover/Auswahl)
        if (sel or self.hover_clip == c.id) and r.width() > 30:
            p.setPen(QPen(QColor("#ffffff"), 1.5))
            p.setBrush(base.darker(130))
            for x in (r.left() + c.fade_in * self.ppf, r.right() - c.fade_out * self.ppf):
                p.drawEllipse(QPointF(min(max(x, r.left() + 5), r.right() - 5), r.top() + 5), 4, 4)
        if sel:
            p.setPen(QPen(QColor("#ffffff"), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 6, 6)
            p.setPen(QPen(color("#8fb3ff"), 1.5))
            p.drawRoundedRect(r.adjusted(-1.5, -1.5, 1.5, 1.5), 7, 7)

    def paint_wave(self, p, c, m, r):
        peaks = self.host.waves.get(m.id)
        if not peaks:
            return
        fps = self.p.fps
        mid = r.center().y()
        amp = r.height() / 2 - 2
        gain = 10 ** (c.volume / 20) if not c.muted else 0.05
        p.setPen(QPen(QColor(255, 255, 255, 170), 1))
        x0 = max(int(r.left()), HEADER_W)
        x1 = min(int(r.right()), self.width())
        for x in range(x0, x1, 2):
            frame = (x - r.left()) / self.ppf
            i = int((c.inpoint + frame * c.speed) / fps * 50)
            if 0 <= i < len(peaks):
                level = peaks[i] * gain                     # in dB anzeigen: leise Stellen bleiben sichtbar
                v = max(0.0, 1 + 20 * math.log10(level) / 48) * amp if level > 1e-4 else 0.0
                p.drawLine(QPointF(x, mid - v), QPointF(x, mid + v))

    def paint_transition(self, p, c):
        L = c.trans_in.get("length", 0)
        top = self.track_top(c.track)
        t = self.p.track(c.track)
        h = self.track_height(t) if t else VIDEO_H
        r = QRectF(self.fx(c.start), top + 3, max(6.0, L * self.ppf), h - 6)
        p.setPen(QPen(QColor("#ffffff"), 1.4))
        p.setBrush(QColor(20, 24, 36, 150))
        p.drawRoundedRect(r, 6, 6)
        p.setPen(QPen(QColor(255, 255, 255, 160), 1))
        p.drawLine(r.topLeft() + QPointF(3, 3), r.bottomRight() - QPointF(3, 3))
        p.drawLine(r.bottomLeft() + QPointF(3, -3), r.topRight() + QPointF(-3, 3))
        if r.width() > 26:
            icon(ICONS["transition"], 16, "#ffffff").paint(p, QRect(int(r.center().x() - 8), int(r.center().y() - 8), 16, 16))

    # ---- Maus -------------------------------------------------------------------------------
    def snap(self, frame, ignore=()):
        if not self.host.snap:
            self.snap_x = None
            return frame
        cands = [0, self.host.pos] + [f for f, _ in self.p.markers]
        for c in self.p.clips:
            if c.id not in ignore:
                cands += [c.start, c.end]
        best = min(cands, key=lambda v: abs(v - frame), default=frame)
        if abs(best - frame) * self.ppf <= SNAP_PX:
            self.snap_x = self.fx(best)
            return best
        self.snap_x = None
        return frame

    def hit_kind(self, c, pos):
        r = self.clip_rect(c)
        x, y = pos.x(), pos.y()
        if y < r.top() + 11:
            if abs(x - (r.left() + c.fade_in * self.ppf)) < 7 and r.width() > 30:
                return "fade_in"
            if abs(x - (r.right() - c.fade_out * self.ppf)) < 7 and r.width() > 30:
                return "fade_out"
        if x - r.left() < EDGE and r.width() > 3 * EDGE:
            return "trim_l"
        if r.right() - x < EDGE and r.width() > 3 * EDGE:
            return "trim_r"
        return "move"

    def mousePressEvent(self, e):
        pos = e.position()
        self.setFocus()
        if pos.y() < RULER_H and pos.x() >= HEADER_W:
            self.drag = {"op": "scrub"}
            self.host.seek(self.frame_at(pos.x()))
            return
        if pos.x() < HEADER_W:
            self.header_click(e)
            return
        c = self.clip_at(pos)
        t = self.track_at(pos.y())
        if e.button() == Qt.MouseButton.RightButton:
            if c is not None:
                if c.id not in self.host.selected:
                    self.host.select([c.id])
                self.host.clip_menu(c, e.globalPosition().toPoint(), self.frame_at(pos.x()))
            return
        if c is None:
            if not (e.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                self.host.select([])
            self.rubber = QRectF(pos, pos)
            self.drag = {"op": "rubber", "origin": pos}
            self.host.seek(self.frame_at(pos.x()))
            return
        if t is not None and t.locked:
            self.host.select([c.id])
            return
        tool = self.host.tool
        if tool == "razor":
            frame = self.snap(self.frame_at(pos.x()))
            self.host.split_at([c], frame)
            self.snap_x = None
            return
        if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            sel = list(self.host.selected)
            sel.remove(c.id) if c.id in sel else sel.append(c.id)
            self.host.select(sel)
        elif c.id not in self.host.selected:
            self.host.select([c.id])
        op = "slip" if tool == "slip" else self.hit_kind(c, pos)
        ids = list(self.host.selected) if op == "move" else [c.id]
        orig = {i: self._state(self.p.clip(i)) for i in ids if self.p.clip(i)}
        self.drag = {"op": op, "clip": c.id, "ids": ids, "orig": orig, "x0": pos.x(), "frame0": self.frame_at(pos.x()),
                     "track0": c.track, "moved": False}

    @staticmethod
    def _state(c):
        return dict(start=c.start, length=c.length, inpoint=c.inpoint, track=c.track, fade_in=c.fade_in, fade_out=c.fade_out)

    def _restore(self):
        for i, st in self.drag["orig"].items():
            c = self.p.clip(i)
            if c:
                for k, v in st.items():
                    setattr(c, k, v)

    def mouseMoveEvent(self, e):
        pos = e.position()
        if self.drag is None:
            c = self.clip_at(pos)
            hid = c.id if c else None
            if hid != self.hover_clip:
                self.hover_clip = hid
                self.update()
            if self.host.tool == "razor" and c is not None:
                self.setCursor(Qt.CursorShape.SplitHCursor)
            elif c is not None and self.host.tool == "select":
                k = self.hit_kind(c, pos)
                self.setCursor(Qt.CursorShape.SizeHorCursor if k.startswith("trim") else
                               Qt.CursorShape.PointingHandCursor if k.startswith("fade") else Qt.CursorShape.ArrowCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
            return
        op = self.drag["op"]
        if op == "scrub":
            self.host.seek(self.frame_at(pos.x()))
            return
        if op == "rubber":
            self.rubber = QRectF(self.drag["origin"], pos)
            r = self.rubber.normalized()
            ids = [c.id for c in self.p.clips if self.clip_rect(c).intersects(r)]
            self.host.select(ids)
            self.update()
            return
        c = self.p.clip(self.drag["clip"])
        if c is None:
            return
        self._restore()
        df = round((pos.x() - self.drag["x0"]) / self.ppf)
        o = self.drag["orig"][c.id]
        if op == "move":
            new_start = max(0, o["start"] + df)
            snapped = self.snap(new_start, self.drag["ids"])
            if snapped == new_start:
                end_snap = self.snap(new_start + o["length"], self.drag["ids"]) - o["length"]
                snapped = end_snap if self.snap_x is not None else new_start
            delta = snapped - o["start"]
            lowest = min(self.drag["orig"][i]["start"] for i in self.drag["ids"])
            delta = max(delta, -lowest)
            t = self.track_at(pos.y())
            change_track = (len(self.drag["ids"]) == 1 and t is not None and not t.locked
                            and t.kind == self.p.track(o["track"]).kind)
            for i in self.drag["ids"]:
                cc = self.p.clip(i)
                cc.start = self.drag["orig"][i]["start"] + delta
                if change_track:
                    cc.track = t.id
            self.drag["moved"] = self.drag["moved"] or delta != 0 or (change_track and t.id != o["track"])
        elif op == "trim_l":
            self.p.trim_start(c, self.snap(o["start"] + df, [c.id]))
            self.drag["moved"] = True
        elif op == "trim_r":
            self.p.trim_end(c, self.snap(o["start"] + o["length"] + df, [c.id]))
            self.drag["moved"] = True
        elif op == "fade_in":
            c.fade_in = max(0, min(c.length - c.fade_out, o["fade_in"] + df))
            self.drag["moved"] = True
        elif op == "fade_out":
            c.fade_out = max(0, min(c.length - c.fade_in, o["fade_out"] - df))
            self.drag["moved"] = True
        elif op == "slip":
            m = self.p.media_item(c.media)
            if m and m.duration:
                c.inpoint = max(0, min(m.duration - round(c.length * c.speed), o["inpoint"] - round(df * c.speed)))
                self.drag["moved"] = True
        self.update()

    def mouseReleaseEvent(self, e):
        d, self.drag = self.drag, None
        self.snap_x = None
        if d is None:
            return
        if d["op"] == "rubber":
            self.rubber = None
            self.update()
            return
        if d["op"] == "scrub" or not d.get("moved"):
            self.update()
            return
        final = {i: self._state(self.p.clip(i)) for i in d["ids"] if self.p.clip(i)}
        self.drag = d
        self._restore()
        self.drag = None
        labels = {"move": tr("Clip verschieben"), "trim_l": tr("Clip kürzen"), "trim_r": tr("Clip kürzen"),
                  "fade_in": tr("Einblenden"), "fade_out": tr("Ausblenden"), "slip": tr("Inhalt verschieben")}

        def apply(p):
            for i, st in final.items():
                c = p.clip(i)
                for k, v in st.items():
                    setattr(c, k, v)
            if d["op"] == "move":
                for i in final:
                    c = p.clip(i)
                    c.trans_in = {}
                    p.make_room(c.track, c.start, c.end, ignore=set(final))
            validate_transitions(p)
        self.host.change(labels.get(d["op"], tr("Bearbeiten")), apply)

    def mouseDoubleClickEvent(self, e):
        c = self.clip_at(e.position())
        if c is not None:
            self.host.focus_clip(c)

    def header_click(self, e):
        pos = e.position()
        t = self.track_at(pos.y())
        if t is None:
            return
        if e.button() == Qt.MouseButton.RightButton:
            self.header_menu(t, e.globalPosition().toPoint())
            return
        top = self.track_top(t.id)
        for name, rect, _on in self.header_buttons(t, top, self.track_height(t)):
            if rect.adjusted(-3, -3, 3, 3).contains(pos):
                attr = "locked" if name in ("lock", "unlock") else "hidden" if name in ("eye", "eye-off") else "muted"
                label = {"locked": tr("Spur sperren"), "hidden": tr("Spur ausblenden"), "muted": tr("Spur stumm")}[attr]
                self.host.change(label, lambda p, tid=t.id, a=attr: setattr(p.track(tid), a, not getattr(p.track(tid), a)))
                return

    def header_menu(self, t, gpos):
        m = QMenu(self)
        m.addAction(tr("Videospur hinzufügen"), lambda: self.host.change(tr("Spur hinzufügen"), lambda p: p.add_track("video")))
        m.addAction(tr("Tonspur hinzufügen"), lambda: self.host.change(tr("Spur hinzufügen"), lambda p: p.add_track("audio")))
        m.addSeparator()

        def rename():
            name, ok = QInputDialog.getText(self, tr("Spur umbenennen"), tr("Name"), text=t.name)
            if ok and name.strip():
                self.host.change(tr("Spur umbenennen"), lambda p: setattr(p.track(t.id), "name", name.strip()[:16]))
        m.addAction(tr("Umbenennen …"), rename)
        same = [x for x in self.p.tracks if x.kind == t.kind]
        a = m.addAction(tr("Spur entfernen"), lambda: self.host.change(tr("Spur entfernen"), lambda p: p.remove_track(t.id)))
        a.setEnabled(len(same) > 1)
        m.exec(gpos)

    # ---- Ziehen aus der Ablage --------------------------------------------------------------
    def dragEnterEvent(self, e):
        md = e.mimeData()
        if any(md.hasFormat(f) for f in (MIME_MEDIA, MIME_EFFECT, MIME_TRANSITION, MIME_TITLE)):
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        md = e.mimeData()
        pos = e.position()
        t = self.track_at(pos.y())
        frame = self.frame_at(pos.x())
        self.drop_hint = None
        if md.hasFormat(MIME_MEDIA):
            mid = bytes(md.data(MIME_MEDIA)).decode()
            m = self.p.media_item(mid)
            if m and t:
                length = self.host.default_length(m)
                tt = self.host.drop_track(m, t)
                if tt:
                    start = self.snap(frame, ())
                    top = self.track_top(tt.id)
                    self.drop_hint = (QRectF(self.fx(start), top + 3, length * self.ppf, self.track_height(tt) - 6), m.name)
        elif md.hasFormat(MIME_TITLE) and t and t.kind == "video":
            start = self.snap(frame, ())
            self.drop_hint = (QRectF(self.fx(start), self.track_top(t.id) + 3, self.p.fps * 5 * self.ppf,
                                     self.track_height(t) - 6), tr("Titel"))
        elif md.hasFormat(MIME_EFFECT) or md.hasFormat(MIME_TRANSITION):
            c = self.clip_at(pos)
            if c:
                self.drop_hint = (self.clip_rect(c), "")
        e.acceptProposedAction()
        self.update()

    def dragLeaveEvent(self, _e):
        self.drop_hint = None
        self.snap_x = None
        self.update()

    def dropEvent(self, e):
        md = e.mimeData()
        pos = e.position()
        t = self.track_at(pos.y())
        frame = self.snap(self.frame_at(pos.x()), ())
        self.drop_hint = None
        self.snap_x = None
        if md.hasFormat(MIME_MEDIA) and t:
            self.host.add_media_clip(bytes(md.data(MIME_MEDIA)).decode(), t, frame)
        elif md.hasFormat(MIME_TITLE) and t:
            self.host.add_title(bytes(md.data(MIME_TITLE)).decode(), t if t.kind == "video" else None, frame)
        elif md.hasFormat(MIME_EFFECT):
            c = self.clip_at(pos)
            if c:
                self.host.add_effect(c.id, bytes(md.data(MIME_EFFECT)).decode())
        elif md.hasFormat(MIME_TRANSITION):
            c = self.clip_at(pos)
            if c:
                self.host.add_transition(c.id, bytes(md.data(MIME_TRANSITION)).decode())
        e.acceptProposedAction()
        self.update()


def validate_transitions(p):
    """Übergänge gelten nur, wenn der vorherige Clip genau um die Übergangslänge überlappt."""
    for t in p.tracks:
        clips = p.clips_on(t.id)
        for prev, c in zip([None] + clips, clips):
            if c.trans_in:
                L = c.trans_in.get("length", 0)
                if prev is None or prev.end != c.start + L or L >= c.length or L >= prev.length:
                    c.trans_in = {}


class Timeline(QWidget):
    """Zeitleiste mit Bildlaufleisten."""

    def __init__(self, host):
        super().__init__()
        self.view = TimelineView(host)
        self.h = QScrollBar(Qt.Orientation.Horizontal)
        self.v = QScrollBar(Qt.Orientation.Vertical)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)
        grid.addWidget(self.view, 0, 0)
        grid.addWidget(self.v, 0, 1)
        grid.addWidget(self.h, 1, 0)
        self.view.zoomChanged.connect(self.sync)
        self.h.valueChanged.connect(self._h)
        self.v.valueChanged.connect(self._v)
        self._quiet = False

    def sync(self):
        self._quiet = True
        vw = self.view
        self.h.setRange(0, max(0, int(vw.content_width() - vw.width() + 200)))
        self.h.setPageStep(max(1, vw.width()))
        self.h.setValue(int(vw.sx))
        self.v.setRange(0, max(0, int(vw.content_height() - vw.height())))
        self.v.setPageStep(max(1, vw.height()))
        self.v.setValue(int(vw.sy))
        self.v.setVisible(self.v.maximum() > 0)
        self._quiet = False

    def _h(self, v):
        if not self._quiet:
            self.view.sx = v
            self.view.update()

    def _v(self, v):
        if not self._quiet:
            self.view.sy = v
            self.view.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.sync()

    def update(self):
        self.view.update()
        self.sync()
