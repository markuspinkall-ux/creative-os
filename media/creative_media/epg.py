"""EPG für IPTV: Was läuft gerade (und danach) auf einem Sender?

Zwei Quellen:
  * Öffentlich-rechtliche Sender (Das Erste, ZDF, die Dritten …): die freie Zapp-Schnittstelle
    von MediathekView (dieselbe wie in Gibeon TV) – ohne Einrichtung.
  * Alle anderen: ein XMLTV-Programmführer, den die M3U-Liste selbst angibt (url-tvg/x-tvg-url
    im #EXTM3U-Kopf) oder den man im Player einträgt. Sender werden über tvg-id oder den Namen
    zugeordnet. Komprimierte Dateien (.gz) gehen auch.

Alles läuft im Hintergrund; das Ergebnis wird zwischengespeichert (Zapp 5 Minuten, XMLTV 6 Stunden).
"""

import gzip
import io
import json
import re
import time
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

ZAPP_API = "https://api.zapp.mediathekview.de/v1"
UA = {"User-Agent": "GibeonPlayer/0.3"}
MAX_XMLTV = 200 * 1024 * 1024

# Zapp-Kennung → Namen, unter denen der Sender in M3U-Listen auftaucht (vereinfacht, siehe norm()).
# Die Kennungen sind dieselben wie in gibeon-tv/app/src/main/assets/channels.json.
ZAPP_ALIASES = {
    "das_erste": ["daserste", "ard", "erste"],
    "zdf": ["zdf"],
    "arte": ["arte"],
    "dreisat": ["3sat", "dreisat"],
    "phoenix": ["phoenix"],
    "kika": ["kika", "kikavonardundzdf"],
    "zdf_neo": ["zdfneo"],
    "zdf_info": ["zdfinfo"],
    "one": ["one", "ardone"],
    "tagesschau24": ["tagesschau24"],
    "ard_alpha": ["ardalpha", "bralpha"],
    "br_nord": ["brnord", "br", "bayerischerrundfunk"],
    "br_sued": ["brsud", "brsued"],
    "hr": ["hr", "hessischerrundfunk"],
    "mdr_sachsen": ["mdrsachsen", "mdr"],
    "mdr_sachsen_anhalt": ["mdrsachsenanhalt"],
    "mdr_thueringen": ["mdrthuringen", "mdrthueringen"],
    "ndr_hh": ["ndrhamburg", "ndr", "ndrhh"],
    "ndr_mv": ["ndrmecklenburgvorpommern", "ndrmv"],
    "ndr_nds": ["ndrniedersachsen", "ndrnds"],
    "ndr_sh": ["ndrschleswigholstein", "ndrsh"],
    "rbb_berlin": ["rbbberlin", "rbb"],
    "rbb_brandenburg": ["rbbbrandenburg"],
    "rb": ["radiobremen", "rb", "bremen"],
    "sr": ["sr", "saarlandischerrundfunk", "srsaarland"],
    "swr_bw": ["swrbw", "swrbadenwurttemberg", "swr"],
    "swr_rp": ["swrrp", "swrrheinlandpfalz"],
    "wdr": ["wdr", "wdrkoln"],
    "parlamentsfernsehen_1": ["bundestag1", "parlamentsfernsehen1", "bundestag", "parlamentsfernsehen"],
    "parlamentsfernsehen_2": ["bundestag2", "parlamentsfernsehen2"],
}
_DROP = {"hd", "fhd", "uhd", "sd", "4k", "fernsehen", "tv", "de", "live", "germany", "deutschland"}
_ALIAS_TO_ZAPP = {alias: zid for zid, names in ZAPP_ALIASES.items() for alias in names}


def norm(name):
    """„Das Erste HD“, „DasErste.de“, „BR Fernsehen Süd“ → daserste, daserste, brsud"""
    text = unicodedata.normalize("NFKD", (name or "").replace("ß", "ss")).encode("ascii", "ignore").decode()
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)            # DasErste → Das Erste
    words = [w for w in re.split(r"[^a-z0-9]+", text.casefold()) if w and w not in _DROP]
    return "".join(words)


def zapp_id(name, tvg_id=""):
    """Zapp-Kennung eines Senders aus Name oder tvg-id – sonst ""."""
    for candidate in (name, tvg_id):
        key = norm(candidate)
        if key in _ALIAS_TO_ZAPP:
            return _ALIAS_TO_ZAPP[key]
    return ""


