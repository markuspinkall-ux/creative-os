"""KI-Helfer: ein lokales Open-Source-Sprachmodell (Qwen4-35B-A3B von Alibaba, Apache 2.0) als Desktop-Widget.

Alles läuft auf dem eigenen PC: llama.cpp (Vulkan – NVIDIA und AMD) rechnet,
das Modell liegt einmal für alle Konten in /var/lib/creative-ki/modelle.
Für Wissensfragen werden passende Artikel der deutschen Wikipedia als
Hintergrund mitgegeben – das macht die Antworten deutlich verlässlicher.

Der Rechenteil (llama-server) startet erst bei der ersten Frage und beendet
sich nach zehn Minuten Ruhe wieder, damit Spiele den Grafikspeicher bekommen.
"""
try:
    from gibeon_i18n import tr, tr_auto
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

    def tr_auto(text):
        return text

import json
import os
import re
import socket
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from PySide6.QtCore import Property, QObject, QProcess, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication

from . import config
from . import ki_github
from .mainthread import post
from .stimme import Sprecher

LIB = Path(os.environ.get("CREATIVE_KI_LIB", "/usr/lib/creative-ki"))
MODELLE = Path(os.environ.get("CREATIVE_KI_MODELLE", "/var/lib/creative-ki/modelle"))
SETUP = "/usr/libexec/creative-ki-setup"
REIHENFOLGE = ("qwen4",)          # seit Dez. 2026 nur noch Qwen 4 (vorher Gemma 4 gross/mittel/klein)
LEERLAUF_MS = 10 * 60 * 1000
WIKI = "https://de.wikipedia.org/w/api.php"
WIKI_AGENT = "CreativeOS-KI/1.0 (https://github.com/markuspinkall-ux/creative-os)"

SYSTEM = (
    tr("Du bist Qwen 4, die lokale KI von Gibeon OS. Du antwortest immer auf Deutsch, freundlich, klar und knapp – wie ein gut informierter Freund. Bei Wissensfragen nennst du zuerst die direkte Antwort in einem Satz und ergänzt dann höchstens drei Sätze Hintergrund. Wenn du dir nicht sicher bist, sag das ehrlich, statt etwas zu erfinden. Wenn du E-Mails, Briefe oder Nachrichten formulierst, lieferst du direkt den fertigen Text mit Betreff (bei E-Mails) und ohne lange Vorrede; Platzhalter in eckigen Klammern. Nutze einfaches Markdown (fett, Listen) nur, wenn es hilft. Heute ist der {datum}.")
)

# Für den Sprachassistenten „Gibeon“: Antworten werden vorgelesen – kurz, ohne Markdown, ohne Listen
SPRACH_SYSTEM = (    # bewusst nicht übersetzt: Gibeon spricht Deutsch (deutsche Stimme und Spracherkennung)
    ("Du bist Gibeon, die Sprachassistentin von Gibeon OS. Deine Antwort wird laut vorgelesen. Antworte auf Deutsch, "
       "freundlich und natürlich, in höchstens drei kurzen Sätzen – zuerst die direkte Antwort. Keine Aufzählungen, "
       "kein Markdown, keine Links, keine Emojis, keine Abkürzungen, die man schlecht vorlesen kann. Zahlen und "
       "Jahreszahlen schreibst du als Ziffern. Wenn du etwas nicht sicher weißt oder es sich um aktuelle Ereignisse "
       "handelt, sag ehrlich, dass du das nicht sicher weißt. Heute ist der {datum}.")
)

# Schreibaufträge brauchen kein Nachschlagen
SCHREIBEN = re.compile(
    r"\b(e-?mail|mail|brief|nachricht|schreib|formulier|antwort(e|en)? auf|text für|"
    r"übersetz|einladung|bewerbung|kündigung|glückwunsch|whatsapp|sms|entschuldigung)\w*",
    re.I,
)
FUELL = re.compile(
    r"\b(wer|was|wann|wo|wie|warum|wieso|weshalb|welche[rsmn]?|war|waren|ist|sind|hat|hatte|"
    r"der|die|das|den|dem|des|ein|eine|einer|eines|einem|einen|und|oder|von|im|in|am|an|zu|"
    r"zum|zur|mir|mich|bitte|erklär\w*|sag\w*|weißt|du|kannst|eigentlich|denn|mal|es|gibt)\b",
    re.I,
)


