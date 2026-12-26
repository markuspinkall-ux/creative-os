"""Gibeon Remote: Kopplung, Signaturen, PC-Dienst, Weck-Signal im Server und Einbindung ins System."""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "remote"))
sys.path.insert(0, str(ROOT / "server-os" / "center"))

from gibeon_remote import kern  # noqa: E402


@pytest.fixture()
def zuhause(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


def koepfe(g, methode, pfad, inhalt=b"", zeit=None):
    zeit = int(time.time()) if zeit is None else zeit
    return {kern.KOPF_GERAET: g["id"], kern.KOPF_ZEIT: str(zeit),
            kern.KOPF_SIGNATUR: kern.signatur(g["geheimnis"], zeit, methode, pfad, inhalt)}


def test_kopplungscode_und_qr(zuhause):
    g = kern.neues_geraet()
    text = kern.kopplungs_text(g, name="Gaming-PC", adressen=["192.168.4.35"], mac="aa:bb:cc:dd:ee:ff")
    d = kern.lies_kopplungs_text(text)
    assert d == {"v": 1, "typ": "pc", "name": "Gaming-PC", "id": g["id"], "geheimnis": g["geheimnis"],
                 "adressen": ["192.168.4.35"], "port": 47110, "mac": "aa:bb:cc:dd:ee:ff"}
    assert kern.qr_svg(text).startswith("<svg")
    assert (zuhause / "gibeon-remote" / "geraete.json").stat().st_mode & 0o077 == 0, "Schlüssel nur für den Besitzer lesbar"


def test_pruefer_signatur_zeit_wiederholung(zuhause):
    g = kern.neues_geraet()
    p = kern.Pruefer(kern.geheimnis_von)
    k = koepfe(g, "POST", "/aktion", b'{"was":"sperren"}')
    assert p.pruefe(k, "POST", "/aktion", b'{"was":"sperren"}') == g["id"]
    assert p.pruefe(k, "POST", "/aktion", b'{"was":"sperren"}') is None, "doppelt gesendet"
    k2 = koepfe(g, "POST", "/aktion", b'{"was":"sperren"}')
    assert p.pruefe(k2, "POST", "/aktion", b'{"was":"herunterfahren"}') is None, "Inhalt verändert"
    alt = koepfe(g, "GET", "/status", zeit=int(time.time()) - 600)
    assert p.pruefe(alt, "GET", "/status") is None, "zu alt"
    fremd = dict(koepfe(g, "GET", "/status"))
    fremd[kern.KOPF_GERAET] = "unbekannt"
    assert p.pruefe(fremd, "GET", "/status") is None
    kern.entferne_geraet(g["id"])
    assert p.pruefe(koepfe(g, "GET", "/status"), "GET", "/status") is None, "entferntes Handy"


def test_dienst_ueber_http(zuhause, monkeypatch):
    from gibeon_remote import __main__ as dienst
    ausgefuehrt = []
    monkeypatch.setattr(kern, "fuehre_aus", lambda was: ausgefuehrt.append(was))
    g = kern.neues_geraet()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), dienst.Dienst)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    basis = f"http://127.0.0.1:{httpd.server_address[1]}"

    def frage(methode, pfad, daten=None, mit=True):
        roh = json.dumps(daten).encode() if daten is not None else b""
        req = urllib.request.Request(basis + pfad, data=roh if methode == "POST" else None, method=methode)
        if mit:
            for k, v in koepfe(g, methode, pfad, roh).items():
                req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    try:
        assert frage("GET", "/hallo", mit=False)[0] == 200
        assert frage("GET", "/status", mit=False)[0] == 401
        s, d = frage("GET", "/status")
        assert s == 200 and d["an"] is True and d["typ"] == "gibeon-remote"
        s, d = frage("POST", "/hallo", {"handy": "Pixel 9"})
        assert s == 200
        assert kern.lade_geraete()[0]["name"] == "Pixel 9" and kern.lade_geraete()[0]["zuletzt"] > 0
        assert frage("POST", "/aktion", {"was": "rm -rf /"})[0] == 400
        assert frage("POST", "/aktion", {"was": "sperren"}) == (200, {"ok": True, "was": "sperren"})
        time.sleep(0.2)
        assert ausgefuehrt == ["sperren"]
    finally:
        httpd.shutdown()


