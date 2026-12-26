"""Handy als Kamera (Studio Broadcaster): das Handy öffnet eine Seite im Heimnetz, filmt mit seiner
Kamera und schickt die Bilder an Studio – dort ist es eine ganz normale Ebene (verschieben, skalieren,
abrunden, Grünschlüssel …) und landet so auch in Aufnahme und Stream.

Ablauf
  * Studio startet einen kleinen HTTPS-Server im Heimnetz (Port 8766). HTTPS ist Pflicht: Handy-Browser
    geben die Kamera nur „sicheren“ Seiten. Das Zertifikat erzeugt Studio selbst (einmalig) – das Handy
    fragt deshalb beim ersten Mal nach („Verbindung ist nicht privat“ › Erweitert › Weiter).
  * Jede Handy-Ebene hat einen eigenen geheimen Schlüssel im Link/QR-Code; ohne ihn nimmt der Server
    nichts an.
  * Bild: Das Handy kodiert die Kamera selbst als H.264 (WebCodecs, über die Grafik des Handys – bis
    1080p mit 30 Bildern, rund 4–10 Mbit/s) und schickt es über eine WebSocket-Verbindung. Studio dekodiert
    es und füllt die Ebene damit (mittig zugeschnitten, nie verzerrt, keine schwarzen Balken). Dreht man
    das Handy, startet es die Übertragung im neuen Format neu und die Ebene stellt sich auf Hoch-/Querformat um. Das Mischpult gibt in fester Bildrate aus und hält bei
    einem WLAN-Aussetzer das letzte Bild – Stream und Aufnahme ruckeln nicht.
  * Ältere Handy-Browser ohne WebCodecs schicken stattdessen JPEG-Bilder (HTTP POST).
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import base64
import hashlib
import json
import os
import secrets
import struct
import socket
import ssl
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PORT = int(os.environ.get("GIBEON_HANDY_PORT", "8766"))
MAX_BILD = 4 * 1024 * 1024            # 4 MB je Bild reichen auch für 1080p
HERE = Path(__file__).resolve().parent


def konfig_ordner():
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    p = Path(base) / "gibeon-studio"
    p.mkdir(parents=True, exist_ok=True)
    return p


def heimnetz_adresse():
    """IP dieses PCs im Heimnetz (die, über die er ins Internet gehen würde)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))          # Testnetz – es wird nichts gesendet
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def zertifikat():
    """(cert, key) – selbst erzeugt, 10 Jahre gültig, liegt im Studio-Einstellungsordner."""
    d = konfig_ordner()
    cert, key = d / "handy-zertifikat.pem", d / "handy-schluessel.pem"
    if not (cert.is_file() and key.is_file()):
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "3650",
                        "-subj", "/CN=Gibeon Studio", "-keyout", str(key), "-out", str(cert)],
                       check=True, capture_output=True, timeout=60)
        os.chmod(key, 0o600)
    return str(cert), str(key)


def fingerabdruck():
    """SHA-256 des Zertifikats – steht im QR-Code, damit die App Gibeon OS genau diesem Studio vertraut."""
    try:
        import ssl as _ssl
        der = _ssl.PEM_cert_to_DER_cert(Path(zertifikat()[0]).read_text(encoding="ascii"))
        return hashlib.sha256(der).hexdigest()
    except (OSError, ValueError, subprocess.SubprocessError):
        return ""


def qr_svg(text, farbe="#1e2233"):
    """QR-Code als SVG-Text (für die Anzeige in Studio)."""
    from .qrcodegen import QrCode
    qr = QrCode.encode_text(text, QrCode.Ecc.MEDIUM)
    n, rand = qr.get_size(), 3
    teile = [f"M{x + rand},{y + rand}h1v1h-1z" for y in range(n) for x in range(n) if qr.get_module(x, y)]
    g = n + 2 * rand
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {g} {g}" shape-rendering="crispEdges">'
            f'<rect width="100%" height="100%" fill="#ffffff"/><path d="{" ".join(teile)}" fill="{farbe}"/></svg>')


class Verbindung:
    """Zustand einer Handy-Ebene: letztes Bild und wann es kam."""

    def __init__(self, schluessel):
        self.schluessel = schluessel
        self.bild = None                 # JPEG-Bytes
        self.zeit = 0.0
        self.bilder = 0
        self.geraet = ""

    @property
    def verbunden(self):
        return time.monotonic() - self.zeit < 2.5


