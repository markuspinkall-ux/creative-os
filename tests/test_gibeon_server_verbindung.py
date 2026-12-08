"""Gibeon OS ↔ Gibeon OS Server: finden, Freigaben lesen, einhängen (ohne Netz, mit falschen Programmen)."""
import json
import os
import stat
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shell"))
from creative_shell import gibeon_server as gs  # noqa: E402


def test_avahi_ausgabe():
    text = ("+;eth0;IPv4;Gibeon\\032OS\\032Server\\032auf\\032imac;_gibeon-center._tcp;local\n"
            "=;eth0;IPv4;Gibeon\\032OS\\032Server\\032auf\\032imac;_gibeon-center._tcp;local;imac.local;192.168.4.20;8770;\n"
            "=;eth0;IPv6;Gibeon\\032OS\\032Server\\032auf\\032imac;_gibeon-center._tcp;local;imac.local;fe80::1;8770;\n")
    assert gs.parse_avahi(text) == [{"name": "Gibeon OS Server auf imac", "host": "imac.local", "adresse": "192.168.4.20"}]


def test_smbclient_ausgabe():
    text = "Disk|fotos|Urlaub\nDisk|dokumente|\nIPC|IPC$|IPC Service\nDisk|Böse Name|\nWorkgroup|WORKGROUP|\n"
    assert gs.parse_smbclient(text) == ["dokumente", "fotos"]


def _fake(tmp_path, name, body):
    p = tmp_path / "bin" / name
    p.parent.mkdir(exist_ok=True)
    p.write_text("#!/bin/sh\n" + body)
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return p


@pytest.fixture
def umgebung(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:{os.environ['PATH']}")
    (tmp_path / "run" / "gvfs").mkdir(parents=True)
    # Schlüsselbund im Dateisystem nachgebaut
    _fake(tmp_path, "secret-tool", f'''f={tmp_path}/keyring
case "$1" in store) cat > "$f" ;; lookup) cat "$f" 2>/dev/null ;; clear) rm -f "$f" ;; esac
''')
    return tmp_path


def test_verbinden_einhaengen_trennen(umgebung):
    t = umgebung
    # smbclient: nur mit dem richtigen Passwort (kommt über $PASSWD, nicht auf der Befehlszeile)
    _fake(t, "smbclient", '''[ "$PASSWD" = "geheim123" ] || { echo "session setup failed: NT_STATUS_LOGON_FAILURE"; exit 1; }
printf 'Disk|fotos|Urlaub\\nDisk|dokumente|\\nIPC|IPC$|\\n'
''')
    with pytest.raises(gs.ServerFehler, match="Passwort"):
        gs.verbinden("imac.local", "familie", "falsch")
    assert gs.verbindung() == {}
    assert gs.verbinden("imac.local", "familie", "geheim123") == ["dokumente", "fotos"]
    cfg = json.loads((t / "cfg/gibeon-server/verbindung.json").read_text())
    assert cfg == {"host": "imac.local", "benutzer": "familie", "freigaben": ["dokumente", "fotos"]}
    assert "geheim123" not in json.dumps(cfg)                       # Passwort nur im Schlüsselbund
    assert gs.passwort("imac.local", "familie") == "geheim123"

    # gio: erst Benutzer, dann Domäne, dann Passwort; legt den gvfs-Ordner an
    _fake(t, "gio", f'''[ "$1" = mount ] || exit 1
if [ "$2" = -u ]; then rm -rf "{t}/run/gvfs/smb-share:server=imac.local,share=fotos"; exit 0; fi
read user; read dom; read pw
[ "$user $dom $pw" = "familie WORKGROUP geheim123" ] || exit 2
[ "$2" = "smb://imac.local/fotos" ] || exit 3
mkdir -p "{t}/run/gvfs/smb-share:server=imac.local,share=fotos"
''')
    assert gs.pfad("fotos") is None
    ziel = gs.einhaengen("fotos")
    assert ziel.endswith("smb-share:server=imac.local,share=fotos")
    assert gs.pfad("fotos") == ziel
    with pytest.raises(gs.ServerFehler):
        gs.einhaengen("nicht-freigegeben")
    gs.trennen()
    assert gs.pfad("fotos") is None
    assert gs.verbindung() == {}
    assert gs.passwort("imac.local", "familie") == ""


def test_ungueltige_eingaben(umgebung):
    for host, user, pw in (("", "familie", "x"), ("imac.local; rm", "familie", "x"),
                           ("imac.local", "Familie", "x"), ("imac.local", "familie", "")):
        with pytest.raises(gs.ServerFehler):
            gs.verbinden(host, user, pw)


def test_dateibrowser_zeigt_freigaben(umgebung, monkeypatch):
    pytest.importorskip("PySide6")
    (umgebung / "cfg/gibeon-server").mkdir(parents=True)
    (umgebung / "cfg/gibeon-server/verbindung.json").write_text(
        json.dumps({"host": "imac.local", "benutzer": "familie", "freigaben": ["fotos"]}))
    sys.path.insert(0, str(ROOT / "files"))
    from creative_files.backend import FileManager
    drives = FileManager._server_drives()
    assert drives[0]["name"] == "fotos" and drives[0]["server"] and not drives[0]["mounted"]