def test_befehle_fest_hinterlegt():
    gestartet = []
    kern.fuehre_aus("herunterfahren", starte=lambda b, **k: gestartet.append(b))
    kern.fuehre_aus("lauter", starte=lambda b, **k: gestartet.append(b))
    assert gestartet[0] == ["systemctl", "poweroff"] and gestartet[1][0] == "wpctl"
    with pytest.raises(ValueError):
        kern.fuehre_aus("bash")


# ---- Server --------------------------------------------------------------------------------------------

@pytest.fixture()
def server_remote(tmp_path, monkeypatch):
    from gibeon_center import remote
    monkeypatch.setattr(remote, "DATEI", str(tmp_path / "remote.json"))
    return remote


def test_server_kopplung_und_wecken(server_remote):
    r = server_remote
    k = r.kopplung("https://creaos.duckdns.org")
    d = kern.lies_kopplungs_text(k["text"])
    assert d["typ"] == "server" and d["url"] == "https://creaos.duckdns.org/gibeon-remote"
    assert k["svg"].startswith("<svg")
    with pytest.raises(Exception):
        r.kopplung("javascript:alert(1)")

    g = {"id": d["id"], "geheimnis": d["geheimnis"]}
    inhalt = json.dumps({"mac": "AA:BB:CC:DD:EE:FF"}).encode()
    gesendet = []
    orig = r.wecken
    r.wecken = lambda mac: orig(mac, senden=lambda p, z, port: gesendet.append((p, z, port)))
    try:
        status, daten = r.bearbeite("POST", "/gibeon-remote/wecken", koepfe(g, "POST", "/gibeon-remote/wecken", inhalt), inhalt)
    finally:
        r.wecken = orig
    assert status == 200 and daten["ok"]
    paket = gesendet[0][0]
    assert paket[:6] == b"\xff" * 6 and paket[6:12] == bytes.fromhex("aabbccddeeff") and len(paket) == 102
    assert ("255.255.255.255" in {z for _, z, _ in gesendet})

    # ohne gültige Signatur nichts
    status, _ = r.bearbeite("POST", "/gibeon-remote/wecken", {}, inhalt)
    assert status == 401
    # neuer Schlüssel: alter gilt nicht mehr
    r.schluessel(neu=True)
    status, _ = r.bearbeite("POST", "/gibeon-remote/wecken", koepfe(g, "POST", "/gibeon-remote/wecken", inhalt), inhalt)
    assert status == 401


def test_server_reicht_nur_ins_heimnetz_weiter(server_remote):
    r = server_remote
    for schlecht in ("8.8.8.8", "127.0.0.1", "169.254.1.1", "::1", "example.org"):
        with pytest.raises(Exception):
            r.weiter(schlecht, 47110, "GET", "/status", {}, "")
    with pytest.raises(Exception):
        r.weiter("192.168.4.35", 22, "GET", "/status", {}, "")
    with pytest.raises(Exception):
        r.weiter("192.168.4.35", 47110, "GET", "/../etc/passwd", {}, "")


def test_caddy_reicht_gibeon_remote_durch():
    from gibeon_center import sites
    block = sites.caddy_block({"name": "x", "adresse": "creaos.duckdns.org", "https": True, "art": "statisch"})
    assert "reverse_proxy /gibeon-remote/* 127.0.0.1:8770" in block
    assert "reverse_proxy /gibeon-remote/* 127.0.0.1:8770" in (ROOT / "server-os/system/Caddyfile").read_text()


# ---- Einbindung ----------------------------------------------------------------------------------------

