"""Studio Broadcaster: Handy als Kamera – HTTPS-Server im Heimnetz, Schlüssel, JPEG und H.264 per WebSocket."""
import base64
import http.client
import os
import socket
import ssl
import struct
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "studio"))


def _frei():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from gibeon_studio import handy
    bilder, videos = [], []
    srv = handy.HandyServer(auf_bild=lambda e, d: bilder.append((e, d)), port=_frei(),
                            auf_video=lambda e, d, i: videos.append((e, d, i)))
    if not srv.starte():
        pytest.skip(srv.fehler)
    srv.melde_an("q7", "geheim123")
    yield srv, bilder, videos
    srv.stoppe()


def _verbindung(srv):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return http.client.HTTPSConnection("127.0.0.1", srv.port, context=ctx, timeout=5)


def test_seite_nur_mit_schluessel(server):
    srv, _b, _v = server
    c = _verbindung(srv)
    c.request("GET", "/?e=q7&k=falsch")
    r = c.getresponse()
    assert r.status == 403 and "abgelaufen" in r.read().decode()
    c.request("GET", "/?e=q7&k=geheim123")
    r = c.getresponse()
    text = r.read().decode()
    assert r.status == 200 and "Kamera starten" in text and "VideoEncoder" in text
    adr = srv.adresse("q7")
    assert f":{srv.port}/?e=q7&k=geheim123" in adr
    # Fingerabdruck des Zertifikats: damit vertraut die App Gibeon OS genau diesem Studio
    from gibeon_studio import handy as _h
    f = _h.fingerabdruck()
    assert len(f) == 64 and adr.endswith("&f=" + f)
    assert srv.adresse("unbekannt") == ""


def test_jpeg_bild(server):
    srv, bilder, _v = server
    c = _verbindung(srv)
    jpeg = b"\xff\xd8\xff\xe0" + b"x" * 100
    c.request("POST", "/bild?e=q7&k=falsch", body=jpeg)
    assert c.getresponse().status == 403
    c.getresponse = c.getresponse  # noqa: B018 (Verbindung weiter benutzen)
    c = _verbindung(srv)
    c.request("POST", "/bild?e=q7&k=geheim123", body=b"kein jpeg")
    assert c.getresponse().status == 415
    c = _verbindung(srv)
    c.request("POST", "/bild?e=q7&k=geheim123", body=jpeg)
    assert c.getresponse().status == 200
    assert bilder == [("q7", jpeg)]
    assert srv.status("q7")["verbunden"]


def test_h264_per_websocket(server):
    srv, _b, videos = server
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    s = ctx.wrap_socket(socket.create_connection(("127.0.0.1", srv.port), timeout=5))
    key = base64.b64encode(os.urandom(16)).decode()
    s.sendall((f"GET /ws?e=q7&k=geheim123 HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    antwort = s.recv(1024).decode()
    assert antwort.startswith("HTTP/1.1 101")

    def schicke(op, daten):
        maske = os.urandom(4)
        n = len(daten)
        kopf = bytes([0x80 | op]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n))
        s.sendall(kopf + maske + bytes(b ^ maske[i % 4] for i, b in enumerate(daten)))

    schicke(0x1, b'{"neu": "a1", "breite": 1920, "hoehe": 1080}')
    nal = b"\x00\x00\x00\x01\x67" + b"\x42" * 300
    schicke(0x2, nal)
    for _ in range(50):
        if videos:
            break
        time.sleep(0.05)
    assert videos and videos[0][0] == "q7" and videos[0][1] == nal and videos[0][2]["breite"] == 1920
    schicke(0x8, b"")
    s.close()


def test_qr_code():
    from gibeon_studio import handy
    svg = handy.qr_svg("https://192.168.1.20:8766/?e=q1&k=abc")
    assert svg.startswith("<svg") and "<path" in svg


def test_ebene_in_studio():
    be = (ROOT / "studio/gibeon_studio/backend.py").read_text(encoding="utf-8")
    assert '"handy": tr("Handy-Kamera")' in be and 'if kind == "handy":' in be
    assert '"kamera": {"screen", "capture", "camera", "handy"}' in be       # bleibt in der Aufnahme „Spiel und Kamera“
    qml = (ROOT / "studio/gibeon_studio/qml/Main.qml").read_text(encoding="utf-8")
    assert 'studio.addSource("handy")' in qml and "handyQr" in qml


def test_handybild_fuellt_die_ebene_ohne_verzerrung():
    from gibeon_studio import handy as h
    # Querformat-Bild in eine Hochformat-Ebene: links und rechts abschneiden, mittig
    assert h.fuellend(1920, 1080, 1080, 1920) == (656, 0, 608, 1080)
    # Hochformat-Bild in eine Querformat-Ebene: oben und unten abschneiden
    x, y, b, hh = h.fuellend(1080, 1920, 1920, 1080)
    assert (x, b) == (0, 1080) and abs(b / hh - 16 / 9) < 0.01 and y == (1920 - hh) // 2
    assert h.fuellend(1280, 720, 1920, 1080) == (0, 0, 1280, 720)
    assert h.hochkant(720, 1280) is True and h.hochkant(1280, 720) is False and h.hochkant(0, 5) is None
    src = (ROOT / "studio/gibeon_studio/handy.py").read_text(encoding="utf-8")
    assert "aspectratiocrop aspect-ratio=" in src
    seite = (ROOT / "studio/gibeon_studio/handy.html").read_text(encoding="utf-8")
    assert "gedreht = true" in seite and "return gedreht;" in seite


def test_vorschau_ohne_lila_rahmen():
    q = (ROOT / "studio/gibeon_studio/qml/Main.qml").read_text(encoding="utf-8")
    assert "border.color: box.sel ? Theme.accent" not in q


def test_handy_app_bild_wird_gedreht():
    from gibeon_studio import handy as h
    assert h.hochkant(1920, 1080, 90) is True and h.hochkant(1920, 1080, 0) is False and h.hochkant(1920, 1080, 180) is False
    assert h.Dekoder.DREHEN[90] == "clockwise" and h.Dekoder.DREHEN[270] == "counterclockwise"
