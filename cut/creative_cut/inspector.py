"""Rechte Seite: Eigenschaften des ausgewählten Clips – Bild (mit Keyframes), Tempo, Ton, Blenden,
Übergang, Titeltext und der Effektstapel mit Farbrädern."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import colorsys
import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QConicalGradient, QFont, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFileDialog, QFontComboBox, QFrame, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QScrollArea, QSlider, QToolButton, QVBoxLayout,
    QWidget,
)
try:  # Gibeon-Dialoge
    from creative_dialogs import QColorDialog, QFileDialog  # noqa: F811
except ImportError:
    pass

from . import catalog, titles
from .engine import TRANSFORM_DEFAULT, interp
from .style import ICONS, color, icon
from .timeline import timecode

TRANSFORM_PARAMS = (
    ("x", tr("Position X"), 0.0, 1.0, 0.005, ""),
    ("y", tr("Position Y"), 0.0, 1.0, 0.005, ""),
    ("scale", tr("Größe"), 0.05, 4.0, 0.01, ""),
    ("rotation", tr("Drehung"), -360.0, 360.0, 0.5, "°"),
    ("opacity", tr("Deckkraft"), 0.0, 1.0, 0.01, ""),
)


class ParamRow(QWidget):
    """Regler + Zahl + Keyframe-Raute."""
    edited = Signal(float)
    keyToggled = Signal()

    def __init__(self, label, lo, hi, step, unit="", keyframes=True):
        super().__init__()
        self.lo, self.hi = lo, hi
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lab = QLabel(label)
        lab.setObjectName("muted")
        lab.setMinimumWidth(70)
        lay.addWidget(lab)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.setAccessibleName(label)
        lay.addWidget(self.slider, 1)
        self.spin = QDoubleSpinBox()
        self.spin.setRange(lo, hi)
        self.spin.setSingleStep(step)
        self.spin.setDecimals(0 if step >= 1 else 2 if step >= 0.01 else 3)
        self.spin.setSuffix(unit)
        self.spin.setFixedWidth(66)
        self.spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        self.spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        lay.addWidget(self.spin)
        self.key = QToolButton()
        self.key.setCheckable(True)
        self.key.setFixedSize(22, 22)
        self.key.setToolTip(tr("Keyframe an dieser Stelle setzen/entfernen"))
        self.key.setAccessibleName(tr("Keyframe"))
        self.key.setVisible(keyframes)
        self.key.clicked.connect(self.keyToggled)
        lay.addWidget(self.key)
        self._quiet = False
        self.slider.valueChanged.connect(self._from_slider)
        self.spin.valueChanged.connect(self._from_spin)
        self._paint_key(False, False)

    def _paint_key(self, has_keys, at_frame):
        fill = "#8fb3ff" if at_frame else "none"
        stroke = "#8fb3ff" if has_keys else "#6f7a92"
        self.key.setIcon(icon(ICONS["key"], 13, stroke, fill=fill))

    def set_value(self, v, has_keys=False, at_frame=False):
        self._quiet = True
        self.spin.setValue(v)
        self.slider.setValue(round((v - self.lo) / (self.hi - self.lo) * 1000))
        self.key.setChecked(at_frame)
        self._paint_key(has_keys, at_frame)
        self._quiet = False

    def _from_slider(self, s):
        if self._quiet:
            return
        v = self.lo + (self.hi - self.lo) * s / 1000
        self._quiet = True
        self.spin.setValue(v)
        self._quiet = False
        self.edited.emit(v)

    def _from_spin(self, v):
        if self._quiet:
            return
        self._quiet = True
        self.slider.setValue(round((v - self.lo) / (self.hi - self.lo) * 1000))
        self._quiet = False
        self.edited.emit(v)


class ColorWheel(QWidget):
    """Farbrad: Punkt in der Mitte = neutral; Richtung = Farbe, Abstand = Stärke."""
    changed = Signal(float, float)          # Winkel (Grad), Stärke 0–1

    def __init__(self, label):
        super().__init__()
        self.label = label
        self.angle, self.amount = 0.0, 0.0
        self.setFixedSize(96, 112)
        self.setToolTip(tr("{v0}: ziehen zum Einfärben, Doppelklick setzt zurück", v0=label))
        self.setCursor(Qt.CursorShape.CrossCursor)

    def set_value(self, angle, amount):
        self.angle, self.amount = angle, max(0.0, min(1.0, amount))
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(6, 4, 84, 84)
        g = QConicalGradient(r.center(), 0)
        for i in range(7):
            g.setColorAt(i / 6, QColor.fromHsvF((i / 6) % 1.0, 1, 1))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(r)
        rg = QRadialGradient(r.center(), 42)
        bg = color("#1c2029")
        c0 = QColor(bg)
        c0.setAlpha(255)
        c1 = QColor(bg)
        c1.setAlpha(0)
        rg.setColorAt(0, c0)
        rg.setColorAt(0.85, c1)
        p.setBrush(rg)
        p.drawEllipse(r)
        p.setPen(QPen(color("#3a4252"), 1))
        p.drawLine(QPointF(r.center().x() - 5, r.center().y()), QPointF(r.center().x() + 5, r.center().y()))
        p.drawLine(QPointF(r.center().x(), r.center().y() - 5), QPointF(r.center().x(), r.center().y() + 5))
        a = math.radians(self.angle)
        pt = r.center() + QPointF(math.cos(a), -math.sin(a)) * self.amount * 38
        p.setPen(QPen(QColor("#1b1f3a"), 2))
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(pt, 5.5, 5.5)
        p.setPen(color("#9aa6c4"))
        p.drawText(QRectF(0, 92, 96, 18), Qt.AlignmentFlag.AlignCenter, self.label)
        p.end()

    def _set(self, pos):
        c = QPointF(48, 46)
        d = pos - c
        self.amount = min(1.0, math.hypot(d.x(), d.y()) / 38)
        self.angle = math.degrees(math.atan2(-d.y(), d.x())) % 360
        self.update()
        self.changed.emit(self.angle, self.amount)

    def mousePressEvent(self, e):
        self._set(e.position())

    def mouseMoveEvent(self, e):
        if e.buttons():
            self._set(e.position())

    def mouseDoubleClickEvent(self, _e):
        self.amount = 0.0
        self.update()
        self.changed.emit(self.angle, 0.0)


# Farbrad ↔ RGB-Verschiebung (Mittelwert = Helligkeit, Rest = Farbton)
WHEELS = (("lift", tr("Schatten"), 0.0, 0.25), ("gamma", tr("Mitten"), 1.0, 0.6), ("gain", tr("Lichter"), 1.0, 0.6))


def wheel_to_rgb(angle, amount, master, base, rng):
    r, g, b = colorsys.hsv_to_rgb((angle % 360) / 360, 1, 1)
    m = (r + g + b) / 3
    return tuple(base + master + (c - m) * amount * rng for c in (r, g, b))


def rgb_to_wheel(rgb, base, rng):
    d = [c - base for c in rgb]
    master = sum(d) / 3
    d = [c - master for c in d]
    x = d[0] - 0.5 * (d[1] + d[2])
    y = math.sqrt(3) / 2 * (d[1] - d[2])
    return (math.degrees(math.atan2(y, x)) % 360, min(1.0, math.hypot(x, y) / rng if rng else 0), master)


class Inspector(QFrame):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.setObjectName("panel")
        self.setMinimumWidth(340)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        head.setContentsMargins(12, 10, 12, 6)
        t = QLabel(tr("Eigenschaften"))
        t.setObjectName("panelTitle")
        head.addWidget(t)
        self.subtitle = QLabel("")
        self.subtitle.setObjectName("muted")
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        head.addWidget(self.subtitle, 1)
        outer.addLayout(head)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(self.scroll, 1)
        self.signature = None
        self.rows = {}            # (bereich, schlüssel) → ParamRow
        self.clip_id = None
        self.rebuild()

    # ---- Hilfen -----------------------------------------------------------------------------
    @property
    def clip(self):
        return self.host.project.clip(self.clip_id) if self.clip_id else None

    def rel(self, clip):
        return max(0, min(clip.length - 1, self.host.pos - clip.start))

    def _sig(self, clip):
        if clip is None:
            return None
        return (clip.id, clip.kind, clip.track, tuple((e.id, e.key) for e in clip.effects), bool(clip.trans_in))

    def refresh(self):
        sel = self.host.selected
        clip = self.host.project.clip(sel[0]) if len(sel) == 1 else None
        self.clip_id = clip.id if clip else None
        if self._sig(clip) != self.signature:
            self.rebuild()
        else:
            self.update_values()

    def change(self, label, fn, merge=None):
        cid = self.clip_id
        self.host.change(label, lambda p: fn(p.clip(cid)) if p.clip(cid) else None, merge=merge)

    # ---- Aufbau -----------------------------------------------------------------------------
    def rebuild(self):
        self.rows = {}
        self.extra = {}
        clip = self.clip
        self.signature = self._sig(clip)
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(12, 0, 12, 12)
        lay.setSpacing(10)
        if clip is None:
            n = len(self.host.selected)
            self.subtitle.setText("")
            msg = QLabel(tr("{v0} Clips ausgewählt.", v0=n) if n > 1 else
                         tr("Wähle einen Clip in der Zeitleiste aus, um Bild, Ton, Tempo und Effekte einzustellen.\n\nEffekte und Übergänge ziehst du aus der Ablage links auf einen Clip."))
            msg.setObjectName("hint")
            msg.setWordWrap(True)
            lay.addWidget(msg)
            lay.addStretch(1)
            self.scroll.setWidget(body)
            return
        p = self.host.project
        track = p.track(clip.track)
        media = p.media_item(clip.media) if clip.kind == "media" else None
        audio_track = track is not None and track.kind == "audio"
        self.subtitle.setText((media.name if media else tr("Titel") if clip.kind == "title" else tr("Farbfläche"))
                              + "  ·  " + timecode(clip.length, p.fps))
        if clip.kind == "title":
            lay.addWidget(self._title_box(clip))
        if clip.kind == "color":
            lay.addWidget(self._color_box(clip))
        if not audio_track:
            lay.addWidget(self._transform_box(clip))
        if clip.kind == "media" and media and media.kind != "image":
            lay.addWidget(self._speed_box(clip))
        if clip.kind == "media" and media and media.has_audio:
            lay.addWidget(self._audio_box(clip))
        lay.addWidget(self._fade_box(clip))
        if clip.trans_in:
            lay.addWidget(self._transition_box(clip))
        for inst in clip.effects:
            box = self._effect_box(clip, inst)
            if box is not None:
                lay.addWidget(box)
        add = QLabel(tr("Weitere Effekte: in der Ablage links unter „Effekte“ auf den Clip ziehen."))
        add.setObjectName("hint")
        add.setWordWrap(True)
        lay.addWidget(add)
        lay.addStretch(1)
        self.scroll.setWidget(body)
        self.update_values()

    def _group(self, title):
        g = QGroupBox(title)
        lay = QVBoxLayout(g)
        lay.setSpacing(6)
        return g, lay

    # Bild ---------------------------------------------------------------------------------
    def _transform_box(self, clip):
        g, lay = self._group(tr("Bild"))
        for key, label, lo, hi, step, unit in TRANSFORM_PARAMS:
            row = ParamRow(label, lo, hi, step, unit)
            row.edited.connect(lambda v, k=key: self._set_transform(k, v))
            row.keyToggled.connect(lambda k=key: self._toggle_transform_key(k))
            lay.addWidget(row)
            self.rows[("t", key)] = row
        reset = QPushButton(tr("Bild zurücksetzen"))
        reset.clicked.connect(lambda: self.change(tr("Bild zurücksetzen"), lambda c: (c.transform.clear(), c.transform_keys.clear())))
        lay.addWidget(reset)
        return g

    def _set_transform(self, key, v):
        rel = self.rel(self.clip)

        def fn(c):
            keys = c.transform_keys.get(key)
            if keys:
                keys[:] = [k for k in keys if k[0] != rel] + [[rel, v]]
                keys.sort()
            else:
                c.transform[key] = v
        self.change(tr("Bild ändern"), fn, merge=("t", key))

    def _toggle_transform_key(self, key):
        rel = self.rel(self.clip)

        def fn(c):
            keys = c.transform_keys.setdefault(key, [])
            if any(k[0] == rel for k in keys):
                keys[:] = [k for k in keys if k[0] != rel]
                if not keys:
                    c.transform_keys.pop(key, None)
            else:
                v = interp(keys, rel, c.transform.get(key, TRANSFORM_DEFAULT[key]))
                keys.append([rel, v])
                keys.sort()
        self.change(tr("Keyframe"), fn)

    # Tempo --------------------------------------------------------------------------------
    def _speed_box(self, clip):
        g, lay = self._group(tr("Tempo"))
        row = QHBoxLayout()
        lab = QLabel(tr("Geschwindigkeit"))
        lab.setObjectName("muted")
        row.addWidget(lab)
        spin = QDoubleSpinBox()
        spin.setRange(0.1, 8.0)
        spin.setSingleStep(0.1)
        spin.setSuffix(" ×")
        spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        spin.setValue(abs(clip.speed))
        row.addWidget(spin)
        rev = QCheckBox(tr("Rückwärts"))
        rev.setChecked(clip.speed < 0)
        row.addWidget(rev)
        lay.addLayout(row)
        presets = QHBoxLayout()
        for v in (0.25, 0.5, 1.0, 2.0, 4.0):
            b = QPushButton(f"{v:g}×")
            b.setStyleSheet("QPushButton { padding: 3px 6px; }")
            b.clicked.connect(lambda _c=False, val=v: spin.setValue(val))
            presets.addWidget(b)
        lay.addLayout(presets)

        def apply():
            new = spin.value() * (-1 if rev.isChecked() else 1)
            self.host.set_speed(self.clip_id, new)
        spin.editingFinished.connect(apply)
        spin.valueChanged.connect(lambda _v: apply() if not spin.hasFocus() else None)
        rev.toggled.connect(lambda _v: apply())
        return g

    # Ton ----------------------------------------------------------------------------------
    def _audio_box(self, clip):
        g, lay = self._group(tr("Ton"))
        row = ParamRow(tr("Lautstärke"), -40, 12, 0.5, " dB", keyframes=False)
        row.edited.connect(lambda v: self.change(tr("Lautstärke"), lambda c: setattr(c, "volume", v), merge="vol"))
        lay.addWidget(row)
        self.rows[("a", "volume")] = row
        mute = QCheckBox(tr("Stumm"))
        mute.setChecked(clip.muted)
        mute.toggled.connect(lambda on: self.change(tr("Stumm"), lambda c: setattr(c, "muted", on)))
        lay.addWidget(mute)
        track = self.host.project.track(clip.track)
        if track and track.kind == "video":
            b = QPushButton(tr("Ton auf eigene Spur abtrennen"))
            b.clicked.connect(lambda: self.host.detach_audio(self.clip_id))
            lay.addWidget(b)
        return g

    # Blenden ------------------------------------------------------------------------------
    def _fade_box(self, clip):
        g, lay = self._group(tr("Blenden"))
        fps = self.host.project.fps
        for attr, label in (("fade_in", tr("Einblenden")), ("fade_out", tr("Ausblenden"))):
            row = ParamRow(label, 0, max(0.1, clip.length / fps), 0.05, " s", keyframes=False)
            row.edited.connect(lambda v, a=attr: self.change(tr("Blende"), lambda c: setattr(
                c, a, max(0, min(c.length - (c.fade_out if a == "fade_in" else c.fade_in), round(v * fps)))), merge=a))
            lay.addWidget(row)
            self.rows[("f", attr)] = row
        hint = QLabel(tr("Tipp: Die runden Griffe oben am Clip in der Zeitleiste ziehen."))
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        return g

    # Übergang -----------------------------------------------------------------------------
    def _transition_box(self, clip):
        g, lay = self._group(tr("Übergang vom vorherigen Clip"))
        box = QComboBox()
        for key, name, _s, _p in catalog.TRANSITIONS:
            box.addItem(name, key)
        box.setCurrentIndex(max(0, box.findData(clip.trans_in.get("key"))))
        box.currentIndexChanged.connect(lambda _i: self.change(tr("Übergang"), lambda c: c.trans_in.update(key=box.currentData())))
        lay.addWidget(box)
        fps = self.host.project.fps
        row = ParamRow(tr("Dauer"), 0.1, 5.0, 0.05, " s", keyframes=False)
        row.set_value(clip.trans_in.get("length", 0) / fps)
        row.edited.connect(lambda v: self.host.set_transition_length(self.clip_id, round(v * fps)))
        lay.addWidget(row)
        rm = QPushButton(tr("Übergang entfernen"))
        rm.setObjectName("danger")
        rm.clicked.connect(lambda: self.change(tr("Übergang entfernen"), lambda c: self.host.project_remove_transition(c)))
        lay.addWidget(rm)
        return g

    # Titel --------------------------------------------------------------------------------
    def _title_box(self, clip):
        g, lay = self._group(tr("Titel"))
        v = titles.values(clip.title)
        text = QPlainTextEdit(v["text"])
        text.setFixedHeight(70)
        text.textChanged.connect(lambda: self.change(tr("Titeltext"), lambda c: c.title.__setitem__("text", text.toPlainText()), merge="titletext"))
        lay.addWidget(text)
        grid = QGridLayout()
        font = QFontComboBox()
        font.setCurrentFont(QFont(v["schrift"]))
        font.currentFontChanged.connect(lambda f: self.change(tr("Schrift"), lambda c: c.title.__setitem__("schrift", f.family())))
        grid.addWidget(QLabel(tr("Schrift")), 0, 0)
        grid.addWidget(font, 0, 1, 1, 2)
        weight = QComboBox()
        for w, name in ((300, tr("Leicht")), (400, tr("Normal")), (600, tr("Halbfett")), (700, tr("Fett")), (900, tr("Schwarz"))):
            weight.addItem(name, w)
        weight.setCurrentIndex(max(0, weight.findData(int(v["gewicht"]) // 100 * 100)))
        weight.currentIndexChanged.connect(lambda _i: self.change(tr("Schriftstärke"), lambda c: c.title.__setitem__("gewicht", weight.currentData())))
        grid.addWidget(QLabel(tr("Stärke")), 1, 0)
        grid.addWidget(weight, 1, 1)
        col = QPushButton(tr("Farbe"))
        col.setStyleSheet(f"QPushButton {{ border-left: 14px solid {v['farbe']}; }}")
        col.clicked.connect(lambda: self._pick(clip.title.get("farbe", "#ffffff"), "farbe"))
        grid.addWidget(col, 1, 2)
        align = QComboBox()
        for a, name in (("links", tr("Links")), ("mitte", tr("Mitte")), ("rechts", tr("Rechts"))):
            align.addItem(name, a)
        align.setCurrentIndex(max(0, align.findData(v["ausrichtung"])))
        align.currentIndexChanged.connect(lambda _i: self.change(tr("Ausrichtung"), lambda c: c.title.__setitem__("ausrichtung", align.currentData())))
        grid.addWidget(QLabel(tr("Ausrichtung")), 2, 0)
        grid.addWidget(align, 2, 1, 1, 2)
        motion = QComboBox()
        for m, name in (("", tr("Keine Bewegung")), ("blende", tr("Ein-/Ausblenden")), ("hoch", tr("Abspann (nach oben)"))):
            motion.addItem(name, m)
        motion.setCurrentIndex(max(0, motion.findData(v["bewegung"])))
        motion.currentIndexChanged.connect(lambda _i: self.change(tr("Bewegung"), lambda c: c.title.__setitem__("bewegung", motion.currentData())))
        grid.addWidget(QLabel(tr("Bewegung")), 3, 0)
        grid.addWidget(motion, 3, 1, 1, 2)
        lay.addLayout(grid)
        for key, label, lo, hi, step in (("groesse", tr("Größe"), 1.0, 30.0, 0.1), ("x", tr("Position X"), 0.0, 1.0, 0.005),
                                         ("y", tr("Position Y"), 0.0, 1.0, 0.005), ("kontur", tr("Kontur"), 0.0, 2.0, 0.02),
                                         ("buchstabenabstand", tr("Abstand"), -5.0, 40.0, 0.5)):
            row = ParamRow(label, lo, hi, step, keyframes=False)
            row.set_value(float(v[key]))
            row.edited.connect(lambda val, k=key: self.change(tr("Titel"), lambda c: c.title.__setitem__(k, val), merge=("title", k)))
            lay.addWidget(row)
        checks = QHBoxLayout()
        for key, label in (("schatten", tr("Schatten")), ("kasten", tr("Kasten")), ("kursiv", tr("Kursiv"))):
            cb = QCheckBox(label)
            cb.setChecked(bool(v[key]))
            cb.toggled.connect(lambda on, k=key: self.change(tr("Titel"), lambda c: c.title.__setitem__(k, on)))
            checks.addWidget(cb)
        lay.addLayout(checks)
        if v["kasten"]:
            kb = QPushButton(tr("Kastenfarbe"))
            kb.setStyleSheet(f"QPushButton {{ border-left: 14px solid {v['kastenfarbe']}; }}")
            kb.clicked.connect(lambda: self._pick(clip.title.get("kastenfarbe", "#4f5be3"), "kastenfarbe"))
            lay.addWidget(kb)
        return g

    def _pick(self, current, key):
        c = QColorDialog.getColor(QColor(current), self, tr("Farbe wählen"))
        if c.isValid():
            self.change(tr("Farbe"), lambda clip: clip.title.__setitem__(key, c.name()))
            self.signature = None

    def _color_box(self, clip):
        g, lay = self._group(tr("Farbfläche"))
        b = QPushButton(tr("Farbe wählen"))
        b.setStyleSheet(f"QPushButton {{ border-left: 18px solid {clip.color}; }}")

        def pick():
            c = QColorDialog.getColor(QColor(self.clip.color), self, tr("Farbe wählen"))
            if c.isValid():
                self.change(tr("Farbe"), lambda clip: setattr(clip, "color", c.name()))
                self.signature = None
        b.clicked.connect(pick)
        lay.addWidget(b)
        return g

    # Effekte ------------------------------------------------------------------------------
    def _effect_box(self, clip, inst):
        eff = catalog.BY_KEY.get(inst.key)
        if eff is None:
            return None
        g = QGroupBox()
        lay = QVBoxLayout(g)
        head = QHBoxLayout()
        on = QCheckBox(eff.name)
        on.setChecked(inst.enabled)
        on.setStyleSheet("QCheckBox { font-weight: bold; }")
        on.toggled.connect(lambda v, i=inst.id: self.change(tr("Effekt ein/aus"), lambda c: setattr(self._inst(c, i), "enabled", v)))
        head.addWidget(on, 1)
        for name, tip, fn in (("up", tr("Nach oben"), lambda i=inst.id: self._move(i, -1)),
                              ("down", tr("Nach unten"), lambda i=inst.id: self._move(i, 1)),
                              ("trash", tr("Effekt entfernen"), lambda i=inst.id: self.change(
                                  tr("Effekt entfernen"), lambda c: c.effects.remove(self._inst(c, i))))):
            b = QToolButton()
            b.setIcon(icon(ICONS[name], 14, "#9aa6c4"))
            b.setToolTip(tip)
            b.setAccessibleName(tip)
            b.clicked.connect(fn)
            head.addWidget(b)
        lay.addLayout(head)
        if eff.key == "farbrad":
            lay.addLayout(self._wheels(inst))
            return g
        for prm in eff.params:
            if prm.kind == "color":
                b = QPushButton(tr("Farbe aus dem Bild: {v0}", v0="#%06x" % int(inst.values.get(prm.key, prm.default))))

                def pick(_c=False, i=inst.id, k=prm.key, d=prm.default):
                    cur = QColor("#%06x" % int(self._inst(self.clip, i).values.get(k, d)))
                    c = QColorDialog.getColor(cur, self, tr("Farbe wählen"))
                    if c.isValid():
                        self.change(tr("Effekt"), lambda cl: self._inst(cl, i).values.__setitem__(k, c.rgb() & 0xFFFFFF))
                        self.signature = None
                b.clicked.connect(pick)
                lay.addWidget(b)
            elif prm.kind == "file":
                name = inst.values.get(prm.key) or tr("Datei wählen …")
                b = QPushButton(str(name).rsplit("/", 1)[-1])

                def choose(_c=False, i=inst.id, k=prm.key):
                    path, _ = QFileDialog.getOpenFileName(self, tr("LUT wählen"), "", tr("LUT (*.cube *.3dl *.dat *.m3d *.csp)"))
                    if path:
                        self.change(tr("Effekt"), lambda cl: self._inst(cl, i).values.__setitem__(k, path))
                        self.signature = None
                b.clicked.connect(choose)
                lay.addWidget(b)
            else:
                row = ParamRow(prm.label, prm.lo, prm.hi, prm.step, prm.unit, keyframes=prm.animatable)
                row.edited.connect(lambda v, i=inst.id, k=prm.key: self._set_param(i, k, v))
                row.keyToggled.connect(lambda i=inst.id, k=prm.key, d=prm.default: self._toggle_param_key(i, k, d))
                lay.addWidget(row)
                self.rows[(inst.id, prm.key)] = row
        if eff.hint:
            h = QLabel(eff.hint)
            h.setObjectName("hint")
            h.setWordWrap(True)
            lay.addWidget(h)
        return g

    def _wheels(self, inst):
        row = QHBoxLayout()
        for key, label, base, rng in WHEELS:
            col = QVBoxLayout()
            w = ColorWheel(label)
            m = QSlider(Qt.Orientation.Horizontal)
            m.setRange(-100, 100)
            m.setToolTip(tr("Helligkeit {v0}", v0=label))
            m.setAccessibleName(tr("Helligkeit {v0}", v0=label))

            def push(_a=None, _b=None, k=key, b0=base, r0=rng, wheel=w, master=m, i=inst.id):
                span = 0.5 if k == "lift" else 1.0
                rgb = wheel_to_rgb(wheel.angle, wheel.amount, master.value() / 100 * span, b0, r0)

                def fn(c):
                    vals = self._inst(c, i).values
                    for ch, v in zip("rgb", rgb):
                        vals[f"{k}_{ch}"] = round(v, 4)
                self.change(tr("Farbkorrektur"), fn, merge=("wheel", i, k))
            w.changed.connect(push)
            m.valueChanged.connect(lambda _v, f=push: f())
            col.addWidget(w, 0, Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(m)
            row.addLayout(col)
            self.extra[(inst.id, key)] = (w, m, base, rng)
        return row

    @staticmethod
    def _inst(clip, inst_id):
        return next(e for e in clip.effects if e.id == inst_id)

    def _move(self, inst_id, d):
        def fn(c):
            i = next(n for n, e in enumerate(c.effects) if e.id == inst_id)
            j = max(0, min(len(c.effects) - 1, i + d))
            c.effects[i], c.effects[j] = c.effects[j], c.effects[i]
        self.change(tr("Effekt verschieben"), fn)

    def _set_param(self, inst_id, key, v):
        rel = self.rel(self.clip)

        def fn(c):
            e = self._inst(c, inst_id)
            keys = e.keyframes.get(key)
            if keys:
                keys[:] = sorted([k for k in keys if k[0] != rel] + [[rel, v]])
            else:
                e.values[key] = v
        self.change(tr("Effekt"), fn, merge=("p", inst_id, key))

    def _toggle_param_key(self, inst_id, key, default):
        rel = self.rel(self.clip)

        def fn(c):
            e = self._inst(c, inst_id)
            keys = e.keyframes.setdefault(key, [])
            if any(k[0] == rel for k in keys):
                keys[:] = [k for k in keys if k[0] != rel]
                if not keys:
                    e.keyframes.pop(key, None)
            else:
                keys.append([rel, interp(keys, rel, e.values.get(key, default))])
                keys.sort()
        self.change(tr("Keyframe"), fn)

    # ---- Werte anzeigen ---------------------------------------------------------------------
    def update_values(self):
        clip = self.clip
        if clip is None:
            return
        rel = self.rel(clip)
        for (area, key), row in self.rows.items():
            if area == "t":
                keys = clip.transform_keys.get(key)
                v = interp(keys, rel, clip.transform.get(key, TRANSFORM_DEFAULT[key]))
                row.set_value(v, bool(keys), bool(keys) and any(k[0] == rel for k in keys))
            elif area == "a":
                row.set_value(clip.volume)
            elif area == "f":
                row.set_value(getattr(clip, key) / self.host.project.fps)
            else:
                inst = next((e for e in clip.effects if e.id == area), None)
                if inst is None:
                    continue
                prm = next(p for p in catalog.BY_KEY[inst.key].params if p.key == key)
                keys = inst.keyframes.get(key)
                v = interp(keys, rel, inst.values.get(key, prm.default))
                row.set_value(float(v), bool(keys), bool(keys) and any(k[0] == rel for k in keys))
        for (inst_id, key), (wheel, master, base, rng) in self.extra.items():
            inst = next((e for e in clip.effects if e.id == inst_id), None)
            if inst is None:
                continue
            prm = {p.key: p.default for p in catalog.BY_KEY["farbrad"].params}
            rgb = [inst.values.get(f"{key}_{ch}", prm[f"{key}_{ch}"]) for ch in "rgb"]
            angle, amount, m = rgb_to_wheel(rgb, base, rng)
            wheel.set_value(angle, amount)
            master.blockSignals(True)
            master.setValue(round(m / (0.5 if key == "lift" else 1.0) * 100))
            master.blockSignals(False)
