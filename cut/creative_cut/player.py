"""Vorschau von Cut in einem eigenen Prozess.

MLT hält beim Rendern Pythons GIL fest – im selben Prozess würde die Oberfläche bei jedem Bild kurz
stehen. Darum rendert ein Hilfsprozess Bild und Ton; die Bilder kommen über gemeinsamen Speicher
(drei Puffer im Wechsel), Befehle und Meldungen über eine Pipe.
"""
import multiprocessing as mp
import os
import time
from multiprocessing import shared_memory

from PySide6.QtCore import QObject, QSocketNotifier, Signal
from PySide6.QtGui import QImage

SLOTS = 3


# ---- Hilfsprozess -----------------------------------------------------------------------------

def _worker(conn, shm_name, slot_bytes):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication
    _app = QGuiApplication.instance() or QGuiApplication(["cut-vorschau"])    # für Titelbilder  # noqa: F841
    import mlt7 as mlt
    from . import engine, model

    engine.init()
    shm = shared_memory.SharedMemory(name=shm_name)
    st = {"project": None, "tractor": None, "audio": None, "consumer": None, "prof": None, "src": None,
          "mode": "timeline", "pos": 0, "playing": False, "speed": 1.0, "w": 960, "h": 540, "slot": 0,
          "t0": 0.0, "p0": 0, "length": 1, "fps": 30.0}

    def producer():
        return st["src"] if st["mode"] == "source" and st["src"] is not None else st["tractor"]

    def stop_audio():
        c = st["consumer"]
        if c is not None:
            c.stop()
            c.purge()
            if st["audio"] is not None:
                st["audio"].set_speed(0)

    def start_audio():
        if st["speed"] != 1.0:
            return
        if st["mode"] == "source":
            if st.get("src_audio") is None and st.get("src_path"):
                a = mlt.Producer(st["prof"], st["src_path"])       # eigener Ton-Leser (nicht der fürs Bild)
                if a.is_valid():
                    a.set("video_index", -1)
                    st["src_audio"] = a
            target = st.get("src_audio")
        else:
            target = st["audio"]
        if target is None:
            return
        c = st["consumer"]
        if c is None:
            for name in ("sdl2_audio", "rtaudio", "sdl_audio"):
                c = mlt.Consumer(st["prof"], name)
                if c.is_valid():
                    break
                c = None
            if c is None:
                return
            c.set("terminate_on_pause", "0")
            c.set("scrub_audio", "0")
            st["consumer"] = c
        c.connect(target)
        target.seek(st["pos"])
        target.set_speed(1)
        c.start()

    def load(project_dict, proxies):
        stop_audio()
        p = model.Project.from_dict(project_dict)
        if st["prof"] is None or (st["prof"].width(), st["prof"].height(), st["prof"].frame_rate_num(),
                                  st["prof"].frame_rate_den()) != (p.width, p.height, p.fps_num, p.fps_den):
            st["prof"] = engine.make_profile(p)
            st["consumer"] = None
        p.use_proxies = proxies
        st["project"] = p
        st["tractor"] = engine.build(p, st["prof"])
        st["audio"] = engine.build(p, st["prof"])
        st["length"] = max(1, p.duration)
        st["fps"] = p.fps

    def render(pos):
        prod = producer()
        if prod is None:
            return
        length = st["length"] if st["mode"] == "timeline" else max(1, prod.get_length())
        pos = max(0, min(int(pos), length - 1 if length > 1 else 0))
        st["pos"] = pos
        prod.seek(pos)
        fr = prod.get_frame()
        w, h = st["w"], st["h"]
        data = mlt.frame_get_image(fr, mlt.mlt_image_rgba, w, h)
        n = w * h * 4
        if data is None or len(data) < n:
            return
        slot = st["slot"] = (st["slot"] + 1) % SLOTS
        shm.buf[slot * slot_bytes: slot * slot_bytes + n] = bytes(data[:n])
        conn.send(("frame", slot, w, h, pos, st["mode"]))

    def play(on):
        if on and not st["playing"]:
            st["playing"] = True
            st["t0"], st["p0"] = time.monotonic(), st["pos"]
            start_audio()
        elif not on and st["playing"]:
            st["playing"] = False
            stop_audio()
        conn.send(("state", st["playing"], st["speed"]))

    while True:
        wait = 0.001 if st["playing"] else 0.5
        try:
            has = conn.poll(wait)
        except (EOFError, OSError):
            break
        while has:
            try:
                msg = conn.recv()
            except (EOFError, OSError):
                return
            cmd = msg[0]
            if cmd == "quit":
                stop_audio()
                return
            if cmd == "load":
                load(msg[1], msg[2])
                if st["mode"] == "timeline":
                    if st["playing"]:
                        st["t0"], st["p0"] = time.monotonic(), st["pos"]
                        start_audio()
                    render(st["pos"])
            elif cmd == "size":
                st["w"], st["h"] = msg[1], msg[2]
                if not st["playing"]:
                    render(st["pos"])
            elif cmd == "seek":
                if st["mode"] != msg[2]:
                    st["mode"] = msg[2]
                st["pos"] = msg[1]
                if st["playing"]:
                    stop_audio()
                    st["t0"], st["p0"] = time.monotonic(), st["pos"]
                    start_audio()
                render(msg[1])
            elif cmd == "source":
                play(False)
                st["mode"] = "source"
                st["src_path"] = msg[1]
                if st["prof"] is None:
                    st["prof"] = engine.make_profile(model.Project.new())
                if msg[1]:
                    src = mlt.Producer(st["prof"], msg[1])
                    st["src"] = src if src.is_valid() else None
                    st["src_audio"] = None
                else:
                    st["src"] = None
                render(msg[2])
            elif cmd == "play":
                st["speed"] = msg[2] if len(msg) > 2 else 1.0
                if msg[1] and st["playing"]:
                    stop_audio()
                    st["t0"], st["p0"] = time.monotonic(), st["pos"]
                    start_audio()
                    conn.send(("state", True, st["speed"]))
                else:
                    play(msg[1])
            try:
                has = conn.poll(0)
            except (EOFError, OSError):
                return
        if st["playing"]:
            target = st["p0"] + int((time.monotonic() - st["t0"]) * st["fps"] * st["speed"])
            prod = producer()
            end = st["length"] if st["mode"] == "timeline" else (prod.get_length() if prod is not None else 1)
            if target >= end or target < 0:
                render(max(0, min(target, end - 1)))
                play(False)
                conn.send(("end",))
            elif target != st["pos"]:
                render(target)
            else:
                time.sleep(0.003)


