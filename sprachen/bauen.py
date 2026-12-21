#!/usr/bin/env python3
"""Mehrsprachige Webseite bauen: aus den deutschen Seiten entstehen /en/, /fr/, /es/, /it/.

  python3 sprachen/bauen.py --texte    deutsche Texte nach sprachen/de.json schreiben
  python3 sprachen/bauen.py            Seiten aller Sprachen bauen (meldet unübersetzte Texte)

sprachen/<code>.json ist eine Liste in derselben Reihenfolge wie de.json – Eintrag n ist die
Übersetzung von Text n. Fehlt eine Übersetzung, bleibt dort der deutsche Text stehen.
Impressum und Datenschutz bleiben deutsch (rechtlich maßgeblich); übersetzt wird die Startseite.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "sprachen"
PAGES = ["index.html", "neuerungen.html"]
LANGS = {"de": "Deutsch", "en": "English", "fr": "Français", "es": "Español", "it": "Italiano"}
HTML_LANG = {"de": "de", "en": "en", "fr": "fr", "es": "es", "it": "it"}
LETTERS = re.compile(r"[A-Za-zÄÖÜäöüß]{2}")
BLOCK = re.compile(r"(<script\b.*?</script>|<style\b.*?</style>)", re.S | re.I)
TEXT = re.compile(r">([^<>]+)<")
ATTR = re.compile(r'\b(alt|title|aria-label|placeholder|data-tip)="([^"]*)"')
META = re.compile(r'(<meta\s+(?:name="description"|property="og:(?:title|description)")\s+content=")([^"]*)(")')


def norm(text):
    return " ".join(text.split())


def segments(html):
    out = []
    for part in BLOCK.split(html):
        if BLOCK.fullmatch(part or ""):
            continue
        for m in META.finditer(part):
            out.append(norm(m.group(2)))
        for m in TEXT.finditer(part):
            if LETTERS.search(m.group(1)):
                out.append(norm(m.group(1)))
        for m in ATTR.finditer(part):
            if LETTERS.search(m.group(2)):
                out.append(norm(m.group(2)))
    return out


def all_texts():
    seen = []
    for page in PAGES:
        for t in segments((ROOT / page).read_text(encoding="utf-8")):
            if t not in seen:
                seen.append(t)
    return seen


def translate(html, table, code):
    def tr(text):
        key = norm(text)
        if not key or not LETTERS.search(key):
            return text
        new = table.get(key)
        if not new:
            return text
        lead = text[:len(text) - len(text.lstrip())]
        tail = text[len(text.rstrip()):]
        return lead + new + tail

    def fix_paths(part):
        # Seiten liegen eine Ebene tiefer: relative Adressen nach oben zeigen lassen
        # übersetzte Seiten (und die Startseite „./“) gibt es auch im Sprachordner – die bleiben dort
        part = re.sub(r'\b(src|href|data-hell|data-dunkel|poster)="(?!#|https?:|mailto:|data:|/|\.\./)([^"]+)"',
                      lambda m: m.group(0) if m.group(2).split("#")[0] in PAGES + ["./"]
                      else f'{m.group(1)}="../{m.group(2)}"', part)
        return re.sub(r'url\("(?!https?:|data:|/|\.\./)([^"]+)"\)', r'url("../\1")', part)

    out = []
    for part in BLOCK.split(html):
        if BLOCK.fullmatch(part or ""):
            if part.lower().startswith("<style"):
                out.append(fix_paths(part))
            else:  # <script src="…">: nur das öffnende Tag anpassen, nie den Code
                tag, rest = part.split(">", 1)
                out.append(fix_paths(tag) + ">" + rest)
            continue
        part = META.sub(lambda m: m.group(1) + tr(m.group(2)) + m.group(3), part)
        part = TEXT.sub(lambda m: ">" + tr(m.group(1)) + "<", part)
        part = ATTR.sub(lambda m: f'{m.group(1)}="{tr(m.group(2))}"', part)
        out.append(fix_paths(part))
    html = "".join(out)
    return html.replace('<html lang="de"', f'<html lang="{HTML_LANG[code]}"', 1)


def switcher(code, depth):
    """Sprachwahl in der Navigation + Weiterleitung nach Browsersprache (nur deutsche Startseite)."""
    up = "../" if depth else ""
    links = "".join(
        f'<a href="{up}{"" if c == "de" else c + "/"}index.html" hreflang="{c}" data-lang="{c}"'
        f'{" aria-current=\"true\"" if c == code else ""}>{name}</a>' for c, name in LANGS.items())
    return (
        '<div class="lang-switch"><button type="button" aria-haspopup="true" aria-label="Sprache / Language">'
        f'<svg class="i" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.5 3 14.5 0 18'
        f'M12 3c-3 3.5-3 14.5 0 18"/></svg>{code.upper()}</button><div class="lang-menu">{links}</div></div>'
    )


STYLE = """
<style>
.lang-switch{position:relative;flex:none}
.lang-switch>button{display:flex;align-items:center;gap:6px;background:var(--hover);color:var(--text);border:0;border-radius:10px;padding:7px 10px;font:inherit;font-size:13px;font-weight:700;cursor:pointer}
.lang-menu{display:none;position:absolute;right:0;top:calc(100% + 6px);background:var(--raised);border:1px solid var(--line);border-radius:12px;padding:6px;min-width:150px;box-shadow:0 12px 30px rgba(0,0,0,.35);z-index:60}
.lang-switch:hover .lang-menu,.lang-switch:focus-within .lang-menu{display:block}
.lang-menu a{display:block;padding:8px 10px;border-radius:8px;text-decoration:none;font-size:14px}
.lang-menu a:hover,.lang-menu a[aria-current]{background:var(--hover)}
.lang-menu a[aria-current]{color:var(--accent);font-weight:700}
</style>
"""

SCRIPT = """
<script>
/* Sprache: Auswahl merken; auf der deutschen Startseite beim ersten Besuch nach Browsersprache weiterleiten */
(function(){
  var here=document.documentElement.lang||"de", langs=["de","en","fr","es","it"];
  document.querySelectorAll(".lang-menu a").forEach(function(a){a.addEventListener("click",function(){
    try{localStorage.setItem("gibeon-sprache",a.getAttribute("data-lang"));}catch(e){}
    a.href=a.getAttribute("href")+location.hash;});});
  if(here!=="de")return;
  var want=null;try{want=localStorage.getItem("gibeon-sprache");}catch(e){}
  if(!want){var nav=(navigator.languages||[navigator.language||"de"]);
    for(var i=0;i<nav.length&&!want;i++){var l=String(nav[i]).slice(0,2).toLowerCase();if(langs.indexOf(l)>=0)want=l;}}
  var seite=location.pathname.split("/").pop()||"index.html";
  if(want&&want!=="de"&&langs.indexOf(want)>0)location.replace(want+"/"+seite+location.hash);
})();
</script>
"""


def with_switcher(html, code, depth):
    alternates = "".join(
        f'<link rel="alternate" hreflang="{c}" href="https://markuspinkall-ux.github.io/creative-os/'
        f'{"" if c == "de" else c + "/"}">' for c in LANGS)
    html = re.sub(r"<!-- sprachen -->.*?<!-- /sprachen -->\n?", "", html, flags=re.S)
    html = html.replace("</head>", f"<!-- sprachen -->{alternates}{STYLE}<!-- /sprachen -->\n</head>", 1)
    html = re.sub(r'(<nav class="links">.*?</nav>)', lambda m: m.group(1) + f"<!-- sprachen -->{switcher(code, depth)}<!-- /sprachen -->",
                  html, count=1, flags=re.S)
    return html.replace("</body>", f"<!-- sprachen -->{SCRIPT}<!-- /sprachen -->\n</body>", 1)


def main():
    if "--texte" in sys.argv:
        (HERE / "de.json").write_text(json.dumps(all_texts(), ensure_ascii=False, indent=0), encoding="utf-8")
        print(len(all_texts()), "Texte nach sprachen/de.json")
        return 0
    de = json.loads((HERE / "de.json").read_text(encoding="utf-8"))
    missing_total = 0
    for page in PAGES:
        src = (ROOT / page).read_text(encoding="utf-8")
        clean = re.sub(r"<!-- sprachen -->.*?<!-- /sprachen -->\n?", "", src, flags=re.S)
        (ROOT / page).write_text(with_switcher(clean, "de", 0), encoding="utf-8")
        current = set(segments(clean))
        for code in LANGS:
            if code == "de":
                continue
            items = json.loads((HERE / f"{code}.json").read_text(encoding="utf-8"))
            table = {d: t for d, t in zip(de, items) if t}
            missing = [t for t in current if t not in table]
            missing_total += len(missing)
            for t in missing[:5]:
                print(f"  {code}: unübersetzt: {t[:70]}")
            target = ROOT / code / page
            target.parent.mkdir(exist_ok=True)
            target.write_text(with_switcher(translate(clean, table, code), code, 1), encoding="utf-8")
            print(f"{code}/{page}: {len(current) - len(missing)}/{len(current)} Texte übersetzt")
    return 1 if missing_total and "--streng" in sys.argv else 0


if __name__ == "__main__":
    sys.exit(main())
