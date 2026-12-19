"""Grafikspeicher der KI-Apps: Kennzeichnung, Aufräumen, Platz schaffen."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("gibeon_gpu", ROOT / "dialogs" / "gibeon_gpu.py")
gpu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gpu)


def test_alle_ki_apps_nutzen_es():
    for path, app in (("bildgenerator/gibeon-bildgenerator", "bildgenerator"), ("creative3d/creative-3d", "3d"),
                      ("musik/gibeon-musik", "musik"), ("lieder/gibeon-lieder", "lieder"),
                      ("stimmen/gibeon-stimmen", "stimmen")):
        text = (ROOT / path).read_text(encoding="utf-8")
        assert f'gibeon_gpu.run_args("{app}")' in text, path
        assert f'gibeon_gpu.make_room(self, "{app}")' in text, path
        assert f'gibeon_gpu.stop("{app}")' in text, path
        assert app in gpu.NAMES and app in gpu.NEED_MB


def test_speicher_und_container(monkeypatch):
    calls = []

    def fake(cmd, timeout=10):
        calls.append(cmd)
        if cmd[0] == "nvidia-smi" and "--query-gpu=memory.total,memory.used,memory.free" in cmd:
            return "12288, 11000, 1288\n"
        if cmd[0] == "nvidia-smi":
            return "123, /usr/bin/python3, 9800\n456, /usr/lib/steam/steam, 300\n"
        if cmd[:2] == ["podman", "ps"]:
            return "abc bildgenerator\ndef 3d\n"
        return ""
    monkeypatch.setattr(gpu, "_run", fake)
    monkeypatch.setattr(gpu.shutil, "which", lambda name: "/usr/bin/" + name)
    assert gpu.usage() == {"total": 12288, "used": 11000, "free": 1288}
    assert gpu.processes()[0] == ("python3", 9800)
    assert gpu.containers() == [("abc", "bildgenerator"), ("def", "3d")]
    assert gpu.stop(exclude="3d") == ["bildgenerator"]
    assert calls[-1][:3] == ["podman", "rm", "-f"] and "abc" in calls[-1] and "def" not in calls[-1]


def test_ohne_nvidia(monkeypatch):
    monkeypatch.setattr(gpu.shutil, "which", lambda name: None)
    assert gpu.usage() is None
    assert gpu.make_room(None, "3d") is True       # ohne NVIDIA nichts tun
    assert gpu.containers() == []