# ---- Gegenstück in der Oberfläche -------------------------------------------------------------

class Preview(QObject):
    frame = Signal(QImage, int, str)          # Bild, Position, Modus (timeline | source)
    stateChanged = Signal(bool, float)
    ended = Signal()

    def __init__(self, max_w=1920, max_h=1080):
        super().__init__()
        self.slot_bytes = max_w * max_h * 4
        self.shm = shared_memory.SharedMemory(create=True, size=self.slot_bytes * SLOTS)
        ctx = mp.get_context("spawn")
        self.conn, child = ctx.Pipe()
        self.proc = ctx.Process(target=_worker, args=(child, self.shm.name, self.slot_bytes), daemon=True)
        self.proc.start()
        child.close()
        self.playing = False
        self.speed = 1.0
        self.notifier = QSocketNotifier(self.conn.fileno(), QSocketNotifier.Type.Read, self)
        self.notifier.activated.connect(self._read)

    def send(self, *msg):
        try:
            self.conn.send(msg)
        except (BrokenPipeError, OSError):
            pass

    def load(self, project, proxies=True):
        self.send("load", project.to_dict(), proxies)

    def set_size(self, w, h):
        w, h = max(16, min(int(w), 1920)) & ~1, max(16, min(int(h), 1080)) & ~1
        self.send("size", w, h)

    def seek(self, pos, mode="timeline"):
        self.send("seek", int(pos), mode)

    def show_source(self, path, pos=0):
        self.send("source", path, int(pos))

    def play(self, on=True, speed=1.0):
        self.send("play", bool(on), float(speed))

    def _read(self):
        try:
            while self.conn.poll():
                msg = self.conn.recv()
                if msg[0] == "frame":
                    _, slot, w, h, pos, mode = msg
                    off = slot * self.slot_bytes
                    img = QImage(bytes(self.shm.buf[off:off + w * h * 4]), w, h, QImage.Format.Format_RGBA8888)
                    self.frame.emit(img.copy(), pos, mode)
                elif msg[0] == "state":
                    self.playing, self.speed = msg[1], msg[2]
                    self.stateChanged.emit(self.playing, self.speed)
                elif msg[0] == "end":
                    self.ended.emit()
        except (EOFError, OSError):
            self.notifier.setEnabled(False)

    def close(self):
        self.send("quit")
        self.proc.join(1.5)
        if self.proc.is_alive():
            self.proc.terminate()
        try:
            self.shm.close()
            self.shm.unlink()
        except OSError:
            pass
