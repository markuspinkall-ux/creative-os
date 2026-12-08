"""GitHub für Qwen 4: lesen, Issues schreiben, Änderungen als Pull Request vorschlagen.

Qwen 4 bekommt die Funktionen unten als „Werkzeuge“ (OpenAI-Tool-Calling über llama.cpp).
Sicherheit:
- Zugriff nur auf die Repos, die in der Freigabeliste stehen (Standard: <konto>/qwen-test) –
  auch wenn der Token mehr dürfte.
- Alles, was etwas verändert (Issue, Kommentar, Datei), fragt vorher im Chat nach („Ja/Nein“).
- Dateien werden nie direkt in den Hauptzweig geschrieben: immer neuer Zweig „qwen/…“ plus Pull Request.
- Der Token liegt im Schlüsselbund des PCs (secret-tool), nicht in einer Datei.
"""
try:
    from gibeon_i18n import tr
except ImportError:
    def tr(text, **values):
        return text.format(**values) if values else text

import base64
import json
import re
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

API = "https://api.github.com"
AGENT = "GibeonOS-Qwen4/1.0"
MAX_TEXT = 7000          # so viel Text einer Datei/Liste bekommt das Modell (Kontext ist begrenzt)

# Fragen, bei denen Qwen 4 die GitHub-Werkzeuge bekommt
GITHUB_FRAGE = re.compile(r"\b(github|repo|repository|repositor\w*|issue\w*|pull.?request\w*|\bpr\b|branch|commit\w*|"
                          r"readme|datei\w*|qwen-test)\b", re.I)


# ---- Token im Schlüsselbund ------------------------------------------------------------------
def _keyring(action, value=None):
    args = ["secret-tool", action]
    if action == "store":
        args += ["--label=Qwen 4 – GitHub"]
    args += ["application", "gibeon-qwen", "service", "github"]
    try:
        r = subprocess.run(args, input=value, text=True, capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def token():
    return _keyring("lookup") or ""


def save_token(value):
    if _keyring("store", value.strip()) is None:
        raise RuntimeError(tr("Der Schlüsselbund dieses PCs ist nicht erreichbar."))


def forget_token():
    _keyring("clear")


# ---- REST -------------------------------------------------------------------------------------
class GitHubFehler(RuntimeError):
    pass


def api(method, path, body=None, tok=None):
    tok = tok if tok is not None else token()
    if not tok:
        raise GitHubFehler(tr("GitHub ist nicht verbunden."))
    req = Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                  headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json",
                           "X-GitHub-Api-Version": "2022-11-28", "User-Agent": AGENT,
                           "Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=30) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except HTTPError as exc:
        try:
            msg = json.loads(exc.read() or b"{}").get("message", "")
        except ValueError:
            msg = ""
        if exc.code == 401:
            raise GitHubFehler(tr("Der GitHub-Token ist ungültig oder abgelaufen.")) from None
        if exc.code in (403, 404):
            raise GitHubFehler(tr("Kein Zugriff ({code}): {msg}", code=exc.code, msg=msg or path)) from None
        raise GitHubFehler(f"GitHub {exc.code}: {msg}") from None
    except URLError as exc:
        raise GitHubFehler(tr("GitHub ist nicht erreichbar ({grund}).", grund=exc.reason)) from None


def whoami(tok=None):
    return api("GET", "/user", tok=tok).get("login", "")


def _kurz(text):
    text = str(text)
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT] + tr("\n… (gekürzt)")


# ---- Werkzeuge ---------------------------------------------------------------------------------
def _repo_param():
    return {"type": "string", "description": "Repository als besitzer/name, z. B. markuspinkall-ux/qwen-test"}


