"""Player › IPTV: M3U-Listen einlesen, Senderlisten verwalten, Dateien übernehmen.

Läuft ohne Internet; ohne PySide6 wird ein Platzhalter für Qt eingesetzt,
damit die reine Logik trotzdem geprüft wird:
    python3 -m unittest tests/test_player_iptv.py
"""

import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "media"))

_STUBBED = False
try:
    import PySide6.QtCore  # noqa: F401
except ImportError:
    _STUBBED = True  # nur die Logik testen – Qt-Klassen als Platzhalter
    core = types.ModuleType("PySide6.QtCore")

    class _Qt:
        class ItemDataRole:
            UserRole = 256
            DisplayRole = 0

    core.Property = lambda *a, **k: None
    core.QAbstractListModel = object
    core.QObject = object
    core.QTimer = object
    core.QByteArray = bytes
    core.QModelIndex = object
    core.Qt = _Qt
    core.Signal = lambda *a, **k: None
    core.Slot = lambda *a, **k: (lambda f: f)
    pyside = types.ModuleType("PySide6")
    pyside.QtCore = core
    sys.modules["PySide6"] = pyside
    sys.modules["PySide6.QtCore"] = core

from creative_media import iptv  # noqa: E402

if _STUBBED:  # Platzhalter wieder entfernen, damit andere Tests sauber „PySide6 fehlt“ erkennen
    for _name in ("PySide6", "PySide6.QtCore"):
        sys.modules.pop(_name, None)

EXTENDED = """#EXTM3U
#EXTINF:-1 tvg-name="Das Erste HD" tvg-logo="https://x/ard.png" group-title="Öffentlich-rechtlich",Das Erste HD
https://example.org/ard/master.m3u8
#EXTINF:-1 group-title="Sport",Sport 1
#EXTVLCOPT:http-user-agent=VLC
http://example.org/sport1.m3u8
#EXTINF:-1,Kaputter Eintrag
keine-adresse
"""


class ParseTest(unittest.TestCase):
    def test_extended(self):
        ch = iptv.parse_m3u(EXTENDED)
        self.assertEqual([c["name"] for c in ch], ["Das Erste HD", "Sport 1"])
        self.assertEqual(ch[0]["group"], "Öffentlich-rechtlich")
        self.assertEqual(ch[0]["logo"], "https://x/ard.png")
        self.assertEqual(ch[1]["url"], "http://example.org/sport1.m3u8")
        self.assertEqual([c["number"] for c in ch], [1, 2])

    def test_plain_list_and_extgrp(self):
        text = "﻿https://a.example/live/kanal1.m3u8\n#EXTGRP:Regional\nrtsp://b.example/stream\n"
        ch = iptv.parse_m3u(text)
        self.assertEqual(len(ch), 2)
        self.assertEqual(ch[0]["name"], "kanal1")
        self.assertEqual(ch[1]["group"], "Regional")

    def test_decode_latin1_and_bom(self):
        self.assertEqual(iptv.decode("Würzburg".encode("cp1252")), "Würzburg")
        self.assertEqual(iptv.decode(b"\xef\xbb\xbf#EXTM3U"), "#EXTM3U")

    def test_local_path(self):
        self.assertEqual(iptv.local_path("file:///home/a/Meine%20Liste.m3u"), Path("/home/a/Meine Liste.m3u"))
        self.assertEqual(iptv.local_path("/tmp/x.m3u"), Path("/tmp/x.m3u"))
        self.assertIsNone(iptv.local_path("https://example.org/x.m3u"))
        self.assertTrue(iptv.is_m3u_file("/a/B.M3U8"))
        self.assertFalse(iptv.is_m3u_file("/a/b.mp3"))


class ListsTest(unittest.TestCase):
    def test_migration_from_single_source(self):
        lists = iptv.normalize_lists([], "https://example.org/eigene.m3u", "https://default/de.m3u")
        self.assertEqual([i["source"] for i in lists], ["https://default/de.m3u", "https://example.org/eigene.m3u"])
        self.assertEqual(lists[1]["name"], "eigene")

    def test_cleans_duplicates_and_junk(self):
        stored = [{"name": "A", "source": "https://a/x.m3u"}, {"source": "https://a/x.m3u"}, "unsinn", {"name": "leer"}]
        lists = iptv.normalize_lists(stored, "https://a/x.m3u", "https://default/de.m3u")
        self.assertEqual(lists, [{"name": "A", "source": "https://a/x.m3u"}])


