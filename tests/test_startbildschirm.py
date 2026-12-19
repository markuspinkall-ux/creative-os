"""Startbildschirm (Plymouth): Rakete muss sofort erscheinen, auch mit NVIDIA.

Ohne UseSimpledrm wartet Plymouth bis zu 8 s auf den „richtigen“ Grafiktreiber.
NVIDIA kommt erst nach dem Wechsel ins System – kurz bevor Plymouth endet –,
der Bildschirm blieb deshalb den ganzen Start über schwarz.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CF = (ROOT / "image" / "Containerfile").read_text(encoding="utf-8")


def _plymouth_block():
    start = CF.index("plymouth-set-default-theme creative")
    return CF[start:CF.index("10-creative-splash.toml", start)]


def test_simpledrm_vor_dracut():
    block = _plymouth_block()
    assert "UseSimpledrm=1" in block
    assert block.index("UseSimpledrm=1") < block.index("dracut ")


def test_kernelparameter():
    assert '"plymouth.use-simpledrm"' in CF
    qb = (ROOT / "image" / "quiet-boot" / "creative-quiet-boot").read_text(encoding="utf-8")
    assert "plymouth.use-simpledrm" in qb.split('args="', 1)[1].split('"', 1)[0]


def test_aurora_startbildschirm():
    """Ein Thema für alle: Skript-Thema mit Hintergrund, Wellen, G im Glaskreis und Ladering."""
    ply = ROOT / "image" / "plymouth" / "gibeon"
    for f in ("creative.plymouth", "creative.script", "hintergrund.png", "wellen-a.png", "wellen-b.png",
              "logo.png", "glanz.png", "ring-00.png", "ring-48.png"):
        assert (ply / f).is_file(), f
    assert "ModuleName=script" in (ply / "creative.plymouth").read_text(encoding="utf-8")
    skript = (ply / "creative.script").read_text(encoding="utf-8")
    for teil in ("SetBootProgressFunction", "SetRefreshFunction", "SetDisplayPasswordFunction", "wellen-a.png"):
        assert teil in skript, teil
    # keine Lade-Meldungen („Started …“) auf dem Startbildschirm
    assert "SetUpdateStatusFunction(keine_meldung)" in skript and "SetMessageFunction(keine_meldung)" in skript
    assert "plymouth-plugin-script" in CF and "creative.script" in CF
    assert CF.index("plymouth-set-default-theme creative") < CF.index("dracut --no-hostonly")
    qb = (ROOT / "image" / "quiet-boot" / "creative-quiet-boot").read_text(encoding="utf-8")
    assert 'want=""' in qb and "creative-$accent" not in qb
    look = (ROOT / "login" / "creative-login-look").read_text(encoding="utf-8")
    assert "creative-quiet-boot.service" in look