def _parse_time(text):
    """ISO-Zeit (Zapp) oder XMLTV-Zeit „20261128201500 +0100“ → Sekunden seit 1970."""
    text = (text or "").strip()
    if not text:
        return 0
    m = re.match(r"(\d{14})\s*([+-]\d{4})?", text)
    try:
        if m:
            dt = datetime.strptime(m.group(1), "%Y%m%d%H%M%S")
            off = m.group(2) or "+0000"
            sign = 1 if off[0] == "+" else -1
            minutes = sign * (int(off[1:3]) * 60 + int(off[3:5]))
            return int(dt.replace(tzinfo=timezone.utc).timestamp()) - minutes * 60
        return int(datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp())
    except ValueError:
        return 0


def show(title, subtitle="", start=0, end=0):
    return {"title": title.strip(), "subtitle": (subtitle or "").strip(), "start": int(start), "end": int(end)}


def parse_zapp(data):
    """Antwort von /shows/<sender> → Liste von Sendungen (jetzt zuerst)."""
    try:
        shows = json.loads(data)["shows"]
    except (ValueError, KeyError, TypeError):
        return []
    out = []
    for s in shows if isinstance(shows, list) else []:
        if isinstance(s, dict) and s.get("title"):
            sub = s.get("subtitle")
            out.append(show(s["title"], "" if sub in (None, "null") else str(sub),
                            _parse_time(s.get("startTime")), _parse_time(s.get("endTime"))))
    return out


def parse_xmltv(stream, wanted, now=None, horizon=6 * 3600):
    """XMLTV lesen, nur Sender aus „wanted“ (Menge von Kennungen/Namen, vereinfacht mit norm()).

    Gibt {Kennung: [Sendungen ab jetzt]} und {Kennung: norm(Anzeigename)} zurück. Arbeitet
    stückweise (iterparse), damit auch große Programmführer wenig Speicher brauchen."""
    now = now or time.time()
    programmes, names = {}, {}
    for _event, el in ET.iterparse(stream, events=("end",)):
        if el.tag == "channel":
            cid = el.get("id", "")
            for dn in el.findall("display-name"):
                if dn.text:
                    names.setdefault(cid, set()).add(norm(dn.text))
            names.setdefault(cid, set()).add(norm(cid))
            el.clear()
        elif el.tag == "programme":
            cid = el.get("channel", "")
            start, stop = _parse_time(el.get("start")), _parse_time(el.get("stop"))
            if stop > now and start < now + horizon:
                title = el.findtext("title") or ""
                if title:
                    programmes.setdefault(cid, []).append(show(title, el.findtext("sub-title") or "", start, stop))
            el.clear()
    result = {}
    for cid, items in programmes.items():
        keys = names.get(cid, {norm(cid)})
        if wanted is None or keys & wanted:
            result[cid] = sorted(items, key=lambda s: s["start"])
    return result, {cid: keys for cid, keys in names.items() if cid in result}


def open_xmltv(url):
    """XMLTV-Datei (auch .gz) aus dem Netz oder vom Rechner als lesbarer Strom."""
    if url.startswith(("/", "file://")):
        path = url[7:] if url.startswith("file://") else url
        with open(path, "rb") as fh:
            raw = fh.read(MAX_XMLTV)
    else:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read(MAX_XMLTV)
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return io.BytesIO(raw)


def fetch_zapp(zid):
    req = urllib.request.Request(f"{ZAPP_API}/shows/{zid}", headers=UA)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return parse_zapp(resp.read(512 * 1024))


def current(shows, now=None):
    """(läuft jetzt, danach) aus einer Liste von Sendungen."""
    now = now or time.time()
    timed = [s for s in shows if s["end"]]
    if not timed:                                   # Zapp ohne Zeiten: erster Eintrag läuft gerade
        return (shows[0] if shows else None), (shows[1] if len(shows) > 1 else None)
    running = [s for s in timed if s["start"] <= now < s["end"]]
    upcoming = [s for s in timed if s["start"] >= now]
    nxt = upcoming[0] if upcoming else None
    return (running[0] if running else None), nxt


def label(s):
    if not s:
        return ""
    return s["title"] + (f" – {s['subtitle']}" if s["subtitle"] else "")


def clock(ts):
    return time.strftime("%H:%M", time.localtime(ts)) if ts else ""