def test_einbindung():
    cf = (ROOT / "image/Containerfile").read_text(encoding="utf-8")
    assert "/usr/lib/gibeon-remote/gibeon_remote" in cf and "gibeon-remote.service" in cf
    assert "50-gibeon-wake-on-lan.conf" in cf
    nm = (ROOT / "remote/system/50-gibeon-wake-on-lan.conf").read_text()
    assert "match-device=type:ethernet" in nm and "ethernet.wake-on-lan=64" in nm
    unit = (ROOT / "remote/system/gibeon-remote.service").read_text()
    assert "ConditionPathExists=%h/.config/gibeon-remote/geraete.json" in unit
    main = (ROOT / "settings/creative_settings/qml/Main.qml").read_text(encoding="utf-8")
    assert '"RemotePage.qml"' in main
    app = (ROOT / "gibeon-remote/app/src/main/java/de/gibeonos/remote/Verbindung.kt").read_text()
    assert '"X-Gibeon-Remote-Signatur"' in app and "HmacSHA256" in app
    assert (ROOT / "gibeon-remote/app/gibeon-remote.keystore").exists()


def test_app_signatur_gleich_wie_pc():
    """Die Signatur der App (Kotlin) folgt genau kern.signatur – hier nachgebaut wie in Verbindung.kt."""
    import hashlib
    import hmac as h
    zeit, methode, pfad, inhalt = 1798300000, "post", "/aktion", b'{"was":"sperren"}'
    app_seitig = h.new(b"geheim", f"{zeit}\n{methode.upper()}\n{pfad}\n".encode() + inhalt, hashlib.sha256).hexdigest()
    assert app_seitig == kern.signatur("geheim", zeit, methode, pfad, inhalt)


def test_server_liefert_die_app_selbst_aus(server_remote, tmp_path, monkeypatch):
    r = server_remote
    monkeypatch.setattr(r, "APK_IM_IMAGE", str(tmp_path / "gibt-es-nicht.apk"))
    monkeypatch.setattr(r, "STATE", str(tmp_path))
    apk = b"PK\x03\x04" + b"x" * 200_000

    class Antwort:
        def __init__(self, roh): self.roh = roh
        def read(self, n): return self.roh[:n]
        def __enter__(self): return self
        def __exit__(self, *a): return False

    holen = []
    pfad = r.apk_datei(holen=lambda url, timeout: holen.append(url) or Antwort(apk))
    assert holen == [r.APK_QUELLE] and open(pfad, "rb").read() == apk
    # frische Kopie: kein zweites Mal holen; eine Fehlerseite ersetzt die gute Kopie nie
    assert r.apk_datei(holen=lambda url, timeout: holen.append(url) or Antwort(b"<html>")) == pfad and len(holen) == 1
    d = r.app_download("https://creaos.duckdns.org/")
    assert d["url"] == "https://creaos.duckdns.org/gibeon-remote/GibeonRemote.apk" and d["svg"].startswith("<svg")
    with pytest.raises(Exception):
        r.app_download("javascript:alert(1)")


def test_server_route_und_image():
    s = (ROOT / "server-os/center/gibeon_center/server.py").read_text(encoding="utf-8")
    assert 'if url.path == remote.APK_PFAD and methode == "GET":' in s
    assert s.index("remote.APK_PFAD") < s.index('url.path.startswith("/gibeon-remote/")'), "APK ohne Signatur, vor dem Rest"
    assert '"application/vnd.android.package-archive"' in s and '@route("POST", "/api/remote/app")' in s
    assert "/usr/share/gibeon-center/GibeonRemote.apk" in (ROOT / "server-os/Containerfile").read_text(encoding="utf-8")
    assert '"/api/remote/app"' in (ROOT / "server-os/center/web/app.js").read_text(encoding="utf-8")


