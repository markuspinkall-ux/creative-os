"""Übersetzer-Widget: Paketverzeichnis, Wege über Englisch, sicheres Entpacken, Einbindung."""

import importlib.util
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("uebersetzer_kern", ROOT / "shell/creative_shell/uebersetzer_kern.py")
kern = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kern)


def test_paketverzeichnis_wird_gelesen():
    data = [
        {"type": "translate", "from_code": "de", "to_code": "en", "package_version": "1.0",
         "links": ["https://example.org/de_en-1_0.argosmodel"], "from_name": "German", "to_name": "English"},
        {"type": "translate", "from_code": "de", "to_code": "en", "package_version": "1.2",
         "links": ["https://example.org/de_en-1_2.argosmodel"]},
        {"type": "translate", "from_code": "en", "to_code": "fr", "links": ["http://unsicher.example/x"]},
        {"type": "sbd", "from_code": "en", "to_code": "en", "links": ["https://example.org/sbd"]},
        {"from_code": "../x", "to_code": "en", "links": ["https://example.org/boese"]},
        "kein Objekt",
    ]
    index = kern.parse_index(data)
    assert set(index) == {("de", "en")}
    assert index[("de", "en")]["url"].endswith("1_2.argosmodel")      # neueste Version gewinnt
    assert kern.parse_index({"kaputt": True}) == {}


def test_wege_direkt_und_ueber_englisch():
    pairs = {("de", "en"), ("en", "de"), ("en", "fr"), ("fr", "en")}
    assert kern.route("de", "en", pairs) == [("de", "en")]
    assert kern.route("de", "fr", pairs) == [("de", "en"), ("en", "fr")]
    assert kern.route("fr", "de", pairs) == [("fr", "en"), ("en", "de")]
    assert kern.route("de", "it", pairs) == []
    assert kern.route("de", "de", pairs) == []
    assert kern.languages(pairs)[:2] == ["de", "en"]
    assert "fr" in kern.languages(pairs)
    # nur eine Richtung geladen: Sprache ist noch nicht nutzbar
    assert "es" not in kern.languages(pairs | {("en", "es")})


def _paket(path, entries):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in entries.items():
            z.writestr(name, data)


def test_sicheres_entpacken(tmp_path):
    good = tmp_path / "gut.zip"
    _paket(good, {"translate-de_en-1_0/model/model.bin": b"x", "translate-de_en-1_0/sentencepiece.model": b"s",
                  "translate-de_en-1_0/README.md": "Lizenz"})
    target = tmp_path / "de_en"
    kern.safe_extract(good, target)
    assert (target / "model/model.bin").read_bytes() == b"x"
    assert (target / "sentencepiece.model").exists()

    evil = tmp_path / "boese.zip"
    _paket(evil, {"p/model/model.bin": b"x", "p/sentencepiece.model": b"s", "p/../../ausbruch.txt": b"!"})
    with pytest.raises(ValueError):
        kern.safe_extract(evil, tmp_path / "boese")
    assert not (tmp_path.parent / "ausbruch.txt").exists()

    other = tmp_path / "anders.zip"
    _paket(other, {"p/model/model.bin": b"x", "p/vocab.txt": b"b"})     # weder SentencePiece noch BPE
    with pytest.raises(ValueError):
        kern.safe_extract(other, tmp_path / "anders")
    assert not (tmp_path / "anders").exists()


def test_installierte_paare(tmp_path, monkeypatch):
    monkeypatch.setattr(kern, "DATA", tmp_path)
    for name in ("de_en", "en_de", "halb_fertig"):
        d = tmp_path / "pakete" / name
        (d / "model").mkdir(parents=True)
        if name != "halb_fertig":
            (d / "sentencepiece.model").write_bytes(b"s")
    assert kern.installed_pairs() == {("de", "en"), ("en", "de")}


def test_saetze_werden_getrennt():
    assert kern.SATZ.split("Hallo Welt. Wie geht es dir? Gut!") == ["Hallo Welt.", "Wie geht es dir?", "Gut!"]
    assert kern.SATZ.split("Das kostet 3.50 Euro.") == ["Das kostet 3.50 Euro."]


def test_widget_ist_ueberall_eingebunden():
    main = (ROOT / "shell/creative_shell/__main__.py").read_text(encoding="utf-8")
    assert '"uebersetzer": Uebersetzer()' in main and '"uebersetzer")' in main
    assert '"uebersetzer"' in (ROOT / "shell/creative_shell/dbus_service.py").read_text(encoding="utf-8")
    assert '"uebersetzer"' in (ROOT / "settings/creative_settings/system.py").read_text(encoding="utf-8")
    assert 'k: "uebersetzer"' in (ROOT / "settings/creative_settings/qml/pages/LookPage.qml").read_text(encoding="utf-8")
    assert '"uebersetzer"' in (ROOT / "shell/creative_shell/widgets_app.py").read_text(encoding="utf-8")
    wall = (ROOT / "shell/creative_shell/qml/surfaces/Wallpaper.qml").read_text(encoding="utf-8")
    assert "UebersetzerCard" in wall and "uebersetzer.setPos" in wall
    for d in ("icons", "icons-light"):
        assert (ROOT / "shell/creative_shell/qml/Creative" / d / "translate.svg").exists()
    cf = (ROOT / "image/Containerfile").read_text(encoding="utf-8")
    assert "/usr/lib/gibeon-uebersetzer/vendor" in cf and "ctranslate2" in cf


def test_bpe_pakete_werden_angenommen(tmp_path):
    """Die meisten neueren Argos-Pakete nutzen BPE (bpe.model) statt SentencePiece."""
    archive = tmp_path / "en_fr.argosmodel"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("translate-en_fr-1_9/model/model.bin", "x")
        z.writestr("translate-en_fr-1_9/bpe.model", "#version: 0.2\nT h\nTh e</w>\n")
    target = tmp_path / "pakete" / "en_fr"
    target.parent.mkdir()
    kern.safe_extract(archive, target)
    assert kern.tokenizer_file(target).name == "bpe.model"


def test_bpe_zerlegen_und_zusammensetzen(tmp_path):
    pytest.importorskip("sacremoses")
    pytest.importorskip("subword_nmt.apply_bpe")
    codes = tmp_path / "bpe.model"
    codes.write_text("#version: 0.2\nT h\nTh e</w>\n", encoding="utf-8")
    tok = kern.BPETokenizer(codes, "en", "es")
    assert tok.encode("The house!")[0] == "The"
    assert tok.decode(["La", "ca@@", "sa", "!"]) == "La casa!"


def test_versionen_als_zahlen():
    assert kern.version_key("1.11") > kern.version_key("1.9")
    assert kern.version_key("1.9.6") > kern.version_key("1.9")


def test_alle_argos_sprachen_haben_namen():
    for code in ("pb", "sw", "zt", "ky"):
        assert code in kern.NAMEN
