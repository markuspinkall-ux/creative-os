"""Fortnite / Easy Anti-Cheat: kexec muss per Startparameter gesperrt sein, IOMMU an."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_startparameter():
    toml = (ROOT / "image/anticheat/20-gibeon-anticheat.toml").read_text(encoding="utf-8")
    boot = (ROOT / "image/quiet-boot/creative-quiet-boot").read_text(encoding="utf-8")
    for arg in ("sysctl.kernel.kexec_load_disabled=1", "intel_iommu=on", "iommu.passthrough=0"):
        assert f'"{arg}"' in toml and arg in boot


def test_kein_passthrough():
    toml = (ROOT / "image/anticheat/20-gibeon-anticheat.toml").read_text(encoding="utf-8")
    boot = (ROOT / "image/quiet-boot/creative-quiet-boot").read_text(encoding="utf-8")
    assert '"iommu=pt"' not in toml and "|iommu=pt)" in boot