class CopyTest(unittest.TestCase):
    def test_copy_keeps_file_and_avoids_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "Meine Sender.m3u"
            src.write_text(EXTENDED, encoding="utf-8")
            lib = Path(tmp) / "lib"
            first = iptv.copy_into_library(src, lib)
            self.assertEqual(first.read_text(encoding="utf-8"), EXTENDED)
            self.assertEqual(iptv.copy_into_library(src, lib), first)          # gleiche Datei → kein Duplikat
            src.write_text(EXTENDED + "#EXTINF:-1,Neu\nhttp://n/1\n", encoding="utf-8")
            second = iptv.copy_into_library(src, lib)
            self.assertNotEqual(second, first)                                  # andere Datei, gleicher Name
            self.assertEqual(second.name, "Meine Sender (2).m3u")
            src.unlink()
            self.assertTrue(first.exists() and second.exists())                 # Original weg, Kopie bleibt

    def test_cache_per_source(self):
        os.environ.setdefault("XDG_CACHE_HOME", tempfile.gettempdir())
        self.assertNotEqual(iptv.cache_file("https://a/1.m3u"), iptv.cache_file("https://a/2.m3u"))



class GemeinsameSenderliste(unittest.TestCase):
    A = [{"name": "Das Erste HD", "group": "ÖR", "logo": "", "url": "https://a/ard.m3u8"},
         {"name": "ZDF", "group": "ÖR", "logo": "", "url": "https://a/zdf.m3u8"}]
    B = [{"name": "das erste hd", "group": "", "logo": "", "url": "https://b/ard2.m3u8"},   # gleicher Name
         {"name": "ZDF neo", "group": "", "logo": "", "url": "https://a/zdf.m3u8/"},       # gleiche Adresse
         {"name": "Arte", "group": "Kultur", "logo": "", "url": "https://b/arte.m3u8"}]

    def test_zusammengefuehrt_ohne_duplikate(self):
        out = iptv.merge_playlist([self.A, self.B])
        self.assertEqual([c["name"] for c in out], ["Das Erste HD", "ZDF", "Arte"])
        self.assertEqual([c["number"] for c in out], [1, 2, 3])
        self.assertEqual(out[0]["url"], "https://a/ard.m3u8")           # erste Liste gewinnt

    def test_reihenfolge_und_geloeschte(self):
        keys = [c["key"] for c in iptv.merge_playlist([self.A, self.B])]
        order = iptv.moved(keys, iptv.channel_key("Arte"), 1)
        out = iptv.merge_playlist([self.A, self.B], order, [iptv.channel_key("ZDF")])
        self.assertEqual([c["name"] for c in out], ["Arte", "Das Erste HD"])
        self.assertEqual(out[0]["number"], 1)
        # neue Sender einer später geladenen Liste kommen hinten dazu
        neu = [{"name": "3sat", "group": "", "logo": "", "url": "https://c/3sat.m3u8"}]
        out = iptv.merge_playlist([self.A, self.B, neu], order, [])
        self.assertEqual([c["name"] for c in out], ["Arte", "Das Erste HD", "ZDF", "3sat"])

    def test_kryptische_listennamen(self):
        self.assertEqual(iptv.display_name("9c9e49a998f1195028f829a640d3ae9", 2), "Liste 2")
        self.assertEqual(iptv.display_name("Deutsche Sender (Standard)", 1), "Deutsche Sender (Standard)")

    def test_verschieben_grenzen(self):
        self.assertEqual(iptv.moved(["a", "b", "c"], "a", 99), ["b", "c", "a"])
        self.assertEqual(iptv.moved(["a", "b", "c"], "c", 0), ["c", "a", "b"])
        self.assertEqual(iptv.moved(["a", "b"], "x", 1), ["a", "b"])