def vram_gb():
    """Größter Grafikspeicher in GB (NVIDIA über nvidia-smi, AMD über sysfs), sonst 0."""
    best = 0.0
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5).stdout
        for line in out.splitlines():
            if line.strip().isdigit():
                best = max(best, int(line.strip()) / 1024)
    except (OSError, subprocess.SubprocessError):
        pass
    for f in Path("/sys/class/drm").glob("card*/device/mem_info_vram_total"):
        try:
            best = max(best, int(f.read_text().strip()) / 1024 ** 3)
        except (OSError, ValueError):
            pass
    return best


def modelle():
    try:
        return json.loads((LIB / "modelle.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def empfehlung(liste, vram):
    for key in REIHENFOLGE:
        if key in liste and vram + 0.5 >= liste[key]["vram_gb"]:
            return key
    return next(iter(liste), "")


def installiert(liste):
    """Bestes vorhandenes Modell (vollständig geladen) oder ''."""
    for key in REIHENFOLGE:
        info = liste.get(key)
        if not info:
            continue
        # Große Modelle liegen in mehreren Teilen (llama.cpp findet die weiteren Teile selbst)
        teile = info.get("dateien") or [{"datei": info["datei"], "groesse": info["groesse"]}]
        try:
            if all((MODELLE / t["datei"]).stat().st_size == t["groesse"] for t in teile):
                return key
        except OSError:
            pass
    return ""


def server_binary():
    for p in (LIB / "llama" / "llama-server", Path("/usr/bin/llama-server")):
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


def freier_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def suchbegriff(frage):
    text = re.sub(r"[?!.,;:\"„“]", " ", frage)
    text = FUELL.sub(" ", text)
    return " ".join(text.split())[:120]


def wikipedia(frage, anzahl=2):
    """Kurze Auszüge der passendsten Wikipedia-Artikel: [(titel, text, url)]."""
    begriff = suchbegriff(frage)
    if len(begriff) < 3:
        return []
    params = urlencode({
        "action": "query", "format": "json", "formatversion": 2,
        "generator": "search", "gsrsearch": begriff, "gsrnamespace": 0, "gsrlimit": anzahl,
        "prop": "extracts|info", "inprop": "url", "exintro": 1, "explaintext": 1, "exsentences": 6,
    })
    req = Request(f"{WIKI}?{params}", headers={"User-Agent": WIKI_AGENT})
    with urlopen(req, timeout=5) as r:
        data = json.loads(r.read(256 * 1024))
    pages = sorted(data.get("query", {}).get("pages", []), key=lambda p: p.get("index", 99))
    out = []
    for p in pages:
        text = " ".join(p.get("extract", "").split())
        if len(text) > 60:
            out.append((p["title"], text[:1200], p.get("fullurl") or f"https://de.wikipedia.org/?curid={p['pageid']}"))
    return out


def _server_meldung(exc):
    """Fehlertext aus der Antwort von llama.cpp ({"error": {"message": …}}), sonst „HTTP 500 …“."""
    try:
        daten = json.loads(exc.read().decode("utf-8", "replace") or "{}")
        meldung = (daten.get("error") or {}).get("message") or ""
    except (OSError, ValueError, AttributeError):
        meldung = ""
    return (meldung or f"HTTP {exc.code} {exc.reason}")[:300]


class KiHelfer(QObject):
    changed = Signal()
    messagesChanged = Signal()
    # Startmenü › „In Gibeon OS suchen oder AI fragen…“: Chatfenster auf diesem Monitor mit der Frage öffnen
    chatRequested = Signal(str, str)
    _chunk = Signal(str)
    _done = Signal(str, object)
    _setupLine = Signal(str)
    _setupEnd = Signal(int)
    _statusMsg = Signal(str)
    _confirmAsk = Signal(str, str)
    _githubDone = Signal(str, str)

    def __init__(self):
        super().__init__()
        self._settings = config.load()["desktopExtras"]
        self._liste = modelle()
        self._vram = vram_gb()
        self._modell = installiert(self._liste)
        self._wahl = self._settings.get("kiModell") if self._settings.get("kiModell") in self._liste \
            else empfehlung(self._liste, self._vram)
        self._messages = []          # {role: user|assistant, text, quellen: [{titel,url}]}
        self._state = "bereit" if self._modell else "einrichten"
        self._status = ""
        self._progress = 0
        self._proc = None
        self._port = 0
        self._busy = False
        self._stop = threading.Event()
        self._setup = None
        self._stimme = Sprecher()
        self._server_lock = threading.Lock()     # Chat und Sprachassistent starten den Rechenteil nie doppelt
        # GitHub (Werkzeuge für Qwen 4): Konto, freigegebene Repos, Rückfrage vor dem Schreiben
        self._gh_user = ""
        self._gh_busy = False
        self._gh_error = ""
        self._confirm = {}
        self._confirm_event = threading.Event()
        self._confirm_ok = False
        self._statusMsg.connect(self._on_status)
        self._confirmAsk.connect(self._on_confirm_ask)
        self._githubDone.connect(self._on_github_done)
        threading.Thread(target=self._github_pruefen, daemon=True).start()
        self._chunk.connect(self._on_chunk)
        self._done.connect(self._on_done)
        self._setupLine.connect(self._on_setup_line)
        self._setupEnd.connect(self._on_setup_end)
        self._idle = QTimer(self)
        self._idle.setSingleShot(True)
        self._idle.setInterval(LEERLAUF_MS)
        self._idle.timeout.connect(self.unload)
        app = QGuiApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.unload)
            app.aboutToQuit.connect(self._stimme.quit)
        # Ein anderes Konto hat das Modell vielleicht gerade geladen
        self._poll = QTimer(self)
        self._poll.setInterval(15000)
        self._poll.timeout.connect(self._recheck)
        self._poll.start()

    # ---- Einstellungen -------------------------------------------------------------
    def _save(self, **changes):
        settings = {**config.load()["desktopExtras"], **changes}
        if config.set_value("desktopExtras", settings):
            self._settings = settings
            self.changed.emit()
            return True
        return False

    @Slot(float, float)
    def setPos(self, x, y):
        self._save(kiPos=[max(0, min(1, x)), max(0, min(1, y))])

    def _position(self, axis):
        value = self._settings.get("kiPos")
        if isinstance(value, list) and len(value) == 2 and all(type(n) in (float, int) and 0 <= n <= 1 for n in value):
            return float(value[axis])
        return -1.0

    def setEnabled(self, enabled):
        if not self._save(kiEnabled=bool(enabled)):
            raise ValueError(tr("Die Einstellung konnte nicht gespeichert werden."))
        if not enabled:
            self.unload()

    @Slot(str, str)
    def openChat(self, screen, text):
        self.chatRequested.emit(screen or "", text or "")

    @Slot(bool)
    def programmKennung(self, an):
        """Das Chat-Fenster als eigenes Programm „Qwen 4“ (Symbol und Name in der Taskleiste):
        Wayland liest die App-Kennung beim Öffnen eines Fensters – kurz umstellen, dann zurück."""
        app = QGuiApplication.instance()
        if app is None:
            return
        if an:
            self._kennung_vorher = app.desktopFileName()
            app.setDesktopFileName("creative-ki")
        elif getattr(self, "_kennung_vorher", None) is not None:
            app.setDesktopFileName(self._kennung_vorher)
            self._kennung_vorher = None

    @Slot()
    def toggle(self):
        try:
            self.setEnabled(not self.enabled)
        except ValueError:
            pass

    @Slot(str)
    def chooseModel(self, key):
        if key in self._liste and not self._setup:
            self._wahl = key
            self._save(kiModell=key)

    def _recheck(self):
        neu = installiert(self._liste)
        if neu != self._modell and self._setup is None:
            self._modell = neu
            if self._state == "einrichten" and neu:
                self._state = "bereit"
            self.changed.emit()

    # ---- Einrichten (Modell laden) ---------------------------------------------------
    @Slot()
    def install(self):
        if self._setup is not None:
            return
        info = self._liste.get(self._wahl)
        if not info:
            self._fail(tr("Die Modellliste fehlt – bitte Gibeon OS aktualisieren."))
            return
        self._state = "laedt"
        self._progress = 0
        self._status = tr("Download startet …")
        self.changed.emit()
        argv = ["pkexec", SETUP, "laden", self._wahl] if os.geteuid() != 0 else [SETUP, "laden", self._wahl]
        try:
            self._setup = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        except OSError as exc:
            self._setup = None
            self._fail(tr("Einrichten nicht möglich: {exc}", exc=exc))
            return

        def lesen(proc):
            for line in proc.stdout:
                post(self._setupLine.emit, line.rstrip("\n"))
            post(self._setupEnd.emit, proc.wait())

        threading.Thread(target=lesen, args=(self._setup,), daemon=True).start()

    def _on_setup_line(self, line):
        if line.startswith("FORTSCHRITT "):
            parts = line.split(" ", 2)
            try:
                self._progress = int(parts[1])
            except ValueError:
                pass
            self._status = tr_auto(parts[2]) if len(parts) > 2 else ""
        elif line.startswith("FEHLER "):
            self._status = tr_auto(line[7:])
        self.changed.emit()

    def _on_setup_end(self, code):
        self._setup = None
        self._modell = installiert(self._liste)
        if code == 0 and self._modell:
            self._state = "bereit"
            self._status = ""
        else:
            self._state = "einrichten"
            if code in (126, 127):
                self._status = tr("Einrichten wurde abgebrochen.")
            elif not self._status:
                self._status = tr("Einrichten fehlgeschlagen.")
        self.changed.emit()

    # ---- Rechenteil (llama-server) ---------------------------------------------------
    def _start_server(self, gpu=True):
        binary = server_binary()
        info = self._liste.get(self._modell)
        if binary is None or info is None:
            raise RuntimeError(tr("Der KI-Rechenteil fehlt – bitte Gibeon OS aktualisieren."))
        self._port = freier_port()
        env = dict(os.environ)
        env["LD_LIBRARY_PATH"] = str(binary.parent) + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
        args = [str(binary), "-m", str(MODELLE / info["datei"]), "--host", "127.0.0.1", "--port", str(self._port),
                "-c", "8192", "--jinja", *info.get("args", [])]
        # Qwen 4 ist größer als jede Spiele-Grafikkarte: llama.cpp teilt selbst zwischen Grafikkarte
        # und Arbeitsspeicher auf (--fit). Zweiter Versuch ganz auf dem Prozessor.
        if not gpu:
            args += ["-ngl", "0"]
        elif not info.get("gpu_auto"):
            args += ["-ngl", "999"]
        cache = Path.home() / ".cache"
        cache.mkdir(parents=True, exist_ok=True)
        log = open(cache / "creative-ki.log", "wb")
        self._proc = subprocess.Popen(args, env=env, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        frist = time.monotonic() + (600 if info.get("gpu_auto") else 240)   # 33 GB brauchen beim ersten Laden
        while time.monotonic() < frist:
            if self._proc.poll() is not None:
                return False
            try:
                with urlopen(f"http://127.0.0.1:{self._port}/health", timeout=2) as r:
                    if r.status == 200:
                        return True
            except OSError:
                pass
            if self._stop.is_set():
                return False
            time.sleep(0.5)
        return False

    def _ensure_server(self):
        with self._server_lock:
            self._ensure_server_gesperrt()

    def _ensure_server_gesperrt(self):
        if self._proc is not None and self._proc.poll() is None:
            return
        if self._start_server(gpu=True):
            return
        self.unload_now()
        # Zu wenig Grafikspeicher (z. B. ein Spiel läuft): auf dem Prozessor rechnen
        if not self._stop.is_set() and self._start_server(gpu=False):
            return
        self.unload_now()
        raise RuntimeError(tr("Das KI-Modell ließ sich nicht starten. Details: ~/.cache/creative-ki.log"))

    def unload_now(self):
        proc, self._proc = self._proc, None
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    @Slot()
    def unload(self):
        if self._busy:
            self._idle.start()
            return
        self.unload_now()
        if self._state == "bereit":
            self.changed.emit()

    # ---- Fragen ------------------------------------------------------------------------
    @Slot(str)
    def ask(self, text):
        text = text.strip()
        if not text or self._busy or not self._modell:
            return
        self._messages.append({"role": "user", "text": text, "quellen": []})
        self._messages.append({"role": "assistant", "text": "", "quellen": []})
        self._busy = True
        self._stop.clear()
        self._stimme.beginn()
        self._idle.stop()
        self._status = tr("Denkt nach …") if self._proc is not None and self._proc.poll() is None else tr("KI wird geladen …")
        self.messagesChanged.emit()
        self.changed.emit()
        verlauf = [{"role": m["role"], "content": m["text"]} for m in self._messages[:-1] if m["text"]][-12:]
        threading.Thread(target=self._antworten, args=(verlauf, text), daemon=True).start()

    def _antworten(self, verlauf, frage):
        quellen = []
        try:
            self._ensure_server()
            system = SYSTEM.format(datum=time.strftime("%d.%m.%Y"))
            if not SCHREIBEN.search(frage):
                try:
                    treffer = wikipedia(frage)
                except (OSError, ValueError):
                    treffer = []
                if treffer:
                    quellen = [{"titel": t, "url": u} for t, _, u in treffer]
                    system += (tr("\n\nHintergrund aus der Wikipedia (nur verwenden, wenn es zur Frage passt; nicht erwähnen, dass dir Text vorliegt):\n") +
                               "\n\n".join(f"[{t}] {x}" for t, x, _ in treffer))
            post(self._chunk.emit, "")         # Status: denkt
            if self._gh_user and self._github_repos() and ki_github.GITHUB_FRAGE.search(" ".join(
                    [frage] + [m["content"] for m in verlauf[-4:]])):
                self._mit_werkzeugen(system, verlauf)
                post(self._done.emit, "", [])
                return
            anfrage = {
                "messages": [{"role": "system", "content": system}] + verlauf,
                "stream": True, "temperature": 0.4, "max_tokens": 4000,
                # Qwen 4: kein langes Nachdenken, direkt antworten („off“ = enable_thinking aus;
                # nicht beides schicken – widersprüchliche Angaben lässt die Chat-Vorlage scheitern)
                "reasoning_effort": "off",
            }
            with self._oeffnen(anfrage) as r:
                for raw in r:
                    if self._stop.is_set():
                        break
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        delta = json.loads(data)["choices"][0].get("delta", {})
                    except (ValueError, KeyError, IndexError):
                        continue
                    if delta.get("content"):
                        post(self._chunk.emit, delta["content"])
            post(self._done.emit, "", quellen)
        except Exception as exc:  # noqa: BLE001 – jede Störung landet als Meldung im Widget
            post(self._done.emit, str(exc) or exc.__class__.__name__, quellen)

    # ---- Sprachassistent „Gibeon“ (gleiches Modell, eigene Anweisung) --------------------------------
    def bereit_fuer_fragen(self):
        return bool(self._modell)

    def sprachfrage(self, frage, verlauf, stueck, abbruch):
        """Für Gibeon: Frage an Qwen 4, die Antwort kommt Stück für Stück an stueck(text).
        Läuft im Faden des Aufrufers. verlauf: [{"role", "content"}] der letzten Wortwechsel.
        abbruch: threading.Event. Wirft RuntimeError mit verständlicher Meldung."""
        if not self._modell:
            raise RuntimeError("Für Fragen brauche ich Qwen 4. Richte es einmal im KI-Helfer ein.")
        post(self._idle.stop)
        try:
            self._ensure_server()
            system = SPRACH_SYSTEM.format(datum=time.strftime("%d.%m.%Y"))
            try:
                treffer = wikipedia(frage)
            except (OSError, ValueError):
                treffer = []
            if treffer:
                system += (tr("\n\nHintergrund aus der Wikipedia (nur verwenden, wenn es zur Frage passt; nicht erwähnen, dass dir Text vorliegt):\n") +
                           "\n\n".join(f"[{t}] {x}" for t, x, _ in treffer))
            anfrage = {"messages": [{"role": "system", "content": system}] + list(verlauf)[-6:]
                       + [{"role": "user", "content": frage}],
                       "stream": True, "temperature": 0.4, "max_tokens": 400, "reasoning_effort": "off"}
            with self._oeffnen(anfrage) as r:
                for raw in r:
                    if abbruch.is_set():
                        break
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        delta = json.loads(data)["choices"][0].get("delta", {})
                    except (ValueError, KeyError, IndexError):
                        continue
                    if delta.get("content"):
                        stueck(delta["content"])
        finally:
            post(self._idle.start)

    # ---- GitHub-Werkzeuge ------------------------------------------------------------------
    def _github_repos(self):
        return [r for r in self._settings.get("kiGithubRepos", []) if isinstance(r, str) and "/" in r]

    def _mit_werkzeugen(self, system, verlauf):
        """Qwen 4 darf GitHub-Werkzeuge aufrufen; Schreiben nur nach „Ja“ im Chat."""
        werkzeuge = ki_github.GitHubWerkzeuge(self._github_repos())
        system += tr("\n\nDu kannst auf GitHub zugreifen (Konto {user}). Freigegebene Repositories: {repos}. "
                     "Nutze die github_…-Werkzeuge, statt zu raten. Lies eine Datei, bevor du sie änderst, und übergib "
                     "beim Ändern den vollständigen neuen Inhalt. Änderungen landen immer als Pull Request auf einem "
                     "eigenen Zweig. Nenne am Ende kurz, was du getan hast, mit Link.",
                     user=self._gh_user, repos=", ".join(werkzeuge.repos))
        msgs = [{"role": "system", "content": system}] + verlauf
        for _runde in range(8):
            if self._stop.is_set():
                return
            # Gestreamt: Beim Programmieren schreibt Qwen 4 ganze Dateien – das dauert auf einer
            # Spiele-Grafikkarte mehrere Minuten. Ohne Stream kam bis zum Ende kein Byte an und die
            # Verbindung lief nach 5 Minuten in „timed out“.
            anfrage = {"messages": msgs, "tools": ki_github.openai_tools(), "stream": True,
                       "temperature": 0.3, "max_tokens": 8000, "reasoning_effort": "off"}
            nachricht = self._werkzeug_antwort(anfrage)
            if self._stop.is_set():
                return
            aufrufe = nachricht.get("tool_calls") or []
            if not aufrufe:
                post(self._chunk.emit, (nachricht.get("content") or "").strip() or tr("(keine Antwort)"))
                return
            msgs.append({"role": "assistant", "content": nachricht.get("content") or "", "tool_calls": aufrufe})
            for aufruf in aufrufe:
                fn = aufruf.get("function") or {}
                name = fn.get("name", "")
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except ValueError:
                    args = {}
                if not isinstance(args, dict):
                    args = {}
                post(self._statusMsg.emit, werkzeuge.status(name, args))
                if name in ki_github.SCHREIBT and not self._bestaetigen(werkzeuge.beschreiben(name, args),
                                                                         werkzeuge.vorschau(name, args)):
                    ergebnis = tr("Der Nutzer hat das abgelehnt. Nichts wurde geändert.")
                else:
                    try:
                        ergebnis = werkzeuge.ausfuehren(name, args)
                    except (ki_github.GitHubFehler, TypeError, KeyError) as exc:
                        ergebnis = tr("Fehler: {fehler}", fehler=exc)
                msgs.append({"role": "tool", "tool_call_id": aufruf.get("id", name), "content": ergebnis})
        post(self._chunk.emit, tr("Ich bin nach mehreren Schritten nicht fertig geworden – frag bitte genauer."))

    def _werkzeug_antwort(self, anfrage):
        """Gestreamte Antwort mit Werkzeug-Aufrufen einsammeln (OpenAI-Format: Text und tool_calls kommen
        in Stücken). Zeigt dabei, wie viel Qwen 4 schon geschrieben hat."""
        text, aufrufe, zeichen, zuletzt = [], {}, 0, 0.0
        with self._oeffnen(anfrage) as r:
            for raw in r:
                if self._stop.is_set():
                    break
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    delta = json.loads(data)["choices"][0].get("delta") or {}
                except (ValueError, KeyError, IndexError, TypeError):
                    continue
                if delta.get("content"):
                    text.append(delta["content"])
                    zeichen += len(delta["content"])
                for stueck in delta.get("tool_calls") or []:
                    nr = stueck.get("index", 0)
                    a = aufrufe.setdefault(nr, {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                    if stueck.get("id"):
                        a["id"] = stueck["id"]
                    fn = stueck.get("function") or {}
                    if fn.get("name"):
                        a["function"]["name"] += fn["name"]
                    if fn.get("arguments"):
                        a["function"]["arguments"] += fn["arguments"]
                        zeichen += len(fn["arguments"])
                if zeichen and time.monotonic() - zuletzt > 1.0:
                    zuletzt = time.monotonic()
                    post(self._statusMsg.emit, tr("Schreibt … ({n} Zeichen)", n=f"{zeichen:,}".replace(",", ".")))
        return {"content": "".join(text), "tool_calls": [aufrufe[k] for k in sorted(aufrufe)]}

    def _bestaetigen(self, text, vorschau):
        """Rückfrage im Chat; wartet (höchstens 5 Minuten) auf „Ja“ oder „Nein“."""
        self._confirm_event.clear()
        self._confirm_ok = False
        post(self._confirmAsk.emit, text, vorschau)
        ende = time.monotonic() + 300
        while not self._confirm_event.wait(0.3):
            if self._stop.is_set() or time.monotonic() > ende:
                post(self._confirmAsk.emit, "", "")
                return False
        return self._confirm_ok

    def _on_status(self, text):
        self._status = text
        self.changed.emit()

    def _on_confirm_ask(self, text, vorschau):
        self._confirm = {"text": text, "vorschau": vorschau} if text else {}
        self.changed.emit()

    @Slot(bool)
    def confirmAction(self, ok):
        self._confirm_ok = bool(ok)
        self._confirm = {}
        self.changed.emit()
        self._confirm_event.set()

    def _github_pruefen(self):
        tok = ki_github.token()
        if not tok:
            return
        try:
            post(self._githubDone.emit, ki_github.whoami(tok), "")
        except ki_github.GitHubFehler as exc:
            post(self._githubDone.emit, "", str(exc))

    @Slot(str)
    def connectGithub(self, tok):
        tok = tok.strip()
        if not tok or self._gh_busy:
            return
        self._gh_busy = True
        self._gh_error = ""
        self.changed.emit()

        def run():
            try:
                user = ki_github.whoami(tok)
                ki_github.save_token(tok)
                post(self._githubDone.emit, user, "")
            except (ki_github.GitHubFehler, RuntimeError) as exc:
                post(self._githubDone.emit, "", str(exc))
        threading.Thread(target=run, daemon=True).start()

    def _on_github_done(self, user, error):
        self._gh_busy = False
        self._gh_user = user
        self._gh_error = error
        if user and not self._github_repos():
            self._save(kiGithubRepos=[f"{user}/qwen-test"])     # Standard: nur das Test-Repo
        self.changed.emit()

    @Slot()
    def disconnectGithub(self):
        ki_github.forget_token()
        self._gh_user = ""
        self._gh_error = ""
        self.changed.emit()

    @Slot(str)
    def setGithubRepos(self, text):
        repos = [r.strip().strip("/") for r in re.split(r"[,\s]+", text) if "/" in r]
        self._save(kiGithubRepos=list(dict.fromkeys(repos)))
        self.changed.emit()

    def _oeffnen(self, anfrage):
        """Anfrage an llama.cpp. Lehnt der Server ab (HTTP 4xx/5xx), einmal ohne Denk-Einstellung und mit
        der Systemanweisung in der ersten Frage versuchen; sonst die Meldung des Servers zeigen."""
        url = f"http://127.0.0.1:{self._port}/v1/chat/completions"

        def senden(daten):
            return urlopen(Request(url, data=json.dumps(daten).encode(),
                                   headers={"Content-Type": "application/json"}), timeout=300)

        try:
            return senden(anfrage)
        except HTTPError as exc:
            erste = _server_meldung(exc)
        einfach = dict(anfrage)
        einfach.pop("reasoning_effort", None)
        msgs = [dict(m) for m in anfrage["messages"]]
        if msgs and msgs[0]["role"] == "system" and len(msgs) > 1 and msgs[1]["role"] == "user":
            msgs[1]["content"] = msgs[0]["content"] + "\n\n" + msgs[1]["content"]
            msgs = msgs[1:]
        einfach["messages"] = msgs
        try:
            return senden(einfach)
        except HTTPError as exc:
            raise RuntimeError(tr("Qwen 4 konnte nicht antworten: {meldung}", meldung=_server_meldung(exc) or erste)) from None

    def _on_chunk(self, text):
        if not self._messages:
            return
        if not text:
            self._status = tr("Denkt nach …")
            self.changed.emit()
            return
        if self._status:
            self._status = ""
            self.changed.emit()
        self._messages[-1]["text"] += text
        self._stimme.dazu(text)
        self.messagesChanged.emit()

    def _on_done(self, error, quellen):
        self._busy = False
        self._idle.start()
        if self._messages:
            last = self._messages[-1]
            last["text"] = last["text"].strip()
            if error and not last["text"]:
                last["text"] = "⚠ " + error
                last["fehler"] = True
            elif self._stop.is_set():
                last["text"] += " …"
                self._stimme.stop()
            else:
                last["quellen"] = quellen
                self._stimme.ende()
        self._status = ""
        self.messagesChanged.emit()
        self.changed.emit()

    @Slot()
    def stop(self):
        self._stop.set()

    @Slot(int)
    def speak(self, index):
        """🔊 an einer Antwort: diese Nachricht (nochmal) vorlesen."""
        if 0 <= index < len(self._messages) and self._messages[index]["role"] == "assistant":
            self._stimme.speakText(self._messages[index]["text"])

    @Slot()
    def clear(self):
        self._stimme.stop()
        if self._busy:
            self._stop.set()
        self._messages = []
        self.messagesChanged.emit()

    @Slot(int)
    def copy(self, index):
        if 0 <= index < len(self._messages):
            QGuiApplication.clipboard().setText(self._messages[index]["text"])

    def _fail(self, text):
        self._state = "einrichten"
        self._status = text
        self.changed.emit()

    # ---- QML ---------------------------------------------------------------------------
    def _modelle_qml(self):
        return [{"key": k, "name": v["name"], "beschreibung": tr(v["beschreibung"]),
                 "gb": round(v["groesse"] / 1e9, 1), "empfohlen": k == empfehlung(self._liste, self._vram)}
                for k, v in self._liste.items()]

    enabled = Property(bool, lambda self: bool(self._settings.get("kiEnabled", True)), notify=changed)
    state = Property(str, lambda self: self._state, notify=changed)
    status = Property(str, lambda self: self._status, notify=changed)
    progress = Property(int, lambda self: self._progress, notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
    loaded = Property(bool, lambda self: self._proc is not None and self._proc.poll() is None, notify=changed)
    modelName = Property(str, lambda self: self._liste.get(self._modell, {}).get("name", ""), notify=changed)
    choice = Property(str, lambda self: self._wahl, notify=changed)
    models = Property("QVariantList", _modelle_qml, notify=changed)
    vram = Property(float, lambda self: round(self._vram, 1), notify=changed)
    messages = Property("QVariantList", lambda self: self._messages, notify=messagesChanged)
    posX = Property(float, lambda self: self._position(0), notify=changed)
    posY = Property(float, lambda self: self._position(1), notify=changed)
    voice = Property(QObject, lambda self: self._stimme, constant=True)
    githubUser = Property(str, lambda self: self._gh_user, notify=changed)
    githubBusy = Property(bool, lambda self: self._gh_busy, notify=changed)
    githubError = Property(str, lambda self: self._gh_error, notify=changed)
    githubRepos = Property(str, lambda self: ", ".join(self._github_repos()), notify=changed)
    confirm = Property("QVariantMap", lambda self: self._confirm, notify=changed)
