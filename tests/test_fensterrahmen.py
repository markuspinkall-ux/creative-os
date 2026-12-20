"""Fensterrahmen im Aurora-Look: keine dunklen Graphit-Rahmen mehr aus alten Einstellungen."""
import configparser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _ini(path):
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    cp.read(path, encoding="utf-8")
    return cp


def test_system_kdeglobals_ist_aurora():
    kg, au = _ini(ROOT / "theme/kdeglobals"), _ini(ROOT / "theme/CreativeAurora.colors")
    assert kg["General"]["ColorScheme"] == "CreativeAurora"
    assert kg["WM"]["activeBackground"] == au["WM"]["activeBackground"] == "232,234,241"
    assert kg["Colors:Header"]["BackgroundNormal"] == au["Colors:Header"]["BackgroundNormal"]


def test_anmeldung_entfernt_keine_rahmenfarben_mehr():
    tu = (ROOT / "theme/apps/creative-theme-user").read_text(encoding="utf-8")
    assert "design=porzellan" in tu and 're.compile(r"^(WM)$")' not in tu
    la = (ROOT / "theme/apps/creative-look-apply").read_text(encoding="utf-8")
    assert "activeBackground" in la and "org.kde.KWin.reloadConfig" in la