TOOLS = [
    {"name": "github_repos", "schreibt": False,
     "description": "Listet die Repositories, auf die Qwen 4 zugreifen darf.",
     "parameters": {"type": "object", "properties": {}, "required": []}},
    {"name": "github_dateien", "schreibt": False,
     "description": "Listet Dateien und Ordner in einem Ordner eines Repositories.",
     "parameters": {"type": "object", "properties": {"repo": _repo_param(),
                    "pfad": {"type": "string", "description": "Ordner, leer = oberste Ebene"}}, "required": ["repo"]}},
    {"name": "github_datei_lesen", "schreibt": False,
     "description": "Liest den Inhalt einer Datei aus einem Repository.",
     "parameters": {"type": "object", "properties": {"repo": _repo_param(),
                    "pfad": {"type": "string", "description": "Dateipfad, z. B. README.md"}}, "required": ["repo", "pfad"]}},
    {"name": "github_issues", "schreibt": False,
     "description": "Listet Issues oder Pull Requests eines Repositories.",
     "parameters": {"type": "object", "properties": {"repo": _repo_param(),
                    "art": {"type": "string", "enum": ["issues", "pulls"]},
                    "zustand": {"type": "string", "enum": ["open", "closed", "all"]}}, "required": ["repo"]}},
    {"name": "github_issue_lesen", "schreibt": False,
     "description": "Liest ein Issue oder einen Pull Request mit allen Kommentaren.",
     "parameters": {"type": "object", "properties": {"repo": _repo_param(),
                    "nummer": {"type": "integer"}}, "required": ["repo", "nummer"]}},
    {"name": "github_issue_anlegen", "schreibt": True,
     "description": "Legt ein neues Issue an. Der Nutzer bestätigt vorher.",
     "parameters": {"type": "object", "properties": {"repo": _repo_param(), "titel": {"type": "string"},
                    "text": {"type": "string"}}, "required": ["repo", "titel", "text"]}},
    {"name": "github_kommentieren", "schreibt": True,
     "description": "Schreibt einen Kommentar unter ein Issue oder einen Pull Request. Der Nutzer bestätigt vorher.",
     "parameters": {"type": "object", "properties": {"repo": _repo_param(), "nummer": {"type": "integer"},
                    "text": {"type": "string"}}, "required": ["repo", "nummer", "text"]}},
    {"name": "github_aenderung_vorschlagen", "schreibt": True,
     "description": "Legt eine Datei an oder ersetzt ihren kompletten Inhalt – auf einem neuen Zweig mit Pull Request, "
                    "nie direkt im Hauptzweig. Vorher die Datei lesen und den vollständigen neuen Inhalt übergeben. "
                    "Der Nutzer bestätigt vorher.",
     "parameters": {"type": "object", "properties": {"repo": _repo_param(), "pfad": {"type": "string"},
                    "inhalt": {"type": "string", "description": "kompletter neuer Dateiinhalt"},
                    "beschreibung": {"type": "string", "description": "kurz: was und warum (wird Titel des Pull Requests)"}},
                    "required": ["repo", "pfad", "inhalt", "beschreibung"]}},
]
SCHREIBT = {t["name"] for t in TOOLS if t["schreibt"]}


def openai_tools():
    return [{"type": "function", "function": {k: t[k] for k in ("name", "description", "parameters")}} for t in TOOLS]


