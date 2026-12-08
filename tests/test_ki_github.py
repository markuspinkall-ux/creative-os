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
