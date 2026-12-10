"""GitHub-Werkzeuge für Qwen 4 – mit nachgebautem GitHub (keine Netzwerkzugriffe)."""
import base64
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shell"))
from creative_shell import ki_github as gh  # noqa: E402


class FakeGitHub:
    def __init__(self):
        self.calls = []
        self.files = {"README.md": "# qwen-test\n"}

    def __call__(self, method, path, body=None, tok=None):
        self.calls.append((method, path, body))
        if path == "/repos/markus/qwen-test":
            return {"default_branch": "main"}
        if path.startswith("/repos/markus/qwen-test/git/ref/heads/"):
            return {"object": {"sha": "abc123"}}
        if path == "/repos/markus/qwen-test/git/refs":
            return {"ref": body["ref"]}
        if path.startswith("/repos/markus/qwen-test/contents/"):
            name = path.split("/contents/")[1].split("?")[0]
            if method == "GET":
                if name == "":
                    return [{"type": "file", "path": p} for p in self.files]
                if name not in self.files:
                    raise gh.GitHubFehler("Kein Zugriff (404): Not Found")
                return {"encoding": "base64", "sha": "f00", "content": base64.b64encode(self.files[name].encode()).decode()}
            self.files[name] = base64.b64decode(body["content"]).decode()
            return {}
        if path == "/repos/markus/qwen-test/pulls" and method == "POST":
            return {"number": 7, "html_url": "https://github.com/markus/qwen-test/pull/7"}
        if path == "/repos/markus/qwen-test/issues" and method == "POST":
            return {"number": 3, "html_url": "https://github.com/markus/qwen-test/issues/3"}
        raise AssertionError((method, path))


@pytest.fixture
def fake(monkeypatch):
    f = FakeGitHub()
    monkeypatch.setattr(gh, "api", f)
    return f


def test_nur_freigegebene_repos(fake):
    w = gh.GitHubWerkzeuge(["markus/qwen-test"])
    with pytest.raises(gh.GitHubFehler, match="keinen Zugriff"):
        w.ausfuehren("github_datei_lesen", {"repo": "markus/creative-os", "pfad": "README.md"})
    assert not fake.calls
    assert w.ausfuehren("github_datei_lesen", {"repo": "https://github.com/Markus/qwen-test", "pfad": "README.md"}) == "# qwen-test\n"


def test_aenderung_immer_als_pull_request(fake):
    w = gh.GitHubWerkzeuge(["markus/qwen-test"])
    out = w.ausfuehren("github_aenderung_vorschlagen", {"repo": "markus/qwen-test", "pfad": "README.md",
                                                        "inhalt": "# qwen-test\nHallo\n", "beschreibung": "README ergänzen"})
    assert "Pull Request #7" in out
    put = [c for c in fake.calls if c[0] == "PUT"][0]
    assert put[2]["branch"].startswith("qwen/") and put[2]["branch"] != "main"
    assert put[2]["sha"] == "f00"                                     # bestehende Datei ersetzt
    pr = [c for c in fake.calls if c[1].endswith("/pulls")][0][2]
    assert pr["base"] == "main" and pr["head"] == put[2]["branch"]


def test_werkzeuge_und_rueckfragen():
    namen = {t["function"]["name"] for t in gh.openai_tools()}
    assert {"github_datei_lesen", "github_issue_anlegen", "github_aenderung_vorschlagen"} <= namen
    assert gh.SCHREIBT == {"github_issue_anlegen", "github_kommentieren", "github_aenderung_vorschlagen"}
    text = gh.GitHubWerkzeuge.beschreiben("github_issue_anlegen", {"repo": "markus/qwen-test", "titel": "Test"})
    assert "Test" in text and "markus/qwen-test" in text
    assert gh.GITHUB_FRAGE.search("Lies mal die README in meinem Repo")
    assert not gh.GITHUB_FRAGE.search("Wie hoch ist die Zugspitze?")


def test_werkzeug_antwort_gestreamt(monkeypatch):
    """Werkzeug-Runden laufen gestreamt (sonst „timed out“ beim Programmieren): Stücke werden zusammengesetzt."""
    pytest.importorskip("PySide6")
    import json as _json
    import threading
    from creative_shell import ki

    stuecke = [
        {"content": "Ich lege "}, {"content": "die Datei an."},
        {"tool_calls": [{"index": 0, "id": "c1", "function": {"name": "github_aenderung_", "arguments": '{"repo": "m/q'}}]},
        {"tool_calls": [{"index": 0, "function": {"name": "vorschlagen", "arguments": 'wen-test", "inhalt": "print(1)"}'}}]},
    ]
    zeilen = [f"data: {_json.dumps({'choices': [{'delta': d}]})}\n".encode() for d in stuecke] + [b"data: [DONE]\n"]

    class Antwort:
        def __enter__(self):
            return iter(zeilen)

        def __exit__(self, *a):
            return False

    k = ki.KiHelfer.__new__(ki.KiHelfer)
    k._stop = threading.Event()
    k._oeffnen = lambda anfrage: Antwort()
    monkeypatch.setattr(ki, "post", lambda *a, **kw: None)
    n = ki.KiHelfer._werkzeug_antwort(k, {"stream": True})
    assert n["content"] == "Ich lege die Datei an."
    assert n["tool_calls"][0]["id"] == "c1"
    assert n["tool_calls"][0]["function"]["name"] == "github_aenderung_vorschlagen"
    assert _json.loads(n["tool_calls"][0]["function"]["arguments"])["inhalt"] == "print(1)"


def test_werkzeuge_streamen():
    src = (Path(__file__).resolve().parents[1] / "shell" / "creative_shell" / "ki.py").read_text(encoding="utf-8")
    block = src[src.index("def _mit_werkzeugen"):src.index("def _werkzeug_antwort")]
    assert '"stream": True' in block and '"stream": False' not in block