class GitHubWerkzeuge:
    def __init__(self, repos):
        self.repos = [r.strip().lower() for r in repos if r and "/" in r]

    def _erlaubt(self, repo):
        repo = (repo or "").strip().strip("/").lower()
        if repo.startswith("https://github.com/"):
            repo = repo[len("https://github.com/"):]
        if repo not in self.repos:
            raise GitHubFehler(tr("Auf {repo} hat Qwen 4 keinen Zugriff. Freigegeben: {liste}",
                                  repo=repo or "?", liste=", ".join(self.repos) or "–"))
        return repo

    @staticmethod
    def beschreiben(name, args):
        """Kurzer Satz für die Rückfrage im Chat."""
        repo = args.get("repo", "")
        if name == "github_issue_anlegen":
            return tr("Issue „{titel}“ in {repo} anlegen?", titel=args.get("titel", ""), repo=repo)
        if name == "github_kommentieren":
            return tr("Kommentar unter #{nr} in {repo} schreiben?", nr=args.get("nummer", "?"), repo=repo)
        if name == "github_aenderung_vorschlagen":
            return tr("Datei {pfad} in {repo} ändern (neuer Zweig + Pull Request „{titel}“)?",
                      pfad=args.get("pfad", ""), repo=repo, titel=args.get("beschreibung", ""))
        return name

    @staticmethod
    def vorschau(name, args):
        """Was genau geschrieben würde (für die Rückfrage, gekürzt)."""
        text = args.get("text") or args.get("inhalt") or ""
        return text[:1200] + ("…" if len(text) > 1200 else "")

    @staticmethod
    def status(name, args):
        pfad = args.get("pfad", "")
        return {
            "github_repos": tr("Schaut nach deinen Repositories …"),
            "github_dateien": tr("Schaut in {ort} …", ort=pfad or args.get("repo", "")),
            "github_datei_lesen": tr("Liest {pfad} …", pfad=pfad),
            "github_issues": tr("Liest Issues …"),
            "github_issue_lesen": tr("Liest #{nr} …", nr=args.get("nummer", "?")),
            "github_issue_anlegen": tr("Legt das Issue an …"),
            "github_kommentieren": tr("Schreibt den Kommentar …"),
            "github_aenderung_vorschlagen": tr("Erstellt Zweig und Pull Request …"),
        }.get(name, tr("Arbeitet mit GitHub …"))

    def ausfuehren(self, name, args):
        fn = getattr(self, "_" + name, None)
        if fn is None:
            raise GitHubFehler(f"Unbekanntes Werkzeug: {name}")
        return _kurz(fn(**args))

    # -- lesen --
    def _github_repos(self):
        return json.dumps(self.repos, ensure_ascii=False)

    def _github_dateien(self, repo, pfad=""):
        repo = self._erlaubt(repo)
        data = api("GET", f"/repos/{repo}/contents/{quote(pfad.strip('/'))}")
        if isinstance(data, dict):
            return tr("{pfad} ist eine Datei.", pfad=pfad)
        return "\n".join(f"{'📁' if d['type'] == 'dir' else '📄'} {d['path']}" for d in data) or tr("(leer)")

    def _github_datei_lesen(self, repo, pfad):
        repo = self._erlaubt(repo)
        data = api("GET", f"/repos/{repo}/contents/{quote(pfad.strip('/'))}")
        if isinstance(data, list):
            return tr("{pfad} ist ein Ordner.", pfad=pfad)
        if data.get("encoding") != "base64":
            return tr("Datei zu groß oder kein Text.")
        try:
            return base64.b64decode(data["content"]).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return tr("Keine Textdatei.")

    def _github_issues(self, repo, art="issues", zustand="open"):
        repo = self._erlaubt(repo)
        if art == "pulls":
            items = api("GET", f"/repos/{repo}/pulls?state={zustand}&per_page=30")
        else:
            items = [i for i in api("GET", f"/repos/{repo}/issues?state={zustand}&per_page=30") if "pull_request" not in i]
        return "\n".join(f"#{i['number']} [{i['state']}] {i['title']}" for i in items) or tr("(keine)")

    def _github_issue_lesen(self, repo, nummer):
        repo = self._erlaubt(repo)
        i = api("GET", f"/repos/{repo}/issues/{int(nummer)}")
        out = [f"#{i['number']} {i['title']} [{i['state']}] von {i['user']['login']}", i.get("body") or ""]
        for c in api("GET", f"/repos/{repo}/issues/{int(nummer)}/comments?per_page=30"):
            out.append(f"--- {c['user']['login']}: {c.get('body') or ''}")
        return "\n".join(out)

    # -- schreiben (nur nach Bestätigung) --
    def _github_issue_anlegen(self, repo, titel, text):
        repo = self._erlaubt(repo)
        i = api("POST", f"/repos/{repo}/issues", {"title": titel, "body": text + tr("\n\n_Erstellt von Qwen 4 (Gibeon OS)_")})
        return tr("Issue #{nr} angelegt: {url}", nr=i["number"], url=i["html_url"])

    def _github_kommentieren(self, repo, nummer, text):
        repo = self._erlaubt(repo)
        c = api("POST", f"/repos/{repo}/issues/{int(nummer)}/comments", {"body": text})
        return tr("Kommentar geschrieben: {url}", url=c["html_url"])

    def _github_aenderung_vorschlagen(self, repo, pfad, inhalt, beschreibung):
        repo = self._erlaubt(repo)
        pfad = pfad.strip("/")
        info = api("GET", f"/repos/{repo}")
        haupt = info["default_branch"]
        basis = api("GET", f"/repos/{repo}/git/ref/heads/{quote(haupt)}")["object"]["sha"]
        slug = re.sub(r"[^a-z0-9]+", "-", beschreibung.lower()).strip("-")[:40] or "aenderung"
        zweig = f"qwen/{time.strftime('%Y%m%d-%H%M%S')}-{slug}"
        api("POST", f"/repos/{repo}/git/refs", {"ref": f"refs/heads/{zweig}", "sha": basis})
        body = {"message": beschreibung, "branch": zweig,
                "content": base64.b64encode(inhalt.encode("utf-8")).decode()}
        try:
            alt = api("GET", f"/repos/{repo}/contents/{quote(pfad)}?ref={quote(zweig)}")
            if isinstance(alt, dict) and alt.get("sha"):
                body["sha"] = alt["sha"]
        except GitHubFehler:
            pass                 # neue Datei
        api("PUT", f"/repos/{repo}/contents/{quote(pfad)}", body)
        pr = api("POST", f"/repos/{repo}/pulls", {"title": beschreibung, "head": zweig, "base": haupt,
                                                  "body": tr("Vorschlag von Qwen 4 (Gibeon OS). Bitte prüfen, bevor du zusammenführst.")})
        return tr("Pull Request #{nr} erstellt (Zweig {zweig}): {url}", nr=pr["number"], zweig=zweig, url=pr["html_url"])