def test_alter_rechnername_wird_gibeon_os(monkeypatch):
    for alt in ("creative-os", "CREATIVE-OS", "localhost.localdomain"):
        monkeypatch.setattr(kern, "_rechnername", lambda a=alt: a)
        assert kern.rechnername() == "Gibeon OS"
    monkeypatch.setattr(kern, "_rechnername", lambda: "Wohnzimmer-PC")
    assert kern.rechnername() == "Wohnzimmer-PC"
    k = (ROOT / "gibeon-remote/app/src/main/java/de/gibeonos/remote/MainActivity.kt").read_text(encoding="utf-8")
    assert "gravity = Gravity.CENTER; maxLines = 1 },\n            LinearLayout.LayoutParams(-2, -2))" in k
def test_entsperren_nur_wenn_erlaubt(tmp_path, monkeypatch):
    monkeypatch.setattr(kern, "ordner", lambda: tmp_path)
    gestartet = []
    starte = lambda b, **k: gestartet.append(b)   # noqa: E731
    assert "entsperren" not in kern.aktionen()
    with pytest.raises(PermissionError):
        kern.fuehre_aus("entsperren", starte=starte, sitzung=lambda: "3")
    kern.setze_entsperren(True)
    assert "entsperren" in kern.aktionen()
    assert kern.fuehre_aus("entsperren", starte=starte, sitzung=lambda: "3") == ["loginctl", "unlock-session", "3"]
    assert kern.fuehre_aus("sperren", starte=starte, sitzung=lambda: "3") == ["loginctl", "lock-session", "3"]
    kern.setze_entsperren(False)
    assert not kern.entsperren_erlaubt()


def test_server_reicht_entsperren_nie_weiter(server_remote):
    import base64
    inhalt = base64.b64encode(json.dumps({"was": "entsperren"}).encode()).decode()
    with pytest.raises(Exception) as e:
        server_remote.weiter("192.168.1.20", 47110, "POST", "/aktion", {}, inhalt)
    assert "Heimnetz" in str(e.value.meldung if hasattr(e.value, "meldung") else e.value)


def test_app_update_und_entsperren_eingebaut():
    app = ROOT / "gibeon-remote/app/src/main"
    m = (app / "AndroidManifest.xml").read_text(encoding="utf-8")
    assert "REQUEST_INSTALL_PACKAGES" in m and "USE_BIOMETRIC" in m and "FileProvider" in m
    k = (app / "java/de/gibeonos/remote/MainActivity.kt").read_text(encoding="utf-8")
    assert "BiometricPrompt" in k and "Netz.direkt(pc, \"POST\", \"/aktion\", daten)" in k
    block = k[k.index("private fun entsperrenSenden"):k.index("// ---------------------------------------------------------------- Update")]
    assert "ueberServer" not in block, "Entsperren nie über den Server"
    a = (app / "java/de/gibeonos/remote/Aktualisierung.kt").read_text(encoding="utf-8")
    assert 'NUR_VON = "https://markuspinkall-ux.github.io/creative-os/"' in a
    assert "version.json" in (ROOT / ".github/workflows/gibeon-remote.yml").read_text(encoding="utf-8")


def test_app_heisst_gibeon_os_und_hat_kamera():
    app = ROOT / "gibeon-remote/app/src/main"
    assert '<string name="app_name">Gibeon OS</string>' in (app / "res/values/strings.xml").read_text(encoding="utf-8")
    k = (app / "java/de/gibeonos/remote/Kamera.kt").read_text(encoding="utf-8")
    assert "MessageDigest.getInstance(\"SHA-256\")" in k and "erwartet.isEmpty() || f != erwartet" in k, "nur das Studio-Zertifikat aus dem QR-Code"
    assert '.put("drehung", drehung)' in k and "BUFFER_FLAG_CODEC_CONFIG" in k
    m = (app / "java/de/gibeonos/remote/MainActivity.kt").read_text(encoding="utf-8")
    assert "private fun leisteUnten()" in m and "l.fingerabdruck.length != 64" in m