WS_GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def ws_lies(datei):
    """Eine WebSocket-Nachricht lesen: (opcode, daten) oder None, wenn die Verbindung zu ist."""
    teile, art = [], None
    while True:
        kopf = datei.read(2)
        if len(kopf) < 2:
            return None
        b1, b2 = kopf
        fin, op = b1 & 0x80, b1 & 0x0F
        laenge = b2 & 0x7F
        if laenge == 126:
            laenge = struct.unpack(">H", datei.read(2))[0]
        elif laenge == 127:
            laenge = struct.unpack(">Q", datei.read(8))[0]
        if laenge > MAX_BILD:
            return None
        maske = datei.read(4) if b2 & 0x80 else b""
        daten = bytearray(datei.read(laenge))
        if len(daten) < laenge:
            return None
        if maske:
            for i in range(laenge):
                daten[i] ^= maske[i & 3]
        if op >= 0x8:                      # Steuerung (Schließen, Ping) – nie zerstückelt
            return op, bytes(daten)
        if op:
            art = op
        teile.append(bytes(daten))
        if fin:
            return art or 0x2, b"".join(teile)


def ws_schreibe(datei, op, daten=b""):
    kopf = bytes([0x80 | op])
    n = len(daten)
    kopf += bytes([n]) if n < 126 else (bytes([126]) + struct.pack(">H", n) if n < 65536 else bytes([127]) + struct.pack(">Q", n))
    datei.write(kopf + daten)
    datei.flush()


