"""Game Hub: Breitbild über mehrere Monitore (Gamescope über alle gewählten Monitore)."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gamelauncher"))
sys.path.insert(0, str(ROOT / "shell"))
from creative_gamelauncher import breitbild as bb  # noqa: E402
from creative_gamelauncher import steam  # noqa: E402


def _ausgaben(*monitore):
    return {"outputs": [
        {"name": n, "enabled": an, "connected": True, "pos": {"x": x, "y": y}, "currentModeId": "m", "scale": sc,
         "rotation": 1, "modes": [{"id": "m", "size": {"width": w, "height": h}, "refreshRate": hz}]}
        for n, x, y, w, h, hz, sc, an in monitore]}


DREI = _ausgaben(("DP-2", 1920, 0, 1920, 1080, 144, 1, True), ("DP-1", 0, 0, 1920, 1080, 144, 1, True),
                 ("HDMI-A-1", 3840, 0, 1920, 1080, 144, 1, True), ("DP-3", 0, 1080, 1280, 1024, 60, 1, False))


def test_monitore_von_links_nach_rechts():
    m = bb.monitore_aus_json(DREI)
    assert [x["name"] for x in m] == ["DP-1", "DP-2", "HDMI-A-1"]      # ausgeschalteter fehlt
    assert m[0]["w"] == 1920 and m[0]["hz"] == 144


def test_flaeche_und_befehl():
    alle = bb.monitore_aus_json(DREI)
    f = bb.flaeche(bb.gewaehlt(alle, {}))
    assert (f["x"], f["y"], f["w"], f["h"], f["rw"], f["rh"], f["hz"]) == (0, 0, 5760, 1080, 5760, 1080, 144)
    assert f["hinweise"] == []
    cmd, f2 = bb.plan(["reaper", "spiel.exe"], {"an": True}, alle)
    assert cmd[:1] == ["gamescope"] and cmd[-3:] == ["--", "reaper", "spiel.exe"]
    assert cmd[cmd.index("-w") + 1] == "5760" and cmd[cmd.index("-h") + 1] == "1080"
    assert "-b" in cmd and "--force-grab-cursor" in cmd


def test_auswahl_zwei_von_drei():
    alle = bb.monitore_aus_json(DREI)
    auswahl = bb.gewaehlt(alle, {"monitore": ["DP-2", "HDMI-A-1"]})
    f = bb.flaeche(auswahl)
    assert (f["x"], f["w"]) == (1920, 3840)
    # nur einer gewählt → zählt nicht, dann alle
    assert len(bb.gewaehlt(alle, {"monitore": ["DP-2"]})) == 3


def test_aus_oder_ein_monitor_startet_normal():
    alle = bb.monitore_aus_json(DREI)
    assert bb.plan(["spiel"], {"an": False}, alle) == (["spiel"], None)
    assert bb.plan(["spiel"], {"an": True}, alle[:1]) == (["spiel"], None)
    assert bb.plan(["spiel"], {"an": True}, alle, gamescope=False) == (["spiel"], None)


def test_hinweise():
    versetzt = bb.monitore_aus_json(_ausgaben(("A", 0, 0, 1920, 1080, 60, 1, True), ("B", 1920, 200, 2560, 1440, 144, 1, True)))
    h = bb.flaeche(versetzt)["hinweise"]
    assert "ungleich" in h and "hz" in h
    luecke = bb.monitore_aus_json(_ausgaben(("A", 0, 0, 1920, 1080, 60, 1, True), ("B", 2000, 0, 1920, 1080, 60, 1, True)))
    assert "luecke" in bb.flaeche(luecke)["hinweise"]


def test_skalierung():
    m = bb.monitore_aus_json(_ausgaben(("A", 0, 0, 2560, 1440, 60, 1.25, True), ("B", 2048, 0, 2560, 1440, 60, 1.25, True)))
    f = bb.flaeche(m)
    assert (f["w"], f["h"], f["rw"], f["rh"]) == (4096, 1152, 5120, 1440)


def test_startoptionen_bleiben_erhalten():
    assert steam.mit_wrapper("") == "gibeon-spiel %command%"
    assert steam.mit_wrapper("PROTON_LOG=1 %command% -dx11") == "PROTON_LOG=1 gibeon-spiel %command% -dx11"
    assert steam.mit_wrapper("-novid") == "gibeon-spiel %command% -novid"
    assert steam.mit_wrapper("gibeon-spiel %command%") == "gibeon-spiel %command%"
    assert steam.ohne_wrapper("gibeon-spiel %command%") == ""
    assert steam.ohne_wrapper("PROTON_LOG=1 gibeon-spiel %command% -dx11") == "PROTON_LOG=1 %command% -dx11"


def test_localconfig(tmp_path):
    vdf = tmp_path / "userdata/123/config/localconfig.vdf"
    vdf.parent.mkdir(parents=True)
    vdf.write_text('"UserLocalConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
                   '\t\t\t\t"apps"\n\t\t\t\t{\n\t\t\t\t\t"10"\n\t\t\t\t\t{\n\t\t\t\t\t\t"LaunchOptions"\t\t"-x \\"a b\\" %command%"\n'
                   '\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n', encoding="utf-8")
    assert steam.startoptionen_setzen(tmp_path, [10, 20], True) == 2
    assert '"-x \\"a b\\" gibeon-spiel %command%"' in vdf.read_text()     # Anführungszeichen bleiben escaped
    assert steam.startoptionen_stand(tmp_path, [10, 20, 30]) == {10, 20}
    assert (vdf.parent / "localconfig.vdf.gibeon-sicherung").exists()
    assert steam.startoptionen_setzen(tmp_path, [10, 20], True) == 0          # schon drin
    assert steam.startoptionen_setzen(tmp_path, [10, 20], False) == 2
    assert steam.startoptionen_stand(tmp_path, [10, 20]) == set()
    assert '"-x \\"a b\\" %command%"' in vdf.read_text()                       # wie vorher


def test_wrapper_ohne_breitbild_startet_direkt(tmp_path):
    env = {**os.environ, "XDG_CONFIG_HOME": str(tmp_path)}
    out = subprocess.run([str(ROOT / "gamelauncher/bin/gibeon-spiel"), "echo", "los"], capture_output=True, text=True, env=env, timeout=10)
    assert out.stdout.strip() == "los"
    (tmp_path / "creative-os").mkdir()
    (tmp_path / "creative-os/breitbild.json").write_text('{"an": false}')
    out = subprocess.run([str(ROOT / "gamelauncher/bin/gibeon-spiel"), "echo", "los"], capture_output=True, text=True, env=env, timeout=10)
    assert out.stdout.strip() == "los"


def test_image():
    cf = (ROOT / "image/Containerfile").read_text()
    assert "gamescope" in cf and "/usr/bin/gibeon-spiel" in cf


def test_breitbild_knopf_ohne_kaestchen():
    from pathlib import Path
    qml = (Path(__file__).resolve().parents[1] / "gamelauncher" / "creative_gamelauncher" / "qml" / "Main.qml").read_text()
    knopf = qml[qml.index("id: bbChipRow"):qml.index("id: bbChipMouse")]
    assert "Repeater" not in knopf and 'I18n.tr("Breitbild")' in knopf
