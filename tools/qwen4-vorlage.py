"""Chat-Vorlage von Qwen 4 prüfen – ohne das 33-GB-Modell.

Die Vorlage (tokenizer.chat_template) steckt im ersten, kleinen Teil der GGUF-Datei. Wir rendern sie
mit genau den Nachrichten und Einstellungen, die der KI-Helfer schickt, und mit den Alternativen.
Wirft die Vorlage einen Fehler (raise_exception), antwortet llama.cpp mit HTTP 500.

    python3 tools/qwen4-vorlage.py /tmp/qwen4-teil1.gguf
"""
import struct
import sys

import jinja2
from jinja2 import nodes
from jinja2.ext import Extension


class Generation(Extension):
    """{% generation %}…{% endgeneration %} (Erweiterung von Hugging Face): Inhalt einfach ausgeben."""
    tags = {"generation"}

    def parse(self, parser):
        lineno = next(parser.stream).lineno
        body = parser.parse_statements(["name:endgeneration"], drop_needle=True)
        return nodes.Scope(body).set_lineno(lineno)


def gguf_metadata(path):
    """Nur die Schlüssel/Werte am Anfang einer GGUF-Datei lesen (Format v3)."""
    f = open(path, "rb")
    assert f.read(4) == b"GGUF", "keine GGUF-Datei"
    struct.unpack("<I", f.read(4))
    _tensoren, anzahl = struct.unpack("<QQ", f.read(16))

    def text():
        n = struct.unpack("<Q", f.read(8))[0]
        return f.read(n).decode("utf-8", "replace")

    einfach = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}

    def wert(typ):
        if typ == 8:
            return text()
        if typ == 9:
            sub = struct.unpack("<I", f.read(4))[0]
            n = struct.unpack("<Q", f.read(8))[0]
            return [wert(sub) for _ in range(n)]
        fmt = einfach[typ]
        return struct.unpack(fmt, f.read(struct.calcsize(fmt)))[0]

    meta = {}
    for _ in range(anzahl):
        key = text()
        typ = struct.unpack("<I", f.read(4))[0]
        v = wert(typ)
        if key.startswith("tokenizer.ggml.") and isinstance(v, list):
            v = f"<{len(v)} Einträge>"
        meta[key] = v
    return meta


def raise_exception(msg):
    raise jinja2.exceptions.TemplateError(msg)


def main(path):
    meta = gguf_metadata(path)
    print("Architektur:", meta.get("general.architecture"))
    vorlage = meta.get("tokenizer.chat_template")
    assert vorlage, "keine Chat-Vorlage im Modell"
    print("Vorlage:", len(vorlage), "Zeichen")
    for zeile in vorlage.splitlines():
        if any(w in zeile for w in ("raise_exception", "enable_thinking", "reasoning_effort", "system")):
            print("   │", zeile.strip()[:200])
    env = jinja2.Environment(extensions=["jinja2.ext.loopcontrols", Generation])
    env.globals["raise_exception"] = raise_exception
    env.filters.setdefault("tojson", lambda v, **k: __import__("json").dumps(v, ensure_ascii=False))
    t = env.from_string(vorlage)
    system = {"role": "system", "content": "Du bist Qwen 4, die lokale KI von Gibeon OS. Heute ist der 07.12.2026."}
    eins = [system, {"role": "user", "content": "Wie hoch ist die Zugspitze?"}]
    zwei = eins + [{"role": "assistant", "content": "Die Zugspitze ist 2962 m hoch."},
                   {"role": "user", "content": "Und der Watzmann?"}]
    faelle = {
        "bisher: enable_thinking=False + Server reasoning_effort=low": {"enable_thinking": False, "reasoning_effort": "low"},
        "neu: reasoning_effort=off": {"reasoning_effort": "off"},
        "nur enable_thinking=False": {"enable_thinking": False},
        "ohne Einstellung": {},
    }
    fehler = {}
    for name, kw in faelle.items():
        for verlauf_name, msgs in (("1 Frage", eins), ("2 Fragen", zwei)):
            try:
                out = t.render(messages=msgs, add_generation_prompt=True, bos_token="", eos_token="", tools=None, **kw)
                print(f"OK     {name} · {verlauf_name}: …{out[-160:]!r}")
            except Exception as exc:  # noqa: BLE001
                fehler[(name, verlauf_name)] = str(exc)
                print(f"FEHLER {name} · {verlauf_name}: {exc}")
    # GitHub-Werkzeuge: Anfrage mit tools, Werkzeugaufruf und Ergebnis (so schickt es der KI-Helfer)
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "shell"))
    from creative_shell import ki_github
    werkzeuge = eins + [
        {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {
            "name": "github_datei_lesen", "arguments": {"repo": "markus/qwen-test", "pfad": "README.md"}}}]},
        {"role": "tool", "tool_call_id": "c1", "content": "# qwen-test"}]
    for verlauf_name, msgs in (("mit Werkzeugen", eins), ("nach Werkzeugaufruf", werkzeuge)):
        try:
            out = t.render(messages=msgs, tools=ki_github.openai_tools(), add_generation_prompt=True,
                           bos_token="", eos_token="", reasoning_effort="off")
            assert "github_datei_lesen" in out
            print(f"OK     GitHub · {verlauf_name}: …{out[-160:]!r}")
        except Exception as exc:  # noqa: BLE001
            fehler[("neu: GitHub", verlauf_name)] = str(exc)
            print(f"FEHLER GitHub · {verlauf_name}: {exc}")
    neu = [k for k in fehler if k[0].startswith("neu")]
    assert not neu, f"Vorlage lehnt die neue Einstellung ab: {fehler}"
    assert any(k[0].startswith("bisher") for k in fehler), "alter Fehler (HTTP 500) nicht nachgestellt"
    print("Qwen-4-Vorlage: neue Einstellung funktioniert")


if __name__ == "__main__":
    main(sys.argv[1])
