"""Rechenteil des Übersetzers (ohne Qt): Pakete, Wege, Übersetzen.

Übersetzer: Desktop-Widget, das Texte offline übersetzt (Deutsch ↔ Englisch, weitere Sprachen ladbar).

Gerechnet wird komplett auf dem eigenen PC mit CTranslate2 (MIT) und SentencePiece (Apache 2.0) – auf
dem Prozessor, damit Spiele und die KI-Apps den Grafikspeicher behalten. Die Sprachpakete sind die
freien Modelle von Argos Translate (OPUS-MT u. a.; Lizenz steht im jeweiligen Paket). Sie werden
einmalig aus dem offiziellen Paketverzeichnis von Argos Translate geladen und liegen danach in
~/.local/share/gibeon/uebersetzer.

Gibt es kein direktes Paket (z. B. Deutsch → Französisch), geht der Text über Englisch.

Zwei Arten von Paketen: ältere zerlegen Wörter mit SentencePiece (sentencepiece.model), die meisten
neueren mit BPE (bpe.model, dazu Moses-Tokenisierung). Für BPE liegen sacremoses (MIT) und
subword-nmt (MIT) mit im Vendor-Ordner.
"""

import os
import re
import shutil
import sys
import tempfile
import threading
import zipfile
from pathlib import Path

try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb des Abbilds (Tests, Entwicklung)
    def tr(text, **values):
        return text.format(**values) if values else text

VENDOR = Path(os.environ.get("GIBEON_UEBERSETZER_LIB", "/usr/lib/gibeon-uebersetzer/vendor"))
DATA = Path(os.environ.get("GIBEON_UEBERSETZER_HOME")
            or Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "gibeon/uebersetzer")
INDEX_URL = "https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json"
AGENT = "GibeonOS-Uebersetzer/1.0 (https://github.com/markuspinkall-ux/creative-os)"
MAX_ZEICHEN = 5000
MAX_PAKET = 400 * 1024 * 1024        # Sicherheitsgrenze je Download
GRUND = ("de", "en")                 # immer dabei, sobald eingerichtet

def N_(text):
    """Markiert Texte für i18n/en.json, übersetzt wird erst bei der Anzeige."""
    return text


# Namen der Sprachen (Deutsch, Übersetzung über i18n/en.json)
NAMEN = {
    "de": N_("Deutsch"), "en": N_("Englisch"), "fr": N_("Französisch"), "es": N_("Spanisch"), "it": N_("Italienisch"),
    "pt": N_("Portugiesisch"), "nl": N_("Niederländisch"), "pl": N_("Polnisch"), "cs": N_("Tschechisch"),
    "sk": N_("Slowakisch"), "sl": N_("Slowenisch"), "hu": N_("Ungarisch"), "ro": N_("Rumänisch"), "bg": N_("Bulgarisch"),
    "el": N_("Griechisch"), "tr": N_("Türkisch"), "ru": N_("Russisch"), "uk": N_("Ukrainisch"), "sv": N_("Schwedisch"),
    "da": N_("Dänisch"), "nb": N_("Norwegisch"), "fi": N_("Finnisch"), "et": N_("Estnisch"), "lv": N_("Lettisch"),
    "lt": N_("Litauisch"), "ga": N_("Irisch"), "sq": N_("Albanisch"), "ca": N_("Katalanisch"), "eu": N_("Baskisch"),
    "gl": N_("Galicisch"), "ar": N_("Arabisch"), "he": N_("Hebräisch"), "fa": N_("Persisch"), "hi": N_("Hindi"),
    "bn": N_("Bengalisch"), "ur": N_("Urdu"), "zh": N_("Chinesisch"), "zt": N_("Chinesisch (traditionell)"),
    "ja": N_("Japanisch"), "ko": N_("Koreanisch"), "id": N_("Indonesisch"), "ms": N_("Malaiisch"), "th": N_("Thailändisch"),
    "vi": N_("Vietnamesisch"), "tl": N_("Tagalog"), "eo": N_("Esperanto"), "az": N_("Aserbaidschanisch"), "ky": N_("Kirgisisch"),
    "pb": N_("Portugiesisch (Brasilien)"), "sw": N_("Suaheli"),
}
# Moses kennt nicht jeden Argos-Code – dann die nächstverwandte Sprache (sonst Englisch als neutrale Regeln)
MOSES = {"pb": "pt", "zt": "zh", "nb": "no"}
CODE = re.compile(r"^[a-z]{2,3}$")
SATZ = re.compile(r"(?<=[.!?…])\s+(?=[\"„“«(]?[A-ZÄÖÜ0-9¿¡А-ЯЁ])")


