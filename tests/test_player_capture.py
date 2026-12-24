"""Capture ist ein Bereich im Player (wie Podcasts) – keine eigene App mehr."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_bereich_im_player():
    main = (ROOT / "media" / "creative_media" / "qml" / "Main.qml").read_text(encoding="utf-8")
    assert '{ key: "capture", label: I18n.tr("Capture"), icon: "capture" }' in main
    assert "CaptureView {" in main and "normalParent: content" in main
    py = (ROOT / "media" / "creative_media" / "__main__.py").read_text(encoding="utf-8")
    assert 'ctx.setContextProperty("capture", capture)' in py
    assert '"--capture" in argv' in py


def test_karte_nur_an_wenn_sichtbar():
    view = (ROOT / "media" / "creative_media" / "qml" / "CaptureView.qml").read_text(encoding="utf-8")
    assert "onVisibleChanged:" in view and "if (!win.recording) { cam.active = false; capture.stopMonitor() }" in view
    assert "enabled: win.visible" in view


def test_alte_app_entfernt():
    assert not (ROOT / "capture").exists()
    cf = (ROOT / "image" / "Containerfile").read_text(encoding="utf-8")
    assert "COPY capture/" not in cf
    assert 'exec /usr/bin/creative-player --capture' in cf
    assert "COPY media/creative_media/audio_routing.py /usr/lib/gibeon-studio" in cf