class HandyServer:
    """HTTPS-Server im Heimnetz. auf_bild(ebenen_id, jpeg) und auf_video(ebenen_id, h264, info) laufen
    im Server-Faden der jeweiligen Verbindung."""

    def __init__(self, auf_bild=None, port=PORT, auf_video=None):
        self.port = port
        self.auf_bild = auf_bild
        self.auf_video = auf_video
        self.ebenen = {}                 # Ebenen-ID → Verbindung
        self.httpd = None
        self.fehler = ""
        self._lock = threading.Lock()

    # ---- Ebenen ------------------------------------------------------------------------------
    def melde_an(self, ebene, schluessel):
        with self._lock:
            v = self.ebenen.get(ebene)
            if not v or v.schluessel != schluessel:
                self.ebenen[ebene] = Verbindung(schluessel)

    def entferne(self, ebene):
        with self._lock:
            self.ebenen.pop(ebene, None)

    def status(self, ebene):
        v = self.ebenen.get(ebene)
        return {"verbunden": bool(v and v.verbunden), "bilder": v.bilder if v else 0, "geraet": v.geraet if v else ""}

    def adresse(self, ebene):
        v = self.ebenen.get(ebene)
        if not v:
            return ""
        f = fingerabdruck()
        return f"https://{heimnetz_adresse()}:{self.port}/?e={ebene}&k={v.schluessel}" + (f"&f={f}" if f else "")

    # ---- Server -------------------------------------------------------------------------------
    def starte(self):
        if self.httpd:
            return True
        try:
            cert, key = zertifikat()
            server = self

            class Handler(BaseHTTPRequestHandler):
                protocol_version = "HTTP/1.1"

                def log_message(self, *_a):
                    pass

                def _antwort(self, code, typ, daten, extra=None):
                    self.send_response(code)
                    self.send_header("Content-Type", typ)
                    self.send_header("Content-Length", str(len(daten)))
                    self.send_header("Cache-Control", "no-store")
                    for k, v in (extra or {}).items():
                        self.send_header(k, v)
                    self.end_headers()
                    self.wfile.write(daten)

                def _pruefe(self):
                    q = parse_qs(urlparse(self.path).query)
                    ebene, schluessel = (q.get("e") or [""])[0], (q.get("k") or [""])[0]
                    v = server.ebenen.get(ebene)
                    if not v or not secrets.compare_digest(v.schluessel, schluessel):
                        return None, None
                    return ebene, v

                def _websocket(self, ebene, v):
                    """H.264 vom Handy: erst eine Textnachricht mit Größe, dann Pakete (Annex B)."""
                    schluessel = (self.headers.get("Sec-WebSocket-Key") or "").encode()
                    antwort = base64.b64encode(hashlib.sha1(schluessel + WS_GUID).digest()).decode()
                    self.send_response(101)
                    self.send_header("Upgrade", "websocket")
                    self.send_header("Connection", "Upgrade")
                    self.send_header("Sec-WebSocket-Accept", antwort)
                    self.end_headers()
                    self.wfile.flush()
                    info = {}
                    v.geraet = (self.headers.get("User-Agent") or "")[:120]
                    while True:
                        m = ws_lies(self.rfile)
                        if m is None:
                            break
                        op, daten = m
                        if op == 0x8:
                            try:
                                ws_schreibe(self.wfile, 0x8)
                            except OSError:
                                pass
                            break
                        if op == 0x9:
                            ws_schreibe(self.wfile, 0xA, daten)
                            continue
                        if op == 0x1:
                            try:
                                info = json.loads(daten.decode("utf-8"))
                            except ValueError:
                                info = {}
                            continue
                        if op == 0x2 and daten:
                            v.zeit = time.monotonic()
                            v.bilder += 1
                            if server.auf_video:
                                try:
                                    server.auf_video(ebene, daten, info)
                                except Exception:  # noqa: BLE001
                                    pass
                    self.close_connection = True

                def do_GET(self):
                    pfad = urlparse(self.path).path
                    if pfad == "/ws":
                        ebene, v = self._pruefe()
                        if not ebene or (self.headers.get("Upgrade") or "").lower() != "websocket":
                            self._antwort(403, "text/plain; charset=utf-8", b"nein")
                            return
                        self._websocket(ebene, v)
                        return
                    if pfad != "/":
                        self._antwort(404, "text/plain; charset=utf-8", b"Nicht gefunden")
                        return
                    ebene, _v = self._pruefe()
                    if not ebene:
                        self._antwort(403, "text/html; charset=utf-8", SEITE_UNGUELTIG.encode())
                        return
                    self._antwort(200, "text/html; charset=utf-8", seite().encode())

                def do_POST(self):
                    if urlparse(self.path).path != "/bild":
                        self._antwort(404, "text/plain; charset=utf-8", b"Nicht gefunden")
                        return
                    ebene, v = self._pruefe()
                    laenge = int(self.headers.get("Content-Length") or 0)
                    if not ebene or laenge <= 0 or laenge > MAX_BILD:
                        if laenge > 0 and laenge <= MAX_BILD:
                            self.rfile.read(laenge)
                        self._antwort(403, "text/plain; charset=utf-8", b"nein")
                        return
                    daten = self.rfile.read(laenge)
                    if not daten.startswith(b"\xff\xd8"):          # nur JPEG
                        self._antwort(415, "text/plain; charset=utf-8", b"nur JPEG")
                        return
                    v.bild, v.zeit = daten, time.monotonic()
                    v.bilder += 1
                    v.geraet = (self.headers.get("User-Agent") or "")[:120]
                    if server.auf_bild:
                        try:
                            server.auf_bild(ebene, daten)
                        except Exception:  # noqa: BLE001 – ein kaputtes Bild hält den Server nicht an
                            pass
                    self._antwort(200, "text/plain; charset=utf-8", b"ok")

            class Server(ThreadingHTTPServer):
                daemon_threads = True

                def handle_error(self, request, client_address):
                    pass            # abgebrochene Verbindungen (Handy gesperrt, WLAN weg) sind normal

            httpd = Server(("0.0.0.0", self.port), Handler)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert, key)
            # Handschlag erst im Faden der Verbindung – ein hängendes Handy blockiert so keine anderen
            httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True, do_handshake_on_connect=False)
            self.httpd = httpd
            threading.Thread(target=httpd.serve_forever, daemon=True, name="handy-kamera").start()
            self.fehler = ""
            return True
        except (OSError, subprocess.SubprocessError, ssl.SSLError) as e:
            self.fehler = tr("Handy-Kamera: Server startet nicht ({v0})", v0=e)
            self.httpd = None
            return False

    def stoppe(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
            self.httpd = None


SEITE_UNGUELTIG = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<body style="font:17px system-ui;margin:32px;color:#1e2233">Dieser Link ist abgelaufen. Bitte den QR-Code in Studio neu scannen.</body>"""


def hochkant(breite, hoehe, drehung=0):
    """Hält das Handy hochkant? (None, wenn die Größe unbekannt ist). drehung: so viel Grad muss das Bild
    noch im Uhrzeigersinn gedreht werden (App Gibeon OS) – bei 90/270 sind Breite und Höhe vertauscht."""
    try:
        b, h = int(breite), int(hoehe)
        if int(drehung or 0) % 180 == 90:
            b, h = h, b
    except (TypeError, ValueError):
        return None
    return None if b <= 0 or h <= 0 else h > b


def fuellend(qb, qh, zb, zh):
    """Ausschnitt (x, y, b, h) der Quelle, der die Ziel-Ebene unverzerrt füllt – mittig zugeschnitten."""
    if qb * zh > qh * zb:                    # Quelle breiter als Ziel: links und rechts abschneiden
        b = max(1, round(qh * zb / zh))
        return (qb - b) // 2, 0, b, qh
    h = max(1, round(qb * zh / zb))
    return 0, (qh - h) // 2, qb, h


def seite():
    return (HERE / "handy.html").read_text(encoding="utf-8")


class Dekoder:
    """H.264 vom Handy → gleichmäßige Bildrate in Ebenengröße (BGRA) → Mischpult.

    appsrc (Annex B) ! h264parse ! Dekodierer ! videoconvert ! aspectratiocrop ! videoscale ! appsink.
    Bildfüllend: aspectratiocrop schneidet mittig auf das Seitenverhältnis der Ebene zu, dann wird nur noch
    gleichmäßig skaliert – nichts wird verzerrt, es gibt keine schwarzen Balken.
    Gleichmäßig wird das Bild im Mischpult: es gibt in der festen Bildrate der Leinwand aus und hält bei
    einem WLAN-Aussetzer einfach das letzte Bild – Stream und Aufnahme laufen ohne Ruckler weiter."""

    DREHEN = {90: "clockwise", 180: "rotate-180", 270: "counterclockwise"}

    def __init__(self, ziel_appsrc, b, h, fps, codec="avc1", quelle=(1920, 1080), drehung=0):
        from . import gst
        self.gst = gst
        self.ziel = ziel_appsrc
        self.groesse = (b, h, fps)
        if str(codec).startswith("vp8"):
            if not gst.has("vp8dec"):
                raise RuntimeError(tr("Kein VP8-Dekodierer vorhanden"))
            qb, qh = int(quelle[0]) // 2 * 2 or 1920, int(quelle[1]) // 2 * 2 or 1080
            kopf = (f"caps=video/x-vp8,width={qb},height={qh},framerate=0/1 ! vp8dec threads=4")
        else:
            dek = next((d for d in ("vah264dec", "nvh264dec", "avdec_h264", "openh264dec") if gst.has(d)), None)
            if not dek:
                raise RuntimeError(tr("Kein H.264-Dekodierer vorhanden"))
            if dek == "avdec_h264":
                dek = "avdec_h264 max-threads=0"
            kopf = f"caps=video/x-h264,stream-format=byte-stream,alignment=au ! h264parse ! {dek}"
        raw = f"video/x-raw,format=BGRA,width={b},height={h},pixel-aspect-ratio=1/1"
        from math import gcd
        t = gcd(b, h) or 1
        fuellen = f"aspectratiocrop aspect-ratio={b // t}/{h // t} ! " if gst.has("aspectratiocrop") else ""
        # Die App Gibeon OS schickt das Kamerabild so, wie der Sensor es liefert, und sagt, wie es gedreht ist
        try:
            drehung = int(drehung) % 360
        except (TypeError, ValueError):
            drehung = 0
        if drehung in self.DREHEN:
            fuellen = f"videoflip method={self.DREHEN[drehung]} ! " + fuellen
        self.pipe = gst.launch(
            "appsrc name=rein is-live=true do-timestamp=true format=time block=false max-bytes=8000000 "
            f"{kopf} ! videoconvert n-threads=0 ! {fuellen}videoscale n-threads=0 add-borders={'false' if fuellen else 'true'} "
            f"! {raw} ! appsink name=raus max-buffers=2 drop=true sync=false emit-signals=true")
        self.rein = gst.bin_by_name(self.pipe, b"rein")
        self.raus = gst.bin_by_name(self.pipe, b"raus")
        self._h = gst.connect_new_sample(self.raus, self._bild)
        gst.set_state(self.pipe, gst.STATE_PLAYING)

    def _bild(self, sink):
        self.gst.relay_sample(sink, self.ziel)
        return self.gst.FLOW_OK

    def schiebe(self, daten):
        return self.gst.push_bytes(self.rein, daten)

    def schliesse(self):
        if self.pipe:
            self.gst.set_state(self.pipe, self.gst.STATE_NULL)
            self.pipe = None