def name_of(code, fallback=""):
    return tr(NAMEN[code]) if code in NAMEN else (fallback or code)


def library_path():
    """Mitgelieferte Bibliotheken (Vendor-Ordner im Abbild) erreichbar machen."""
    if VENDOR.is_dir() and str(VENDOR) not in sys.path:
        sys.path.insert(0, str(VENDOR))


def engine_available():
    library_path()
    try:
        import ctranslate2  # noqa: F401
        import sentencepiece  # noqa: F401
    except ImportError:
        return False
    return True


def bpe_available():
    library_path()
    try:
        import sacremoses  # noqa: F401
        import subword_nmt.apply_bpe  # noqa: F401
    except ImportError:
        return False
    return True


def tokenizer_file(d):
    """sentencepiece.model oder bpe.model des Pakets – sonst None."""
    for name in ("sentencepiece.model", "bpe.model"):
        if (d / name).is_file():
            return d / name
    return None


def pair_dir(src, dst):
    return DATA / "pakete" / f"{src}_{dst}"


def installed_pairs():
    """{(von, nach)} aller vollständig entpackten Pakete."""
    pairs = set()
    root = DATA / "pakete"
    try:
        for d in root.iterdir():
            parts = d.name.split("_")
            if len(parts) == 2 and all(CODE.match(p) for p in parts) and (d / "model").is_dir() \
                    and tokenizer_file(d):
                pairs.add((parts[0], parts[1]))
    except OSError:
        pass
    return pairs


def route(src, dst, pairs):
    """Weg von src nach dst: [(a, b), …] – direkt oder über Englisch, sonst []."""
    if src == dst:
        return []
    if (src, dst) in pairs:
        return [(src, dst)]
    if (src, "en") in pairs and ("en", dst) in pairs:
        return [(src, "en"), ("en", dst)]
    return []


def languages(pairs):
    """Sprachen, die sich in beide Richtungen nutzen lassen (mit Deutsch/Englisch verbunden)."""
    codes = {a for a, _b in pairs} | {b for _a, b in pairs}
    usable = [c for c in codes if c == "en" or (route(c, "en", pairs) and route("en", c, pairs))]
    order = {c: i for i, c in enumerate(GRUND)}
    return sorted(usable, key=lambda c: (order.get(c, 9), name_of(c)))


def parse_index(data):
    """Argos-Paketverzeichnis → {(von, nach): {url, version, von_name, nach_name}} (nur Übersetzungspakete)."""
    out = {}
    if not isinstance(data, list):
        return out
    for p in data:
        if not isinstance(p, dict) or p.get("type", "translate") != "translate":
            continue
        src, dst, links = p.get("from_code"), p.get("to_code"), p.get("links") or []
        if not (isinstance(src, str) and isinstance(dst, str) and CODE.match(src) and CODE.match(dst)):
            continue
        url = next((u for u in links if isinstance(u, str) and u.startswith("https://")), "")
        if not url:
            continue
        version = str(p.get("package_version", ""))
        old = out.get((src, dst))
        if old and version_key(old["version"]) >= version_key(version):
            continue
        out[(src, dst)] = {"url": url, "version": version,
                           "von_name": str(p.get("from_name", "")), "nach_name": str(p.get("to_name", ""))}
    return out


def version_key(version):
    """„1.11“ ist neuer als „1.9“ – Versionen als Zahlenfolge vergleichen."""
    return tuple(int(n) if n.isdigit() else 0 for n in str(version).split("."))