class Programmfuehrer(unittest.TestCase):
    def test_zapp_zuordnung(self):
        from creative_media import epg
        self.assertEqual(epg.zapp_id("Das Erste HD"), "das_erste")
        self.assertEqual(epg.zapp_id("Irgendwas", "DasErste.de"), "das_erste")
        self.assertEqual(epg.zapp_id("ZDFneo HD"), "zdf_neo")
        self.assertEqual(epg.zapp_id("BR Fernsehen Süd HD"), "br_sued")
        self.assertEqual(epg.zapp_id("WDR HD Köln"), "wdr")
        self.assertEqual(epg.zapp_id("3sat"), "dreisat")
        self.assertEqual(epg.zapp_id("ARD-alpha"), "ard_alpha")
        self.assertEqual(epg.zapp_id("DF1 HD"), "")

    def test_zapp_ids_wie_in_gibeon_tv(self):
        import json
        from creative_media import epg
        ids = {c["id"] for c in json.loads((Path(__file__).resolve().parents[1] / "gibeon-tv" / "app" / "src" / "main"
                                            / "assets" / "channels.json").read_text(encoding="utf-8"))}
        self.assertEqual(set(epg.ZAPP_ALIASES), ids)

    def test_zapp_antwort_und_jetzt(self):
        from creative_media import epg
        data = b'{"shows":[{"title":"Tagesschau","subtitle":null,"startTime":"2026-11-28T19:00:00Z",'\
               b'"endTime":"2026-11-28T19:15:00Z"},{"title":"Wetter","subtitle":"","startTime":"2026-11-28T19:15:00Z",'\
               b'"endTime":"2026-11-28T19:20:00Z"}]}'
        shows = epg.parse_zapp(data)
        now, nxt = epg.current(shows, now=epg._parse_time("2026-11-28T19:05:00Z"))
        self.assertEqual(now["title"], "Tagesschau")
        self.assertEqual(nxt["title"], "Wetter")
        self.assertEqual(epg.label(now), "Tagesschau")

    def test_xmltv(self):
        import io
        from creative_media import epg
        xml = b"""<?xml version="1.0"?><tv>
          <channel id="DF1.de"><display-name>DF1 HD</display-name></channel>
          <channel id="X.de"><display-name>Unwichtig</display-name></channel>
          <programme start="20261128200000 +0100" stop="20261128210000 +0100" channel="DF1.de"><title>Film</title><sub-title>Teil 1</sub-title></programme>
          <programme start="20261128210000 +0100" stop="20261128220000 +0100" channel="DF1.de"><title>Doku</title></programme>
          <programme start="20261128200000 +0100" stop="20261128210000 +0100" channel="X.de"><title>Nein</title></programme>
        </tv>"""
        now = epg._parse_time("20261128203000 +0100")
        progs, _names = epg.parse_xmltv(io.BytesIO(xml), {epg.norm("DF1 HD")}, now=now)
        self.assertEqual(list(progs), ["DF1.de"])
        cur, nxt = epg.current(progs["DF1.de"], now=now)
        self.assertEqual(epg.label(cur), "Film – Teil 1")
        self.assertEqual(nxt["title"], "Doku")

    def test_epg_adresse_aus_m3u_kopf(self):
        self.assertEqual(iptv.epg_urls('#EXTM3U url-tvg="https://a/epg.xml.gz,https://b/e.xml"\n'),
                         ["https://a/epg.xml.gz", "https://b/e.xml"])
        self.assertEqual(iptv.epg_urls("#EXTM3U\n"), [])
        self.assertEqual(iptv.parse_m3u(EXTENDED)[0]["tvg"], "")


class GibeonTvApk(unittest.TestCase):
    def test_liste_und_signierte_apk(self):
        try:
            from cryptography import x509
        except ImportError:
            self.skipTest("cryptography fehlt")
        import datetime
        import struct
        import zipfile
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives.serialization import pkcs12
        from cryptography.x509.oid import NameOID
        from creative_media import tvapk
        chans = iptv.merge_playlist([[{"name": "Das Erste HD", "group": "ÖR", "logo": "", "url": "https://a/ard.m3u8",
                                       "tvg": "DasErste.de"},
                                      {"name": "DF1", "group": "Sport", "logo": "", "url": "https://a/df1.m3u8", "tvg": ""}]])
        text = tvapk.playlist_for_tv(chans)
        self.assertIn('zapp-id="das_erste"', text)
        self.assertIn('gibeon-key="daserstehd"', text)
        self.assertLess(text.index("Das Erste HD"), text.index("DF1"))
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Test")])
            cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
                    .serial_number(1).not_valid_before(datetime.datetime(2020, 1, 1))
                    .not_valid_after(datetime.datetime(2050, 1, 1)).sign(key, hashes.SHA256()))
            (d / tvapk.KEYSTORE_NAME).write_bytes(pkcs12.serialize_key_and_certificates(
                b"t", key, cert, None, serialization.BestAvailableEncryption(tvapk.KEYSTORE_PASSWORD)))
            with zipfile.ZipFile(d / tvapk.TEMPLATE_NAME, "w") as z:
                z.writestr("AndroidManifest.xml", b"m" * 900, compress_type=zipfile.ZIP_DEFLATED)
                z.writestr("resources.arsc", b"r" * 333, compress_type=zipfile.ZIP_STORED)
                z.writestr("META-INF/CERT.RSA", b"alt")
            out = tvapk.build(d / tvapk.TEMPLATE_NAME, text, d / "GibeonTV.apk")
            data = Path(out).read_bytes()
            z = zipfile.ZipFile(out)
            self.assertNotIn("META-INF/CERT.RSA", z.namelist())
            self.assertEqual(z.read(tvapk.PLAYLIST_ENTRY).decode(), text)
            info = z.getinfo("resources.arsc")
            nl, el = struct.unpack("<HH", data[info.header_offset + 26:info.header_offset + 30])
            self.assertEqual((info.header_offset + 30 + nl + el) % 4, 0)       # ausgerichtet
            eocd = data.rfind(b"PK\x05\x06")
            cd = struct.unpack("<I", data[eocd + 16:eocd + 20])[0]
            self.assertEqual(data[cd - 16:cd], tvapk.APK_SIG_BLOCK_MAGIC)
            size = struct.unpack("<Q", data[cd - 24:cd - 16])[0]
            start = cd - size - 8
            end = bytearray(data[eocd:])
            end[16:20] = struct.pack("<I", start)
            self.assertIn(tvapk._chunked_digest([data[:start], data[cd:eocd], bytes(end)]), data[start:cd])


if __name__ == "__main__":
    unittest.main()
