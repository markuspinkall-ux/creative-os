"""Sprachen von Gibeon OS (Deutsch/Englisch): Kataloge vollständig, Platzhalter stimmen, Python-Hilfe."""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EN = json.loads((ROOT / "i18n" / "en.json").read_text(encoding="utf-8"))


def test_alle_texte_uebersetzt():
    out = subprocess.run([sys.executable, str(ROOT / "tools" / "i18n.py"), "--streng"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout


def test_qml_katalog_aktuell():
    js = (ROOT / "shell/creative_shell/qml/Creative/I18nData.js").read_text(encoding="utf-8")
    data = json.loads(js.split("var data = ", 1)[1].rstrip().rstrip(";"))
    assert data["en"] == EN, "I18nData.js veraltet – python3 tools/i18n.py --js"


def test_platzhalter_und_leerzeichen():
    for de, en in EN.items():
        assert en.strip() or de.strip() == "", de
        assert sorted(re.findall(r"%\d", de)) == sorted(re.findall(r"%\d", en)), de
        assert sorted(re.findall(r"\{\w+\}", de)) == sorted(re.findall(r"\{\w+\}", en)), de
        # Satzbausteine: führende/folgende Leerzeichen müssen erhalten bleiben
        assert (de[:1] == " ") == (en[:1] == " "), de
        assert (de[-1:] == " ") == (en[-1:] == " "), de


def test_python_hilfe(monkeypatch):
    spec = importlib.util.spec_from_file_location("gibeon_i18n", ROOT / "dialogs" / "gibeon_i18n.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    monkeypatch.setattr(g, "DIRS", [ROOT / "i18n"])
    for var in ("GIBEON_LANG", "LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LANG", "de_DE.UTF-8")
    assert g.lang() == "de" and g.tr("Abbrechen") == "Abbrechen"
    monkeypatch.setenv("LANG", "en_GB.UTF-8")
    g._cache.clear()
    assert g.lang() == "en" and g.tr("Abbrechen") == "Cancel"
    monkeypatch.setenv("LANG", "pl_PL.UTF-8")          # andere Sprachen → Englisch
    assert g.lang() == "en"
    monkeypatch.setattr(g, "_fallback", lambda: "")
    monkeypatch.setenv("LANG", "C.UTF-8")              # ohne Gebietsschema → Deutsch
    assert g.lang() == "de"


def test_python_hilfe_ohne_umgebung(monkeypatch, tmp_path):
    """Hilfsprogramme über pkexec haben keine Sprache in der Umgebung: Wahl des Kontos zählt."""
    spec = importlib.util.spec_from_file_location("gibeon_i18n", ROOT / "dialogs" / "gibeon_i18n.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    for var in ("GIBEON_LANG", "LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG", "SUDO_UID"):
        monkeypatch.delenv(var, raising=False)
    (tmp_path / ".config" / "gibeon").mkdir(parents=True)
    (tmp_path / ".config" / "gibeon" / "sprache").write_text("en\n")
    import pwd
    monkeypatch.setattr(pwd, "getpwuid", lambda uid: type("P", (), {"pw_dir": str(tmp_path)})())
    monkeypatch.setenv("PKEXEC_UID", "1000")
    assert g.lang() == "en"


def test_installer_sprache():
    sys.path.insert(0, str(ROOT / "installer"))
    from creative_installer import plan
    assert set(plan.LOCALES) == {"de", "en"}
    cfg = {"disk": "/dev/sda", "fullName": "Jane Example", "userName": "jane", "password": "geheim12",
           "hostName": "gibeon", "keyboard": "Englisch (UK)", "lang": "en", "timezone": "Europe/London"}
    ks = plan.kickstart(cfg, "$6$x")
    assert "lang en_GB.UTF-8" in ks and "timezone Europe/London" in ks
    assert plan.validate(dict(cfg, lang="xx"), []) != ""
    for name in plan.KEYBOARDS:
        assert name in EN, f"Tastatur „{name}“ ohne englischen Namen"


def test_desktop_dateien_englisch():
    names = []
    for path in ROOT.rglob("*.desktop"):
        if ".git" in path.parts or "metadata.desktop" == path.name:
            continue
        text = path.read_text(encoding="utf-8")
        m = re.search(r"^Name=(.+)$", text, re.M)
        if m and re.search(r"[äöüÄÖÜß]|Taschenrechner|Dateien|Systemsteuerung|Taskmanager|Magazin|KI-", m.group(1)):
            names.append((path, "Name[en]=" in text))
    missing = [str(p.relative_to(ROOT)) for p, ok in names if not ok]
    assert not missing, missing