def safe_extract(archive, target):
    """Argos-Paket (ZIP) sicher entpacken: Inhalt des obersten Ordners nach target."""
    with zipfile.ZipFile(archive) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        if not names:
            raise ValueError(tr("Das Sprachpaket ist leer."))
        top = names[0].split("/", 1)[0] + "/" if "/" in names[0] else ""
        total = 0
        tmp = Path(tempfile.mkdtemp(prefix=".neu-", dir=target.parent))
        try:
            for info in z.infolist():
                if info.is_dir():
                    continue
                rel = info.filename[len(top):] if top and info.filename.startswith(top) else info.filename
                path = (tmp / rel).resolve()
                if not str(path).startswith(str(tmp.resolve()) + os.sep):
                    raise ValueError(tr("Das Sprachpaket enthält ungültige Pfade."))
                total += info.file_size
                if total > 2 * MAX_PAKET:
                    raise ValueError(tr("Das Sprachpaket ist zu groß."))
                path.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, open(path, "wb") as dst:
                    shutil.copyfileobj(src, dst)
            if not (tmp / "model").is_dir() or not tokenizer_file(tmp):
                raise ValueError(tr("Dieses Sprachpaket wird nicht unterstützt."))
            if target.exists():
                shutil.rmtree(target)
            tmp.rename(target)
        finally:
            if tmp.exists():
                shutil.rmtree(tmp, ignore_errors=True)


class SentencePieceTokenizer:
    def __init__(self, path):
        library_path()
        import sentencepiece
        self._sp = sentencepiece.SentencePieceProcessor(model_file=str(path))

    def encode(self, text):
        return self._sp.encode(text, out_type=str)

    def decode(self, tokens):
        # wie Argos Translate: manche Pakete (z. B. Französisch) haben Teile mit „▁“ mittendrin
        return "".join(tokens).replace("▁", " ").strip()


class BPETokenizer:
    """Wie in Argos Translate: Moses normalisieren und zerlegen, dann BPE; zurück ohne „@@ “."""

    def __init__(self, path, src, dst):
        library_path()
        from sacremoses import MosesDetokenizer, MosesPunctNormalizer, MosesTokenizer
        from subword_nmt.apply_bpe import BPE
        src, dst = MOSES.get(src, src), MOSES.get(dst, dst)
        self._norm = MosesPunctNormalizer(src)
        self._tok = MosesTokenizer(src)
        self._detok = MosesDetokenizer(dst)
        with open(path, encoding="utf-8") as f:
            self._bpe = BPE(f)

    def encode(self, text):
        words = self._tok.tokenize(self._norm.normalize(text))
        return self._bpe.segment_tokens(words)

    def decode(self, tokens):
        return self._detok.detokenize(" ".join(tokens).replace("@@ ", "").split())


def make_tokenizer(d, src, dst):
    path = tokenizer_file(d)
    if path is None:
        raise ValueError(tr("Dieses Sprachpaket wird nicht unterstützt."))
    if path.name == "bpe.model":
        if not bpe_available():
            raise ValueError(tr("Für dieses Sprachpaket fehlt ein Baustein (sacremoses). Bitte Gibeon OS aktualisieren."))
        return BPETokenizer(path, src, dst)
    return SentencePieceTokenizer(path)


class Engine:
    """Geladene Übersetzungsmodelle (CPU, int8) – je Paar einmal."""

    def __init__(self):
        self._models = {}
        self._lock = threading.Lock()

    def _get(self, src, dst):
        key = (src, dst)
        if key not in self._models:
            library_path()
            import ctranslate2
            d = pair_dir(src, dst)
            threads = max(1, min(8, (os.cpu_count() or 2) // 2))
            translator = ctranslate2.Translator(str(d / "model"), device="cpu", compute_type="int8",
                                                inter_threads=1, intra_threads=threads)
            self._models[key] = (translator, make_tokenizer(d, src, dst))
        return self._models[key]

    def unload(self):
        with self._lock:
            self._models.clear()

    def translate(self, text, steps):
        with self._lock:
            for src, dst in steps:
                text = self._step(text, src, dst)
            return text

    def _step(self, text, src, dst):
        translator, sp = self._get(src, dst)
        out_lines = []
        for line in text.split("\n"):
            if not line.strip():
                out_lines.append(line)
                continue
            sentences = [s for s in SATZ.split(line.strip()) if s.strip()]
            batch = [sp.encode(s)[:400] for s in sentences]
            # Einstellungen wie in Argos Translate; die Längenbremse verhindert endlose Wiederholungen
            longest = max((len(t) for t in batch), default=1)
            results = translator.translate_batch(batch, beam_size=4, length_penalty=0.2, replace_unknowns=True,
                                                 max_batch_size=32,
                                                 max_decoding_length=min(512, 2 * longest + 20))
            out_lines.append(" ".join(sp.decode(r.hypotheses[0]) for r in results))
        return "\n".join(out_lines)


