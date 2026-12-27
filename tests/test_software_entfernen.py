"""Systemsteuerung › Software entfernen: Flatpak-Apps und zusätzliche Systempakete lesen."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _modul():
    src = (ROOT / "settings/creative_settings/software_entfernen.py").read_text(encoding="utf-8")
    src = src.split("\nclass ")[0].replace("from PySide6.QtCore import Property, QObject, QProcess, QUrl, Signal, Slot", "")
    ns = {"QUrl": type("U", (), {"fromLocalFile": staticmethod(lambda p: type("X", (), {"toString": lambda s: "file://" + p})())})}
    exec(compile(src, "software_entfernen", "exec"), ns)
    return ns


def test_flatpak_liste():
    ns = _modul()
    rows = ns["flatpak_rows"]("com.discordapp.Discord\tDiscord\t0.0.80\tuser\t312,4 MB\norg.gimp.GIMP\tGIMP\t3.0.6\tsystem\t421 MB\n\n")
    assert [(r["id"], r["scope"], r["kind"]) for r in rows] == [("com.discordapp.Discord", "user", "flatpak"),
                                                                ("org.gimp.GIMP", "system", "flatpak")]
    assert rows[0]["size"] == "312,4 MB" and "nur für dich" in rows[0]["source"]


def test_systempakete():
    ns = _modul()
    status = {"deployments": [
        {"booted": True, "timestamp": 10, "requested-packages": ["htop", "nmap"]},
        {"booted": False, "timestamp": 20, "requested-packages": ["htop"]},     # schon entfernt, wartet auf Neustart
    ]}
    rows = ns["paket_rows"](json.dumps(status))
    assert [r["id"] for r in rows] == ["htop"]
    assert ns["paket_rows"]("kaputt") == []


def test_seite_eingebunden():
    main = (ROOT / "settings/creative_settings/qml/Main.qml").read_text(encoding="utf-8")
    assert 'key: "software-entfernen"' in main and 'file: "RemovePage.qml"' in main
    page = (ROOT / "settings/creative_settings/qml/pages/RemovePage.qml").read_text(encoding="utf-8")
    assert "softwareRemoval.remove(" in page and "ConfirmDialog" in page


def _desktop(ordner, name, exec_line, extra=""):
    p = ordner / f"{name}.desktop"
    p.write_text(f"[Desktop Entry]\nType=Application\nName={name}\nExec={exec_line}\n{extra}", encoding="utf-8")
    return p


def test_eigene_programme(tmp_path):
    ns = _modul()
    home = tmp_path / "home"
    apps = home / ".local/share/applications"
    apps.mkdir(parents=True)
    (home / "Apps").mkdir()
    (home / "Apps/RecompLauncher.AppImage").write_text("x")
    conv = home / ".local/share/creative-converter"
    conv.mkdir(parents=True)
    (conv / "creative-converter").write_text("x")
    _desktop(apps, "recomp-launcher", f"{home}/Apps/RecompLauncher.AppImage %U")
    _desktop(apps, "creative-converter", f"{conv}/creative-converter")
    _desktop(apps, "celtic-gods", "creative-browser --app=https://example.org/celtic")
    _desktop(apps, "versteckt", "true", "NoDisplay=true\n")
    systemdir = tmp_path / "system"
    systemdir.mkdir()
    _desktop(systemdir, "org.kde.dolphin", "dolphin")
    _desktop(apps, "org.kde.dolphin", "dolphin")                    # Anpassung eines Systemprogramms
    rows = ns["eigene_rows"](apps, [systemdir], home)
    namen = {r["name"]: r for r in rows}
    assert set(namen) == {"recomp-launcher", "creative-converter", "celtic-gods"}
    assert namen["recomp-launcher"]["files"].endswith("Apps/RecompLauncher.AppImage")
    assert namen["creative-converter"]["files"] == str(conv)        # ganzer eigener Ordner
    assert namen["celtic-gods"]["files"] == "" and "Verknüpfung" in namen["celtic-gods"]["source"]


def test_nichts_ausserhalb_oder_geschuetzt(tmp_path):
    ns = _modul()
    home = tmp_path / "home"
    (home / ".local/bin").mkdir(parents=True)
    pd = ns["programm_dateien"]
    assert pd("/usr/bin/flatpak run org.x", home) is None              # System bleibt
    assert pd(f"{home}/.local/bin/meinskript", home) == home / ".local/bin/meinskript"   # nur die Datei
    assert pd(f"env A=1 {home}/spiel.sh", home) is None               # direkt im persönlichen Ordner: nur Eintrag
    assert pd(f"{home}/Spiele/Mein Spiel/bin/start", home) is None      # fremder Ordner: nicht anfassen
    assert pd(f"{home}/Apps/Spiel/bin/start", home) == home / "Apps/Spiel"


def test_flatpak_datei_per_doppelklick():
    root = Path(__file__).resolve().parents[1]
    d = (root / "software/creative-software.desktop").read_text(encoding="utf-8")
    assert "Exec=creative-software %f" in d and "MimeType=application/vnd.flatpak;application/vnd.flatpak.ref;" in d
    m = (root / "media/mimeapps.list").read_text(encoding="utf-8")
    assert "application/vnd.flatpak=creative-software.desktop" in m
    s = (root / "software/creative-software").read_text(encoding="utf-8")
    assert "def paket_art(pfad):" in s and "window.open_package(os.path.abspath(pakete[0]))" in s


def test_desktop_und_dateien_oeffnen_flatpak_mit_software():
    root = Path(__file__).resolve().parents[1]
    for datei in ("shell/creative_shell/desktop.py", "files/creative_files/backend.py"):
        s = (root / datei).read_text(encoding="utf-8")
        assert 'endswith((".flatpak", ".flatpakref"))' in s and '["creative-software", str(pfad)]' in s, datei
