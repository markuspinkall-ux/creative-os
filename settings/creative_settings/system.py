"""System-Infos, Gerätename, Updates, Drucker-Liste und Hintergrundbild."""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import os
import platform
import pwd
import re
import shutil
import socket
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import Property, QCoreApplication, QFileSystemWatcher, QObject, QProcess, QProcessEnvironment, QTimer, QUrl, Signal, Slot

from creative_shell import config as shell_config
from creative_shell.runner import Runner, spawn_detached

from .updateprogress import UpdateProgress, read_rx_bytes, read_wx_bytes


def _lang_file():
    """Sprachwahl des Kontos – creative-session liest sie beim Anmelden."""
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "gibeon" / "sprache"


def _read(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def os_name():
    data = dict(re.findall(r'^(\w+)="?([^"\n]*)"?$', _read("/etc/os-release"), re.M))
    return data.get("PRETTY_NAME") or data.get("NAME") or "Linux"


def release_info():
    """Versionsnummer und Codename von Gibeon OS, z. B. „Gibeon OS 4 · Mellow Mars“."""
    try:
        data = json.loads(Path("/usr/share/creative-os/version.json").read_text(encoding="utf-8"))
        return f"Gibeon OS {data['nummer']} · {data['codename']}"
    except (OSError, ValueError, KeyError):
        return ""


def cpu_name():
    m = re.search(r"^model name\s*:\s*(.+)$", _read("/proc/cpuinfo"), re.M)
    name = m.group(1) if m else platform.processor() or tr("Unbekannt")
    name = re.sub(r"\((R|TM)\)|CPU|@.*$", "", name).strip()
    cores = os.cpu_count() or 0
    return f"{re.sub(' +', ' ', name)} ({cores} Kerne)" if cores else name


def ram_text():
    m = re.search(r"^MemTotal:\s+(\d+)", _read("/proc/meminfo"), re.M)
    if not m:
        return tr("Unbekannt")
    gb = int(m.group(1)) / 1024 / 1024
    return f"{round(gb)} GB" if gb >= 3 else f"{gb:.1f} GB".replace(".", ",")


def gpu_names():
    if not shutil.which("lspci"):
        return tr("Unbekannt")
    try:
        out = subprocess.run(["lspci"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return tr("Unbekannt")
    gpus = []
    for line in out.splitlines():
        if re.search(r"VGA compatible|3D controller|Display controller", line):
            name = line.split(": ", 1)[-1]
            name = re.sub(r"\s*\(rev [0-9a-f]+\)$", "", name)
            name = name.replace("Corporation ", "").replace("[", "").replace("]", "")
            gpus.append(name.strip())
    return " · ".join(gpus) or tr("Unbekannt")


def disk_text():
    for p in ("/sysroot", "/"):
        try:
            u = shutil.disk_usage(p)
            free = u.free / 1024 ** 3
            total = u.total / 1024 ** 3
            return tr("{free:.0f} GB frei von {total:.0f} GB", free=free, total=total)
        except OSError:
            continue
    return tr("Unbekannt")



UPDATE_HISTORY = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "creative-os" / "update-zeiten.json"


def frueherer_stand(deps):
    """Aus „rpm-ostree status --json“: der Stand, zu dem man zurückkehren kann (Version, Datum, Kanal),
    und ob das Zurückstellen schon vorgemerkt ist (dann startet nach dem Neustart nicht der jetzige)."""
    booted_i = next((i for i, d in enumerate(deps) if d.get("booted")), None)
    if booted_i is None:
        return {}, False
    andere = [d for d in deps if not d.get("booted") and not d.get("staged")]
    if not andere:
        return {}, False
    vorher = andere[0]
    vorgemerkt = booted_i > 0 and not deps[0].get("staged") and deps[0] is vorher
    ref = vorher.get("container-image-reference", "") or ""
    stamp = vorher.get("timestamp") or 0
    datum = time.strftime("%d.%m.%Y %H:%M", time.localtime(stamp)) if stamp else ""
    return {"version": vorher.get("version", "") or vorher.get("checksum", "")[:10], "datum": datum,
            "kanal": ("test" if ref.endswith("-testing") else "stabil") if ref else ""}, vorgemerkt


def _load_update_history():
    """Gemessene Zeiten vom letzten Update (Entpack-Geschwindigkeit, Dauer des Einrichtens)."""
    try:
        return json.loads(UPDATE_HISTORY.read_text())
    except (OSError, ValueError):
        return {}


def _save_update_history(data):
    try:
        UPDATE_HISTORY.parent.mkdir(parents=True, exist_ok=True)
        UPDATE_HISTORY.write_text(json.dumps(data))
    except OSError:
        pass

MONTHS = [tr("Januar"), tr("Februar"), tr("März"), tr("April"), tr("Mai"), tr("Juni"), tr("Juli"), tr("August"), tr("September"), tr("Oktober"),
          tr("November"), tr("Dezember")]
CHANGELOG = Path(__file__).resolve().parent / "neuerungen.json"
IMPRESSUM = Path(__file__).with_name("impressum.json")


def load_impressum(path=IMPRESSUM):
    """Impressum (Anbieterkennzeichnung) für „Über Gibeon OS“: {name, anschrift, email, web}."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: str(data.get(k, "")).strip() for k in ("name", "anschrift", "email", "web")}


def load_changelog(path=CHANGELOG):
    """Neuerungen (neueste zuerst) mit lesbarem Datum: [{datum, tag, titel, neu, verbessert, behoben}]."""
    try:
        entries = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    result = []
    for e in entries:
        if not isinstance(e, dict) or not e.get("datum"):
            continue
        try:
            y, m, d = (int(x) for x in str(e["datum"]).split("-"))
            tag = f"{d}. {MONTHS[m - 1]} {y}"
        except (ValueError, IndexError):
            tag = str(e["datum"])
        # Übersetzt, soweit i18n/en.json den Eintrag kennt (sonst bleibt der deutsche Text)
        result.append({"datum": str(e["datum"]), "tag": tag, "titel": tr(str(e.get("titel") or "")),
                       **{k: [tr(str(x)) for x in e.get(k) or []] for k in ("neu", "verbessert", "behoben")}})
    return sorted(result, key=lambda e: e["datum"], reverse=True)


class SystemModel(QObject):
    changed = Signal()
    updatesChanged = Signal()
    messageChanged = Signal()
    accountsChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._run = Runner(self, force_c_locale=True)
        self._info = {
            "os": os_name(), "cpu": cpu_name(), "ram": ram_text(), "gpu": gpu_names(),
            "disk": disk_text(), "kernel": platform.release(), "release": release_info(),
        }
        self._host = socket.gethostname()
        self._message = ""
        self._accountBusy = False
        self._atomic = shutil.which("rpm-ostree") is not None and Path("/run/ostree-booted").exists()
        self._sb = {"secureboot": False, "enrolled": False, "pending": False}
        self._sb_msg = ""
        self.refreshSecureBoot()
        self._upd = {"state": "unknown", "text": "", "version": "", "busy": False,
                     "channel": "", "rolledBack": "", "channelBusy": False,
                     "pendingChannel": "", "wantChannel": "", "progress": -1, "progressText": "",
                     "previous": {}, "rollbackPending": False, "rollbackBusy": False, "rollbackError": ""}
        self.checkStatus()
        # Lädt schon ein Update (z. B. vor dem Schließen gestartet)? Dann Fortschritt weiter zeigen
        QTimer.singleShot(0, self._attach_running)

    def _localAccounts(self):
        accounts = []
        for line in _read("/etc/passwd").splitlines():
            fields = line.split(":")
            if len(fields) != 7 or not fields[2].isdigit():
                continue
            uid = int(fields[2])
            if 1000 <= uid < 65534:
                accounts.append({"uid": uid, "name": fields[0], "current": uid == os.getuid()})
        return sorted(accounts, key=lambda account: account["name"].casefold())

    accounts = Property("QVariantList", _localAccounts, notify=accountsChanged)

    # ---- Game Launcher -------------------------------------------------------------------------
    gameLauncherChanged = Signal()

    @staticmethod
    def _gl_config():
        import json
        path = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "creative-os" / "gamelauncher.json"
        try:
            return path, json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return path, {}

    def _gl_autostart(self):
        return bool(self._gl_config()[1].get("autostart", False))

    @Slot(bool)
    def setGameLauncherAutostart(self, on):
        import json
        path, data = self._gl_config()
        data["autostart"] = bool(on)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(path)
        self.gameLauncherChanged.emit()

    @Slot()
    def openGameLauncher(self):
        from PySide6.QtCore import QProcess
        QProcess.startDetached("creative-gamelauncher", [])

    gameLauncherAutostart = Property(bool, _gl_autostart, notify=gameLauncherChanged)
    gameLauncherInstalled = Property(bool, lambda self: shutil.which("creative-gamelauncher") is not None,
                                     constant=True)
    accountBusy = Property(bool, lambda self: self._accountBusy, notify=accountsChanged)

    @Slot(int, str)
    def deleteAccount(self, uid, name):
        if self._accountBusy or uid == os.getuid():
            return
        if not any(account["uid"] == uid and account["name"] == name for account in self._localAccounts()):
            self._set_message(tr("Dieses lokale Konto ist nicht mehr verfügbar."))
            self.accountsChanged.emit()
            return
        try:
            if pwd.getpwuid(uid).pw_name != name:
                return
        except KeyError:
            return
        self._accountBusy = True
        self.accountsChanged.emit()

        def done(code, _out, _err):
            self._accountBusy = False
            self.accountsChanged.emit()
            self._set_message(tr("Das Konto wurde gelöscht. Der persönliche Ordner bleibt erhalten.")
                              if code == 0 else tr("Das Konto konnte nicht gelöscht werden. Prüfe, ob es noch angemeldet ist und ob du Administratorrechte hast."))

        self._run.run(["busctl", "--allow-interactive-authorization=yes", "call",
                       "org.freedesktop.Accounts", "/org/freedesktop/Accounts",
                       "org.freedesktop.Accounts", "DeleteUser", "xb", str(uid), "false"],
                      done, timeout_ms=0)

    # ---- Sprache ----------------------------------------------------------------
    @Property(str, notify=changed)
    def language(self):
        """Gewählte Sprache dieses Kontos ("de"/"en") – sonst die der Sitzung."""
        try:
            code = (_lang_file().read_text(encoding="utf-8").strip())
        except OSError:
            code = ""
        if code in ("de", "en"):
            return code
        return "en" if not os.environ.get("LANG", "de").startswith("de") else "de"

    @Slot(str)
    def setLanguage(self, code):
        if code not in ("de", "en") or code == self.language:
            return
        path = _lang_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code + "\n", encoding="utf-8")
        self.changed.emit()
        self._set_message(tr("Die Sprache wechselt nach dem nächsten Abmelden und Anmelden.")
                          if code == "de" else "The language changes after you sign out and back in.")

    # ---- Gerätename -------------------------------------------------------------
    @Slot(str, result=str)
    def rename(self, name):
        name = name.strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,62}", name):
            return tr("Bitte nur Buchstaben (ohne Umlaute), Ziffern und Bindestriche verwenden.")

        def done(code, _out, err):
            if code == 0:
                self._host = name
                self.changed.emit()
                self._set_message(tr("Der Gerätename wurde geändert."))
            else:
                self._set_message(tr("Der Name konnte nicht geändert werden."))
        self._run.run(["hostnamectl", "set-hostname", name], done, timeout_ms=0)
        return ""

    # ---- Updates ----------------------------------------------------------------
    def _set_upd(self, **kw):
        self._upd.update(kw)
        self.updatesChanged.emit()

    @Slot()
    def checkStatus(self):
        if not self._atomic:
            self._set_upd(state="classic", text=tr("Updates kommen über die App „Software“."))
            return
        self._run.run(["rpm-ostree", "status", "--json"], self._on_status)

    def _on_status(self, code, out, _err):
        try:
            deps = json.loads(out).get("deployments", [])
        except ValueError:
            self._set_upd(state="unknown", text=tr("Der Update-Status konnte nicht gelesen werden."))
            return
        booted = next((d for d in deps if d.get("booted")), {})
        staged = next((d for d in deps if d.get("staged")), None)
        self._upd["version"] = booted.get("version", "")
        self._upd["previous"], self._upd["rollbackPending"] = frueherer_stand(deps)

        def chan(d):
            ref = (d or {}).get("container-image-reference", "") or ""
            return "" if not ref else ("test" if ref.endswith("-testing") else "stabil")
        self._upd["channel"] = chan(booted)
        # Bereits gewechselt, aber erst nach dem Neustart aktiv?
        pend = chan(staged) if staged else ""
        self._upd["pendingChannel"] = pend if pend and pend != self._upd["channel"] else ""
        try:
            self._upd["rolledBack"] = Path("/var/lib/creative-os/rolled-back").read_text().strip()
        except OSError:
            self._upd["rolledBack"] = ""
        if self._upd["rollbackPending"]:
            self._set_upd(state="reboot", text=tr("Der frühere Stand ist vorgemerkt – er ist nach dem nächsten Neustart aktiv."))
        elif staged and self._upd["pendingChannel"]:
            name = "Test" if self._upd["pendingChannel"] == "test" else tr("Stabil")
            self._set_upd(state="reboot", text=tr("Der Kanal „{name}“ ist vorbereitet – er wird beim nächsten Neustart aktiv.", name=name))
        elif staged and staged.get("checksum") and staged.get("checksum") == booted.get("checksum"):
            # Gleiche Version, nur andere Startparameter (z. B. Start-Logo) – kein Update, kein Neustart nötig
            self._set_upd(state="current", text=tr("Gibeon OS ist auf dem neuesten Stand."))
        elif staged:
            self._set_upd(state="reboot", text=tr("Ein Update ist bereit. Es wird beim nächsten Neustart aktiv."))
        else:
            self._set_upd(state="current", text=tr("Gibeon OS ist auf dem neuesten Stand."))

    @Slot()
    def checkUpdates(self):
        if not self._atomic:
            self.openSoftware()
            return
        self._set_upd(busy=True, text=tr("Suche nach Updates …"))

        def done(code, out, err):
            self._upd["busy"] = False
            if code == 77 or "No updates available" in out:
                self._set_upd(state="current", text=tr("Gibeon OS ist auf dem neuesten Stand."))
            elif code == 0:
                self._set_upd(state="available", text=tr("Ein Update ist verfügbar."))
            else:
                detail = (err.strip().splitlines() or [""])[-1][:160]
                if "authoriz" in detail.lower() or "polkit" in detail.lower() or "not allowed" in detail.lower():
                    text = tr("Für die Update-Suche fehlt noch die Berechtigung – sie kommt mit dem nächsten Update.")
                else:
                    text = tr("Die Update-Suche hat nicht geklappt.") + (f" ({detail})" if detail else
                                                                    tr(" Besteht eine Internetverbindung?"))
                self._set_upd(state="error", text=text)
        self._run.run(self._update_cmd("--check"), done, timeout_ms=0)

    # ---- Herunterladen mit Fortschritt ---------------------------------------------
    def _stream(self, args, done):
        """Startet ein Update-Programm und liest seine Ausgabe laufend mit (für den Balken).
        rpm-ostree meldet: „layers needed: 12 (1.2 GB)“, dann je Schicht „Fetching … done“."""
        p = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("LC_ALL", "C")
        env.insert("LANG", "C")
        p.setProcessEnvironment(env)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        st = {"buf": "", "out": [], "progress": UpdateProgress(_load_update_history()), "started": time.monotonic()}
        self._set_upd(progress=-1, progressText=tr("Warte auf dein Passwort …"))

        def show():
            state = st["progress"].state()
            if not st["out"]:
                return                                   # noch keine Ausgabe: Passwortabfrage läuft
            self._set_upd(progress=state["progress"], progressText=state["text"])

        def handle(line):
            st["out"].append(line)
            st["progress"].feed(line)
            show()

        def tick():
            st["progress"].sample(time.monotonic() - st["started"], read_rx_bytes(), read_wx_bytes())
            show()

        timer = QTimer(p)
        timer.setInterval(1000)
        timer.timeout.connect(tick)
        timer.start()
        tick()

        def read():
            st["buf"] += bytes(p.readAllStandardOutput()).decode("utf-8", "replace")
            parts = re.split(r"[\r\n]", st["buf"])
            st["buf"] = parts.pop()
            for line in parts:
                if line.strip():
                    handle(line.strip())

        def finished(code, status):
            timer.stop()
            read()
            if st["buf"].strip():
                handle(st["buf"].strip())
            if status != QProcess.ExitStatus.NormalExit:
                code = -1
            out = "\n".join(st["out"])
            if code == 0 and st["progress"].total:
                st["progress"].finish(time.monotonic() - st["started"])
                _save_update_history(st["progress"].history())
            self._set_upd(progress=100 if code == 0 else -1, progressText="")
            p.deleteLater()
            done(code, out, out)

        p.readyReadStandardOutput.connect(read)
        p.finished.connect(finished)
        p.start(args[0], list(args[1:]))

    def _download_done(self, code, _out, err):
        self._upd["busy"] = False
        if code == 75:                               # lief schon – dem laufenden Update zusehen
            self._attach_running()
        elif code == 0:
            self.checkStatus()
        elif code in (126, 127):
            self._set_upd(state="available", text=tr("Abgebrochen – das Update wurde nicht geladen."))
        else:
            detail = (err.strip().splitlines() or [""])[-1][:160]
            self._set_upd(state="error", text=tr("Das Update konnte nicht geladen werden.")
                          + (f" ({detail})" if detail else ""))

    @Slot()
    def downloadUpdate(self):
        if _running_update():
            self._attach_running()
            return
        self._set_upd(busy=True, text=tr("Update wird heruntergeladen – du kannst normal weiterarbeiten …"))
        self._stream(self._update_cmd(), self._download_done)

    def _attach_running(self):
        """Einem Update zusehen, das ohne dieses Fenster läuft (creative-update schreibt
        seine Ausgabe nach /run/creative-update/log)."""
        run = _running_update()
        if not run or self._upd.get("busy") or getattr(self, "_follow", None):
            return
        pid, kind, started = run
        self._set_upd(busy=True, progress=-1, progressText=tr("Lese den Fortschritt …"),
                      text=tr("Das automatische Update lädt gerade – du kannst normal weiterarbeiten …") if kind == "--auto"
                      else tr("Update wird heruntergeladen – du kannst normal weiterarbeiten …"))
        st = {"pos": 0, "buf": "", "out": [], "progress": UpdateProgress(_load_update_history()),
              "t0": time.monotonic() - max(0.0, time.time() - started)}
        timer = QTimer(self)
        timer.setInterval(1000)
        self._follow = timer

        def read_log():
            try:
                with open(UPDATE_RUN_DIR / "log", "rb") as fh:
                    fh.seek(st["pos"])
                    data = fh.read()
                    st["pos"] = fh.tell()
            except OSError:
                return
            st["buf"] += data.decode("utf-8", "replace")
            parts = re.split(r"[\r\n]", st["buf"])
            st["buf"] = parts.pop()
            for line in parts:
                if line.strip():
                    st["out"].append(line.strip())
                    st["progress"].feed(line.strip())

        def tick():
            read_log()
            st["progress"].sample(time.monotonic() - st["t0"], read_rx_bytes(), read_wx_bytes())
            if Path(f"/proc/{pid}").exists():
                state = st["progress"].state()
                if st["out"]:
                    self._set_upd(progress=state["progress"], progressText=state["text"])
                return
            timer.stop()
            timer.deleteLater()
            self._follow = None
            try:
                code = int((UPDATE_RUN_DIR / "result").read_text().strip())
            except (OSError, ValueError):
                code = 0 if any("systemctl reboot" in line for line in st["out"]) else 1
            if code == 0 and st["progress"].total:
                st["progress"].finish(time.monotonic() - st["t0"])
                _save_update_history(st["progress"].history())
            self._set_upd(progress=100 if code == 0 else -1, progressText="")
            out = "\n".join(st["out"])
            self._download_done(code, out, out)

        timer.timeout.connect(tick)
        timer.start()
        tick()

    @Slot(str)
    def setChannel(self, name):
        """Update-Kanal wechseln: „stabil“ (geprüft) oder „test“ (Vorabversionen)."""
        shown = self._upd.get("pendingChannel") or self._upd.get("channel")
        if name == shown or name not in ("stabil", "test") or self._upd.get("busy"):
            return
        self._set_upd(channelBusy=True, busy=True, wantChannel=name,
                      text=tr("Wechsle zu „") + ("Test" if name == "test" else tr("Stabil")) + tr("“ – die passende Version wird geladen …"))

        def done(code, _out, err):
            self._upd["busy"] = False
            self._upd["channelBusy"] = False
            self._upd["wantChannel"] = ""
            if code == 0:
                self.checkStatus()
            elif code in (126, 127):
                self._set_upd(text=tr("Abgebrochen – der Kanal bleibt, wie er ist."))
            else:
                detail = (err.strip().splitlines() or [""])[-1][:160]
                self._set_upd(state="error", text=tr("Der Kanal konnte nicht gewechselt werden.")
                              + (f" ({detail})" if detail else ""))
        self._stream(self._update_cmd("--channel", name), done)

    # ---- Auf einen früheren Stand zurückstellen -------------------------------------------
    @Slot()
    def rollback(self):
        """Den vorigen Stand (oder – wenn vorgemerkt – wieder den aktuellen) beim Neustart starten.
        rpm-ostree fragt dafür per polkit nach dem Passwort eines Administrators."""
        if not self._atomic or self._upd.get("rollbackBusy"):
            return
        self._set_upd(rollbackBusy=True, rollbackError="")

        def done(code, _out, err):
            self._set_upd(rollbackBusy=False)
            if code != 0:
                detail = (err.strip().splitlines() or [""])[-1][:160]
                if "Not authorized" in err or "dismissed" in err.lower():
                    detail = tr("Abgebrochen.")
                self._set_upd(rollbackError=tr("Das Zurückstellen hat nicht geklappt.") + (f" ({detail})" if detail else ""))
            self.checkStatus()

        def rollback(code=0, _out="", err=""):
            if code != 0:
                done(code, _out, err)
                return
            self._run.run(["rpm-ostree", "rollback"], done, timeout_ms=0)

        # Ein bereits geladenes Update würde sonst beim Neustart gestartet – erst wegräumen
        if self._upd.get("state") == "reboot" and not self._upd.get("rollbackPending"):
            self._run.run(["rpm-ostree", "cleanup", "--pending"], rollback, timeout_ms=0)
        else:
            rollback()

    @staticmethod
    def _update_cmd(*extra):
        """creative-update weicht bei IPv6-Problemen auf IPv4 aus (braucht dafür root → pkexec)."""
        if Path("/usr/bin/creative-update").exists() and shutil.which("pkexec"):
            return ["pkexec", "/usr/bin/creative-update", *extra]
        return ["rpm-ostree", "upgrade", *extra]

    # ---- Secure Boot: Treiber freischalten ----------------------------------------------
    sbChanged = Signal()

    @Slot()
    def refreshSecureBoot(self):
        def done(code, out, _err):
            try:
                self._sb = json.loads(out.strip().splitlines()[-1])
            except (ValueError, IndexError):
                pass
            self.sbChanged.emit()
        if Path("/usr/libexec/creative-secureboot").exists():
            self._run.run(["/usr/libexec/creative-secureboot", "status"], done)

    @Slot()
    def enrollSecureBoot(self):
        self._sb_msg = tr("Warte auf dein Passwort …")
        self.sbChanged.emit()

        def done(code, out, err):
            if code == 0:
                self._sb_msg = (tr("Vorgemerkt. Beim nächsten Neustart erscheint ein blauer Bildschirm: „Enroll MOK“ › „Continue“ › „Yes“ wählen, Passwort creative eingeben, dann „Reboot“."))
            elif code in (126, 127):
                self._sb_msg = tr("Abgebrochen.")
            else:
                self._sb_msg = tr("Das hat nicht geklappt: ") + ((err or out).strip().splitlines() or [""])[-1][:140]
            self.refreshSecureBoot()
        self._run.run(["pkexec", "/usr/libexec/creative-secureboot", "enroll"], done, timeout_ms=0)

    @Slot(str)
    def openUrl(self, url):
        if url.startswith("file://"):
            path = url[7:]
            if not spawn_detached(["creative-files", path]):
                spawn_detached(["xdg-open", path])
        else:
            spawn_detached(["xdg-open", url])

    @Slot()
    def reboot(self):
        spawn_detached(["systemctl", "reboot"])

    @Slot()
    def openSoftware(self):
        spawn_detached(["creative-software", "--updates"])

    def _set_message(self, text):
        self._message = text
        self.messageChanged.emit()

    info = Property("QVariantMap", lambda self: self._info, constant=True)
    hostName = Property(str, lambda self: self._host, notify=changed)
    updates = Property("QVariantMap", lambda self: dict(self._upd), notify=updatesChanged)
    secureBoot = Property("QVariantMap", lambda self: dict(self._sb), notify=sbChanged)
    secureBootMessage = Property(str, lambda self: self._sb_msg, notify=sbChanged)
    message = Property(str, lambda self: self._message, notify=messageChanged)
    changelog = Property("QVariantList", lambda self: load_changelog(), constant=True)
    impressum = Property("QVariantMap", lambda self: load_impressum(), constant=True)


UPDATE_RUN_DIR = Path("/run/creative-update")


def _running_update():
    """(PID, Art, Startzeit) eines laufenden creative-update – sonst None."""
    try:
        pid, kind, started = (UPDATE_RUN_DIR / "state").read_text().split()[:3]
        pid, started = int(pid), float(started)
    except (OSError, ValueError):
        return None
    return (pid, kind, started) if Path(f"/proc/{pid}").exists() else None


class PrinterListModel(QObject):
    """Alle Drucker (lpstat), Standarddrucker, Testseite."""
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._run = Runner(self, force_c_locale=True)
        self._printers = []
        self._default = ""
        self._available = shutil.which("lpstat") is not None
        self.refresh()

    @Slot()
    def refresh(self):
        self._run.run(["lpstat", "-d"], self._on_default)

    def _on_default(self, _code, out, _err):
        m = re.search(r"system default destination:\s*(\S+)", out)
        self._default = m.group(1) if m else ""
        self._run.run(["lpstat", "-p"], self._on_list)

    def _on_list(self, _code, out, _err):
        printers = []
        for line in out.splitlines():
            if not line.startswith("printer "):
                continue
            name = line.split()[1]
            state = tr("Ausgeschaltet oder gestört") if "disabled" in line else \
                    (tr("Druckt gerade") if "now printing" in line else tr("Bereit"))
            printers.append({"name": name, "label": name.replace("_", " "), "state": state,
                             "isDefault": name == self._default, "problem": "disabled" in line})
        printers.sort(key=lambda p: (not p["isDefault"], p["label"].casefold()))
        self._printers = printers
        self.changed.emit()

    @Slot(str)
    def setDefault(self, name):
        self._run.run(["lpoptions", "-d", name], lambda *_: self.refresh())

    @Slot(str)
    def testPage(self, name):
        for f in ("/usr/share/cups/data/testprint", "/usr/share/cups/data/default-testpage.pdf"):
            if Path(f).exists():
                self._run.run(["lp", "-d", name, f])
                return

    @Slot()
    def addPrinter(self):
        if not spawn_detached(["system-config-printer"]):
            spawn_detached(["xdg-open", "http://localhost:631/admin"])

    available = Property(bool, lambda self: self._available, constant=True)
    printers = Property("QVariantList", lambda self: self._printers, notify=changed)


IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".svg"}


class LookModel(QObject):
    """Hintergrundbild wählen (gilt sofort, die Taskleiste lädt es neu)."""
    changed = Signal()

    def __init__(self, builtin_dir, parent=None):
        super().__init__(parent)
        self._builtin = Path(builtin_dir)
        cfg = shell_config.load()
        self._current = cfg.get("wallpaper") or ""
        self._viz_on = bool(cfg.get("taskbarVisualizer", True))
        self._living = bool(cfg.get("livingWallpaper", True))
        self._viz_opacity = float(cfg.get("visualizerOpacity", 0.1))
        self._stats_on = bool(cfg.get("desktopStats", True))
        self._np_on = bool(cfg.get("taskbarNowPlaying", True))
        self._sort_use = bool(cfg.get("taskbarSortByUse", True))
        self._tray_pos = "taskleiste" if cfg.get("trayPosition") == "taskleiste" else "oben"
        self._sm_style = cfg.get("startMenuStyle", "kategorien")
        self._sm_quick = cfg.get("startMenuQuick", "symbole")
        if self._sm_quick not in ("symbole", "kacheln", "chips"):
            self._sm_quick = "symbole"
        if self._sm_style not in ("kategorien", "alphabet", "kacheln"):
            self._sm_style = "kategorien"
        self._login_sound = bool(cfg.get("loginSound", True))
        self._wall_anim = bool(cfg.get("wallpaperAnimated", True))
        self._gadgets = {}
        self._read_gadgets(cfg)
        # Gadgets können auch per Widgets umgeschaltet werden – Stand mitverfolgen
        cfg_dir = shell_config.config_dir()
        cfg_dir.mkdir(parents=True, exist_ok=True)
        self._cfg_watch = QFileSystemWatcher([str(cfg_dir)], self)
        self._cfg_watch.directoryChanged.connect(lambda *_: QTimer.singleShot(150, self._reload_gadgets))
        from creative_shell import look as _look
        self._design, self._accent = _look.read()
        self._colors = _look.read_colors()
        self._images = []
        self.refresh()

    @Slot()
    def refresh(self):
        images = []
        from creative_shell import look as _look
        default = _look.default_wallpaper(self._builtin.parent.parent)
        if default.exists():
            images.append({"path": "", "url": QUrl.fromLocalFile(str(default)).toString(),
                           "label": tr("Jupiter – Standard (bewegt)")})
        # Gibeon OS 5: „Jupiter“ ist Standard, „Aurora“ (Gibeon OS 4) bleibt wählbar;
        # dazu kommen die eigenen Bilder aus dem Ordner „Bilder“.
        for name, label in _look.SCENES:
            if name == _look.DEFAULT_SCENE:
                continue
            folder = _look.scene_dir(self._builtin.parent.parent, name)
            if folder is not None:
                images.append({"path": _look.SCENE_PREFIX + name, "url": QUrl.fromLocalFile(str(folder / "bild.svg")).toString(),
                               "label": label + " " + tr("(bewegt)")})
        home = Path.home()
        pics = home / "Bilder"
        if not pics.exists() and not pics.is_symlink():
            legacy = home / "Pictures"
            if legacy.is_dir() and not legacy.is_symlink():
                pics = legacy
            else:
                try:
                    pics.mkdir(exist_ok=True)
                except OSError:
                    pass
        if pics.is_dir() and not pics.is_symlink():
            # Nur Bilder direkt im Ordner „Bilder“ – keine Unterordner
            # (Bildschirmfotos, Fotoimporte usw. bleiben außen vor)
            files = []
            for f in pics.iterdir():
                if f.suffix.lower() not in IMAGE_EXT or f.is_symlink() or f.name.startswith("."):
                    continue
                try:
                    if f.is_file():
                        files.append((f.stat().st_mtime, f))
                except OSError:
                    continue
            files.sort(reverse=True)
            for _, f in files[:100]:
                images.append({"path": str(f), "url": QUrl.fromLocalFile(str(f)).toString(), "label": f.stem})
        self._images = images
        self.changed.emit()

    # ---- Lebendiger Hintergrund (Farben nach Tageszeit und Wetter; Schreibtisch übernimmt sofort) ----
    @Slot(bool)
    def setLivingWallpaper(self, on):
        self._living = bool(on)
        shell_config.set_value("livingWallpaper", self._living)
        self.changed.emit()

    # ---- Musik-Visualizer und Leistungsanzeige (Taskleiste übernimmt sofort) ----
    @Slot(bool)
    def setVisualizer(self, on):
        self._viz_on = bool(on)
        shell_config.set_value("taskbarVisualizer", self._viz_on)
        self.changed.emit()

    @Slot(float)
    def setVisualizerOpacity(self, value):
        self._viz_opacity = max(0.1, min(1.0, round(float(value), 2)))
        shell_config.set_value("visualizerOpacity", self._viz_opacity)
        self.changed.emit()

    @Slot(bool)
    def setDesktopStats(self, on):
        self._stats_on = bool(on)
        shell_config.set_value("desktopStats", self._stats_on)
        self.changed.emit()

    # ---- Startmenü: ausgeblendete Apps wieder anzeigen (über die laufende Shell) ----
    hiddenAppsChanged = Signal()

    def _get_hidden_apps(self):
        return getattr(self, "_hidden_apps", [])

    hiddenApps = Property("QVariantList", _get_hidden_apps, notify=hiddenAppsChanged)

    @Slot()
    def refreshHiddenApps(self):
        rows = []
        try:
            from PySide6.QtDBus import QDBusMessage
            bus = self._bus()
            reply = bus.call("hiddenStartApps") if bus.isValid() else None
            if reply is not None and reply.type() != QDBusMessage.MessageType.ErrorMessage and reply.arguments():
                rows = json.loads(reply.arguments()[0])
            else:
                # Shell läuft nicht: Namen aus den Einstellungen (ohne Prüfung, ob es die App noch gibt)
                rows = [{"desktopId": d, "name": d.removesuffix(".desktop"), "icon": ""}
                        for d in shell_config.load().get("hiddenStartApps", []) if isinstance(d, str)]
        except (ValueError, TypeError, ImportError):
            rows = []
        self._hidden_apps = rows
        self.hiddenAppsChanged.emit()

    @Slot(str)
    def showInStartMenu(self, desktop_id):
        from PySide6.QtDBus import QDBusMessage
        bus = self._bus()
        reply = bus.call("showInStartMenu", desktop_id) if bus.isValid() else None
        if reply is None or reply.type() == QDBusMessage.MessageType.ErrorMessage:
            hidden = [h for h in shell_config.load().get("hiddenStartApps", []) if h != desktop_id]
            shell_config.set_value("hiddenStartApps", hidden)
        self.refreshHiddenApps()

    # ---- Widgets (wie in Widgets): Stand und Schalter über die laufende Shell (D-Bus) ----
    GADGETS = {"weather": "desktopWidgetWeather", "rss": "desktopWidgetRSS",
               "kalender": "desktopWidgetCalendar", "boerse": "desktopWidgetStocks",
               "kino": "desktopWidgetMovies"}
    WIDGETS = ("shelf", "stats", "rss", "weather", "kalender", "boerse", "kino", "clock", "notes", "twitch", "ki", "uebersetzer", "viz")

    def _bus(self):
        from PySide6.QtDBus import QDBusConnection, QDBusInterface
        from creative_shell.dbus_service import PATH, SERVICE
        bus = QDBusInterface(SERVICE, PATH, SERVICE, QDBusConnection.sessionBus())
        bus.setTimeout(1500)
        return bus

    def _read_gadgets(self, cfg):
        new = {name: bool((cfg.get(key) or {}).get("enabled")) for name, key in self.GADGETS.items()}
        new["viz"] = bool(cfg.get("taskbarVisualizer", True))
        new["stats"] = bool(cfg.get("desktopStats", True))
        new["clockInstalled"] = False
        new["notesInstalled"] = False
        new["shell"] = False
        try:
            from PySide6.QtDBus import QDBusMessage
            bus = self._bus()
            reply = bus.call("widgetState") if bus.isValid() else None
            if reply is not None and reply.type() != QDBusMessage.MessageType.ErrorMessage and reply.arguments():
                state = json.loads(reply.arguments()[0])
                new.update({k: bool(state.get(k, False)) for k in self.WIDGETS})
                new["clockInstalled"] = bool(state.get("clockInstalled"))
                new["notesInstalled"] = bool(state.get("notesInstalled"))
                new["shell"] = True
        except (ValueError, TypeError, ImportError):
            pass
        changed = new != self._gadgets
        self._gadgets = new
        return changed

    def _reload_gadgets(self):
        if self._read_gadgets(shell_config.load()):
            self._viz_on = self._gadgets["viz"]
            self._stats_on = self._gadgets["stats"]
            self.changed.emit()

    @Slot(str, bool)
    def setGadget(self, name, on):
        if name not in self.WIDGETS:
            return
        on = bool(on)
        from PySide6.QtDBus import QDBusMessage
        bus = self._bus()
        reply = bus.call("setWidgetEnabled", name, on) if bus.isValid() else None
        ok = reply is not None and reply.type() != QDBusMessage.MessageType.ErrorMessage
        if not ok and name in self.GADGETS:
            # Shell läuft gerade nicht: direkt in die Einstellungen schreiben
            key = self.GADGETS[name]
            data = dict(shell_config.load().get(key) or {})
            data["enabled"] = on
            shell_config.set_value(key, data)
        elif not ok and name == "viz":
            shell_config.set_value("taskbarVisualizer", on)
        elif not ok and name == "stats":
            shell_config.set_value("desktopStats", on)
        self._gadgets[name] = on
        if name == "viz":
            self._viz_on = on
        if name == "stats":
            self._stats_on = on
        self.changed.emit()

    @Slot()
    def openWidgets(self):
        spawn_detached(["creative-widgets"])

    @Slot(bool)
    def setWallpaperAnimated(self, on):
        self._wall_anim = bool(on)
        shell_config.set_value("wallpaperAnimated", self._wall_anim)
        self.changed.emit()

    @Slot(bool)
    def setLoginSound(self, on):
        self._login_sound = bool(on)
        shell_config.set_value("loginSound", self._login_sound)
        self.changed.emit()

    @Slot()
    def testLoginSound(self):
        from creative_shell.loginsound import player, sound_file
        path, program = sound_file(), player()
        if path and program:
            spawn_detached([program, "-f", path] if program == "canberra-gtk-play" else [program, path])

    @Slot(str)
    def setStartMenuStyle(self, style):
        """Startmenü: nach Kategorien (Standard), alphabetisch (A–Z) oder Kacheln mit Kategorie-Leiste."""
        if style in ("kategorien", "alphabet", "kacheln"):
            self._sm_style = style
            shell_config.set_value("startMenuStyle", style)
            self.changed.emit()

    @Slot(str)
    def setStartMenuQuick(self, style):
        """Schnellstart unter der Suche (Dateien, Terminal, Systemsteuerung, Software): Symbole, Kacheln oder Chips."""
        if style in ("symbole", "kacheln", "chips"):
            self._sm_quick = style
            shell_config.set_value("startMenuQuick", style)
            self.changed.emit()

    @Slot(bool)
    def setSortByUse(self, on):
        """Taskleiste nach Nutzung sortieren – greift beim nächsten Anmelden."""
        self._sort_use = bool(on)
        shell_config.set_value("taskbarSortByUse", self._sort_use)
        self.changed.emit()

    @Slot(bool)
    def setNowPlaying(self, on):
        self._np_on = bool(on)
        shell_config.set_value("taskbarNowPlaying", self._np_on)
        self.changed.emit()

    @Slot(str)
    def setTrayPosition(self, pos):
        """Systemtray oben links („oben“) oder in der Taskleiste vor der Uhr („taskleiste“)."""
        self._tray_pos = "taskleiste" if pos == "taskleiste" else "oben"
        shell_config.set_value("trayPosition", self._tray_pos)
        self.changed.emit()

    @Slot(str)
    def setWallpaper(self, path):
        if path and not any(image["path"] == path for image in self._images):
            return
        if not shell_config.set_value("wallpaper", path):
            return
        self._current = path
        self.changed.emit()

    # ---- Design (Graphit/Porzellan) und Akzentfarbe ------------------------------
    @Slot(str)
    def setDesign(self, name):
        self._apply_look(design=name)

    @Slot(str)
    def setAccent(self, name):
        self._apply_look(accent=name)

    def _apply_look(self, design=None, accent=None):
        from creative_shell import look as _look
        new = _look.write(design, accent)
        if new == (self._design, self._accent):
            return
        self._design, self._accent = new
        self.changed.emit()
        _look.apply_system()           # GTK-, KDE- und Terminal-Farben, Bildschirmsperre
        # Anmeldebildschirm (läuft vor der Anmeldung): Design systemweit merken
        spawn_detached(["pkexec", "/usr/libexec/creative-login-look", *new])
        # Taskleiste lädt sich selbst neu; dieses Fenster startet mit dem neuen Design neu
        spawn_detached(["creative-settings", "--page", "look"])
        QTimer.singleShot(600, QCoreApplication.quit)

    # ---- Eigene Farben: Fenster, Startmenü, Deckkraft des Startmenüs ---------------
    def _set_colors(self, **values):
        from creative_shell import look as _look
        before = self._colors
        self._colors = _look.write_colors(**values)
        if self._colors == before:
            return
        self.changed.emit()             # die Taskleiste lädt sich selbst neu (look.conf geändert)
        if self._colors["accentTint"] != before["accentTint"]:
            _look.apply_system()        # Fensterrahmen, KDE-, GTK- und Terminal-Farben
            # dieses Fenster mit den neuen Farben neu öffnen
            spawn_detached(["creative-settings", "--page", "look"])
            QTimer.singleShot(600, QCoreApplication.quit)

    @Slot(bool)
    def setAccentTint(self, on):
        self._set_colors(accentTint=1 if on else 0)

    @Slot(int)
    def setMenuOpacity(self, value):
        self._set_colors(menuOpacity=max(10, min(100, value)) if value else 0)

    accentTint = Property(bool, lambda self: bool(self._colors["accentTint"]), notify=changed)
    menuOpacity = Property(int, lambda self: self._colors["menuOpacity"], notify=changed)
    design = Property(str, lambda self: self._design, notify=changed)
    accent = Property(str, lambda self: self._accent, notify=changed)
    images = Property("QVariantList", lambda self: self._images, notify=changed)
    visualizer = Property(bool, lambda self: self._viz_on, notify=changed)
    livingWallpaper = Property(bool, lambda self: self._living, notify=changed)
    visualizerOpacity = Property(float, lambda self: self._viz_opacity, notify=changed)
    desktopStats = Property(bool, lambda self: self._stats_on, notify=changed)
    nowPlaying = Property(bool, lambda self: self._np_on, notify=changed)
    sortByUse = Property(bool, lambda self: self._sort_use, notify=changed)
    trayPosition = Property(str, lambda self: self._tray_pos, notify=changed)
    startMenuStyle = Property(str, lambda self: self._sm_style, notify=changed)
    startMenuQuick = Property(str, lambda self: self._sm_quick, notify=changed)
    widgets = Property("QVariantMap", lambda self: dict(self._gadgets), notify=changed)
    loginSound = Property(bool, lambda self: self._login_sound, notify=changed)
    wallpaperAnimated = Property(bool, lambda self: self._wall_anim, notify=changed)
    current = Property(str, lambda self: self._current, notify=changed)
