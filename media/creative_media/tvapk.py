"""Gibeon TV (Android / Fire TV) mit der eigenen IPTV-Senderliste erstellen.

Die fertige App liegt als Vorlage im System (von GitHub gebaut, /usr/share/gibeon-tv). Der Player
legt seine gemeinsame Senderliste als assets/playlist.m3u hinein, richtet die Datei wie zipalign aus
und signiert sie neu (APK-Signaturschema v2) – mit demselben Schlüssel wie die Vorlage, damit sich
die App über eine vorhandene Gibeon-TV- bzw. Orbit-TV-Installation aktualisieren lässt.

Ganz ohne Android-Werkzeuge: nur Python und „cryptography“.
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import hashlib
import os
import struct
import zipfile
from pathlib import Path

TEMPLATE_DIRS = ("/usr/share/gibeon-tv",)
TEMPLATE_NAME = tr("GibeonTV-Vorlage.apk")
KEYSTORE_NAME = "gibeon-tv.keystore"
KEYSTORE_PASSWORD = b"orbittv"        # steht ohnehin im öffentlichen Quelltext (gibeon-tv/app/build.gradle.kts)
PLAYLIST_ENTRY = "assets/playlist.m3u"
APK_SIG_BLOCK_MAGIC = b"APK Sig Block 42"
V2_BLOCK_ID = 0x7109871A
RSA_PKCS1_SHA256 = 0x0103
CHUNK = 1024 * 1024


def template_path():
    for d in [os.environ.get("GIBEON_TV_DIR", "")] + list(TEMPLATE_DIRS):
        if d and (Path(d) / TEMPLATE_NAME).is_file() and (Path(d) / KEYSTORE_NAME).is_file():
            return str(Path(d) / TEMPLATE_NAME)
    return ""


def default_target():
    return str(Path.home() / "GibeonTV.apk")


def _attr(text):
    return str(text or "").replace('"', "'").replace("\n", " ").strip()


def playlist_for_tv(channels):
    """Gemeinsame Senderliste des Players → M3U für Gibeon TV (Reihenfolge = Sendeplätze)."""
    from . import epg
    lines = ["#EXTM3U"]
    for ch in channels:
        zid = epg.zapp_id(ch["name"], ch.get("tvg", ""))
        lines.append(
            f'#EXTINF:-1 tvg-id="{_attr(ch.get("tvg"))}" tvg-logo="{_attr(ch.get("logo"))}" '
            f'group-title="{_attr(ch.get("group"))}" gibeon-key="{_attr(ch.get("key"))}" '
            f'zapp-id="{zid}",{_attr(ch["name"])}')
        lines.append(ch["url"].strip())
    return "\n".join(lines) + "\n"


# ---- ZIP neu schreiben (ausgerichtet wie zipalign -p 4) ---------------------------------------

def _raw_entries(zf, data):
    """(ZipInfo, rohe Daten) aller Einträge – komprimierte Daten bleiben unverändert."""
    for info in zf.infolist():
        off = info.header_offset
        name_len, extra_len = struct.unpack("<HH", data[off + 26:off + 30])
        start = off + 30 + name_len + extra_len
        yield info, data[start:start + info.compress_size]


def _is_signature_file(name):
    up = name.upper()
    return up.startswith("META-INF/") and (up.endswith((".SF", ".RSA", ".DSA", ".EC")) or up == "META-INF/MANIFEST.MF")


def rebuild_zip(apk_bytes, replace):
    """Neue ZIP-Datei: alte Signaturdateien raus, Einträge aus „replace“ (Name → Bytes) neu,
    unkomprimierte Daten auf 4 Byte (.so auf 4096) ausgerichtet. Gibt (Bytes, CD-Offset) zurück."""
    import io
    import zlib
    src = zipfile.ZipFile(io.BytesIO(apk_bytes))
    out = bytearray()
    central = bytearray()
    count = 0

    def add(name, method, crc, raw, size, dos_time, dos_date, ext_attr):
        nonlocal count
        name_b = name.encode("utf-8")
        flags = 0x0800 if any(ord(c) > 127 for c in name) else 0
        offset = len(out)
        extra = b""
        if method == zipfile.ZIP_STORED:
            align = 4096 if name.endswith(".so") else 4
            pad = (-(offset + 30 + len(name_b))) % align
            extra = b"\x00" * pad
        out.extend(struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, flags, method, dos_time, dos_date, crc,
                               len(raw), size, len(name_b), len(extra)))
        out.extend(name_b)
        out.extend(extra)
        out.extend(raw)
        central.extend(struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, 20, 20, flags, method, dos_time, dos_date,
                                   crc, len(raw), size, len(name_b), 0, 0, 0, 0, ext_attr, offset))
        central.extend(name_b)
        count += 1

    for info, raw in _raw_entries(src, apk_bytes):
        if _is_signature_file(info.filename) or info.filename in replace:
            continue
        dt = info.date_time
        dos_time = (dt[3] << 11) | (dt[4] << 5) | (dt[5] // 2)
        dos_date = ((dt[0] - 1980) << 9) | (dt[1] << 5) | dt[2]
        add(info.filename, info.compress_type, info.CRC, raw, info.file_size, dos_time, dos_date, info.external_attr)
    for name, content in replace.items():
        comp = zlib.compressobj(9, zlib.DEFLATED, -15)
        raw = comp.compress(content) + comp.flush()
        add(name, zipfile.ZIP_DEFLATED, zlib.crc32(content), raw, len(content), 0, (1 << 5) | 1, 0)
    cd_offset = len(out)
    out.extend(central)
    out.extend(struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, count, count, len(central), cd_offset, 0))
    return bytes(out), cd_offset


# ---- APK-Signaturschema v2 ------------------------------------------------------------------

def _lp(data):
    return struct.pack("<I", len(data)) + data


def _chunked_digest(sections):
    digests = []
    for section in sections:
        for i in range(0, len(section), CHUNK):
            chunk = section[i:i + CHUNK]
            digests.append(hashlib.sha256(b"\xa5" + struct.pack("<I", len(chunk)) + chunk).digest())
    return hashlib.sha256(b"\x5a" + struct.pack("<I", len(digests)) + b"".join(digests)).digest()


def load_key(keystore, password=KEYSTORE_PASSWORD):
    from cryptography.hazmat.primitives.serialization import pkcs12
    key, cert, _extra = pkcs12.load_key_and_certificates(Path(keystore).read_bytes(), password)
    return key, cert


def sign_v2(zip_bytes, cd_offset, key, cert):
    """APK Signing Block (v2) vor das zentrale Verzeichnis setzen."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    eocd = zip_bytes.rfind(struct.pack("<I", 0x06054B50))
    before, central, end = zip_bytes[:cd_offset], zip_bytes[cd_offset:eocd], zip_bytes[eocd:]
    digest = _chunked_digest([before, central, end])
    cert_der = cert.public_bytes(serialization.Encoding.DER)
    pub_der = key.public_key().public_bytes(serialization.Encoding.DER,
                                            serialization.PublicFormat.SubjectPublicKeyInfo)
    digests = _lp(_lp(struct.pack("<I", RSA_PKCS1_SHA256) + _lp(digest)))
    signed_data = digests + _lp(_lp(cert_der)) + _lp(b"")
    signature = key.sign(signed_data, padding.PKCS1v15(), hashes.SHA256())
    signer = _lp(signed_data) + _lp(_lp(struct.pack("<I", RSA_PKCS1_SHA256) + _lp(signature))) + _lp(pub_der)
    value = _lp(_lp(signer))
    pairs = struct.pack("<Q", len(value) + 4) + struct.pack("<I", V2_BLOCK_ID) + value
    size = len(pairs) + 8 + 16
    block = struct.pack("<Q", size) + pairs + struct.pack("<Q", size) + APK_SIG_BLOCK_MAGIC
    new_end = end[:16] + struct.pack("<I", cd_offset + len(block)) + end[20:]
    return before + block + central + new_end


def build(template, playlist_text, target, keystore=None):
    """Vorlage + Senderliste → signierte APK unter „target“. Gibt den Pfad zurück."""
    template = Path(template)
    keystore = Path(keystore) if keystore else template.with_name(KEYSTORE_NAME)
    key, cert = load_key(keystore)
    zip_bytes, cd_offset = rebuild_zip(template.read_bytes(), {PLAYLIST_ENTRY: playlist_text.encode("utf-8")})
    apk = sign_v2(zip_bytes, cd_offset, key, cert)
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_bytes(apk)
    tmp.replace(target)
    return str(target)


if __name__ == "__main__":      # für die CI: python3 -m creative_media.tvapk vorlage.apk keystore liste.m3u ziel.apk
    import sys
    print(build(sys.argv[1], Path(sys.argv[3]).read_text(encoding="utf-8"), sys.argv[4], sys.argv[2]))
