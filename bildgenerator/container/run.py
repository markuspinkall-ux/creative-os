"""Rechenteil des KI-Bildgenerators (läuft im Container, FLUX.1 [schnell]).

  run.py --prepare                         Modell einmalig laden und verkleinert speichern
  run.py --prompt "…" --count 4 --out /out Bilder erzeugen
  run.py --prepare-style                   Stil-Erkennung (Qwen2-VL-2B, Apache-2.0) einmalig laden
  run.py --prompt "…" --ref /out/ref.png   im Stil eines Vorlagenbilds (optional --ref-strength 0.75–0.9:
                                           zusätzlich Farben bzw. Bildaufbau der Vorlage übernehmen)

Ausgabe für die App, eine Zeile je Meldung:
  P <prozent> <text>      Fortschritt
  IMG <datei> <seed>      ein Bild ist fertig (Datei relativ zu --out)
  OK <json>               fertig
  ERR <text>              Fehler (verständlich formuliert)
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

CACHE = Path(os.environ.get("BILDGEN_CACHE", "/cache"))
RAW = CACHE / "flux"            # Originaldateien ohne Transformer/T5 (VAE, CLIP, Tokenizer, Scheduler)
SMALL = CACHE / "flux-klein"    # verkleinerter Transformer (4 Bit) und T5 (8 Bit)
READY = CACHE / "bereit.json"
REPOS = [r for r in os.environ.get("BILDGEN_REPO", "").split(",") if r] or [
    "black-forest-labs/FLUX.1-schnell",   # Original (für manche Konten freischaltpflichtig)
    "unsloth/FLUX.1-schnell",             # unveränderte, frei ladbare Kopie – gleiche Apache-2.0-Lizenz
]
STYLE_REPO = "Qwen/Qwen2-VL-2B-Instruct"      # Apache-2.0 – beschreibt den Stil der Vorlage
STYLE_DIR = CACHE / "stilmodell"
STYLE_READY = STYLE_DIR / "fertig"
STYLE_QUESTION = (
    "Describe the visual art style of this image so that an artist could paint a completely different subject "
    "in exactly the same style. Cover medium and technique, line work, shading, color palette, lighting, "
    "level of detail, mood and camera perspective. Do NOT mention any objects, buildings, people or the subject. "
    "Answer only with comma-separated English style keywords, at most 50 words."
)
PATTERNS = ["model_index.json", "scheduler/*", "text_encoder/*", "text_encoder_2/*", "tokenizer/*",
            "tokenizer_2/*", "transformer/*", "vae/*", "LICENSE*", "README.md"]


def say(kind, text=""):
    print(f"{kind} {text}".rstrip(), flush=True)


def part_done(folder):
    """Verkleinerter Teil vollständig gespeichert? (Konfiguration und alle Gewichtsdateien)"""
    if not (folder / "config.json").is_file():
        return False
    index = next(iter(folder.glob("*.safetensors.index.json")), None)
    if index:
        try:
            files = set(json.loads(index.read_text())["weight_map"].values())
        except (OSError, ValueError, KeyError):
            return False
        return all((folder / f).is_file() for f in files)
    return any(folder.glob("*.safetensors"))


def quantize(part):
    """Einen Teil verkleinern und speichern (läuft als eigener Prozess, siehe prepare)."""
    import torch

    try:
        if part == "transformer":
            from diffusers import BitsAndBytesConfig as DiffusersBnb
            from diffusers import FluxTransformer2DModel
            model = FluxTransformer2DModel.from_pretrained(
                str(RAW), subfolder="transformer", torch_dtype=torch.bfloat16,
                quantization_config=DiffusersBnb(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                 bnb_4bit_compute_dtype=torch.bfloat16))
        else:
            from transformers import BitsAndBytesConfig as TransformersBnb
            from transformers import T5EncoderModel
            model = T5EncoderModel.from_pretrained(str(RAW), subfolder="text_encoder_2", torch_dtype=torch.bfloat16,
                                                   quantization_config=TransformersBnb(load_in_8bit=True))
        model.save_pretrained(str(SMALL / part))
    except torch.cuda.OutOfMemoryError:
        say("ERR", tr("Der Grafikspeicher reicht zum Einrichten nicht. Bitte alle Programme mit Grafikkarte (Spiele, 3D Studio, Browser mit Videos, OBS) schließen und die Einrichtung erneut starten."))
        return 1
    return 0


def prepare():
    if READY.is_file() and part_done(SMALL / "transformer") and part_done(SMALL / "text_encoder_2"):
        say("OK", READY.read_text().strip())
        return 0
    import torch
    from huggingface_hub import snapshot_download

    if not torch.cuda.is_available():
        say("ERR", tr("Keine NVIDIA-Grafikkarte im Container gefunden."))
        return 1
    CACHE.mkdir(parents=True, exist_ok=True)
    used = None
    for repo in REPOS:
        say("P", tr("5 Lade FLUX.1 [schnell] von {repo} (≈ 33 GB, einmalig) …", repo=repo))
        try:
            snapshot_download(repo, local_dir=str(RAW), allow_patterns=PATTERNS,
                              token=os.environ.get("HF_TOKEN") or None)
            used = repo
            break
        except Exception as error:  # noqa: BLE001 – freischaltpflichtig, nicht erreichbar …
            say("P", tr("5 {repo} nicht ladbar ({name__}) – versuche die nächste Quelle …", repo=repo, name__=type(error).__name__))
    if used is None:
        say("ERR", tr("Das Modell ließ sich nicht herunterladen. Bitte Internetverbindung prüfen und erneut versuchen."))
        return 1

    # Jeder Teil in einem eigenen Prozess: erst wenn der Prozess endet, gibt CUDA den
    # Grafikspeicher sicher frei. In einem Prozess blieb der 4-Bit-Bildteil (~10 GB) belegt,
    # und das Textmodell passte danach nicht mehr auf 12-GB-Karten.
    for part, step in (("transformer", tr("70 Verkleinere den Bildteil auf 4 Bit (damit er auf 12 GB passt) …")),
                       ("text_encoder_2", tr("85 Verkleinere das Textmodell auf 8 Bit …"))):
        if part_done(SMALL / part):
            continue
        say("P", step)
        shutil.rmtree(SMALL / part, ignore_errors=True)
        code = subprocess.call([sys.executable, os.path.abspath(__file__), "--quantize", part])
        if code != 0 or not part_done(SMALL / part):
            if code == 0:
                say("ERR", tr("Das verkleinerte Modell wurde nicht vollständig gespeichert."))
            return 1

    say("P", tr("95 Räume die großen Originaldateien auf …"))
    for big in ("transformer", "text_encoder_2"):
        shutil.rmtree(RAW / big, ignore_errors=True)
    shutil.rmtree(CACHE / "hf", ignore_errors=True)
    info = json.dumps({"repo": used, "modell": "FLUX.1 [schnell]", "lizenz": "Apache-2.0", "zeit": int(time.time())})
    READY.write_text(info + "\n")
    say("OK", info)
    return 0


def prepare_style():
    """Stil-Erkennung einmalig herunterladen (≈ 4,5 GB)."""
    if STYLE_READY.is_file():
        say("OK", "{}")
        return 0
    from huggingface_hub import snapshot_download
    say("P", tr("5 Lade die Stil-Erkennung (Qwen2-VL, ≈ 4,5 GB, einmalig) …"))
    try:
        snapshot_download(STYLE_REPO, local_dir=str(STYLE_DIR),
                          allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model", "LICENSE*", "README.md"])
    except Exception as error:  # noqa: BLE001
        say("ERR", tr("Die Stil-Erkennung ließ sich nicht laden ({name__}). Internetverbindung prüfen.", name__=type(error).__name__))
        return 1
    STYLE_READY.write_text(STYLE_REPO + "\n")
    say("P", "100 Stil-Erkennung bereit")
    say("OK", "{}")
    return 0


def describe_style(image_path, target):
    """Stil der Vorlage in Worten (eigener Prozess – gibt den Grafikspeicher danach ganz frei)."""
    import torch
    from PIL import Image
    from transformers import AutoProcessor, Qwen2VLForConditionalGeneration

    model = Qwen2VLForConditionalGeneration.from_pretrained(str(STYLE_DIR), torch_dtype=torch.float16).to("cuda")
    processor = AutoProcessor.from_pretrained(str(STYLE_DIR), min_pixels=256 * 28 * 28, max_pixels=768 * 28 * 28)
    image = Image.open(image_path).convert("RGB")
    messages = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": STYLE_QUESTION}]}]
    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = processor(text=[text], images=[image], return_tensors="pt").to("cuda")
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=110, do_sample=False)
    answer = processor.batch_decode(out[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)[0]
    Path(target).write_text(clean_style(answer), encoding="utf-8")
    return 0


def clean_style(text):
    """Antwort der Stil-Erkennung auf eine Stichwortliste kürzen."""
    text = " ".join(text.replace("\n", " ").split()).strip(" .")
    for prefix in ("Style:", "Art style:", "Keywords:"):
        if text.lower().startswith(prefix.lower()):
            text = text[len(prefix):].strip()
    words = text.split()
    return " ".join(words[:60]).rstrip(",")


def encode(prompt, target):
    """Text in Zahlen übersetzen (CLIP + T5) und speichern – als eigener Prozess, damit das
    Textmodell den Grafikspeicher ganz freigibt, bevor der Bildteil geladen wird."""
    import torch
    from diffusers import FluxPipeline
    from transformers import T5EncoderModel

    t5 = T5EncoderModel.from_pretrained(str(SMALL / "text_encoder_2"), torch_dtype=torch.bfloat16)
    pipe = FluxPipeline.from_pretrained(str(RAW), transformer=None, vae=None, text_encoder_2=t5,
                                        torch_dtype=torch.bfloat16)
    pipe.text_encoder.to("cuda")
    with torch.no_grad():
        embeds, pooled, _ids = pipe.encode_prompt(prompt=prompt, prompt_2=None, device="cuda",
                                                  num_images_per_prompt=1, max_sequence_length=256)
    torch.save({"embeds": embeds.cpu(), "pooled": pooled.cpu()}, target)
    return 0


def load_pipeline():
    """Nur Bildteil und VAE auf der Grafikkarte – der Text ist schon übersetzt (encode)."""
    import torch
    from diffusers import FluxPipeline, FluxTransformer2DModel

    transformer = FluxTransformer2DModel.from_pretrained(str(SMALL / "transformer"), torch_dtype=torch.bfloat16)
    pipe = FluxPipeline.from_pretrained(str(RAW), transformer=transformer, text_encoder=None, tokenizer=None,
                                        text_encoder_2=None, tokenizer_2=None, torch_dtype=torch.bfloat16)
    pipe.vae.to("cuda")
    pipe.vae.enable_tiling()              # großes Format ohne Speicherspitze beim Entschlüsseln
    pipe.set_progress_bar_config(disable=True)
    return pipe


def generate(args):
    if not READY.is_file():
        say("ERR", tr("Das Modell ist noch nicht eingerichtet."))
        return 1
    import torch

    if not torch.cuda.is_available():
        say("ERR", tr("Keine NVIDIA-Grafikkarte im Container gefunden."))
        return 1
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    count = max(1, min(4, args.count))
    width, height = (max(256, min(1440, v)) // 16 * 16 for v in (args.width, args.height))
    seed = args.seed if args.seed >= 0 else random.randrange(2 ** 31)
    started = time.time()
    prompt = args.prompt
    ref = Path(args.ref) if args.ref else None
    if ref is not None:
        if not STYLE_READY.is_file():
            say("ERR", tr("Die Stil-Erkennung ist noch nicht eingerichtet."))
            return 1
        say("P", tr("1 Erkenne den Stil der Vorlage …"))
        style_file = out / f".{args.prefix}-stil.txt"
        code = subprocess.call([sys.executable, os.path.abspath(__file__), "--describe-style", str(ref),
                                "--emb", str(style_file)])
        if code != 0 or not style_file.is_file():
            if code == 0:
                say("ERR", tr("Der Stil der Vorlage ließ sich nicht erkennen."))
            return 1
        style = style_file.read_text(encoding="utf-8").strip()
        style_file.unlink(missing_ok=True)
        if style:
            prompt = f"{prompt}. Art style: {style}"
            say("STYLE", style)
    say("P", tr("2 Verstehe die Beschreibung …"))
    emb_file = out / f".{args.prefix}-text.pt"
    code = subprocess.call([sys.executable, os.path.abspath(__file__), "--encode", prompt, "--emb", str(emb_file)])
    if code != 0 or not emb_file.is_file():
        if code == 0:
            say("ERR", tr("Die Beschreibung konnte nicht verarbeitet werden."))
        return 1
    emb = torch.load(emb_file, weights_only=True)
    emb_file.unlink(missing_ok=True)
    say("P", tr("6 Lade das Modell auf die Grafikkarte …"))
    try:
        pipe = load_pipeline()
        embeds, pooled = emb["embeds"].to("cuda"), emb["pooled"].to("cuda")
        strength = max(0.0, min(0.95, args.ref_strength)) if ref is not None else 0.0
        init = None
        if strength > 0:
            # Farben und Bildaufbau der Vorlage mitnehmen: Bild-zu-Bild mit hoher Änderungsstärke
            from diffusers import FluxImg2ImgPipeline
            from PIL import Image
            pipe = FluxImg2ImgPipeline(scheduler=pipe.scheduler, vae=pipe.vae, text_encoder=None, tokenizer=None,
                                       text_encoder_2=None, tokenizer_2=None, transformer=pipe.transformer)
            pipe.set_progress_bar_config(disable=True)
            init = Image.open(ref).convert("RGB").resize((width, height), Image.LANCZOS)
        files = []
        for i in range(count):
            say("P", tr("{v0} Male Bild {v1} von {count} …", v0=10 + int(85 * i / count), v1=i + 1, count=count))
            generator = torch.Generator("cpu").manual_seed(seed + i)
            if init is not None:
                image = pipe(prompt_embeds=embeds, pooled_prompt_embeds=pooled, guidance_scale=0.0, image=init,
                             strength=strength, num_inference_steps=8, width=width, height=height,
                             generator=generator).images[0]
            else:
                image = pipe(prompt_embeds=embeds, pooled_prompt_embeds=pooled, guidance_scale=0.0,
                             num_inference_steps=max(1, min(8, args.steps)), width=width, height=height,
                             generator=generator).images[0]
            name = f"{args.prefix}-{i + 1}.png"
            image.save(out / name)
            files.append({"file": name, "seed": seed + i})
            say("IMG", f"{name} {seed + i}")
    except torch.cuda.OutOfMemoryError:
        say("ERR", tr("Der Grafikspeicher reicht nicht. Bitte andere Programme mit Grafikkarte (Spiele, 3D Studio) schließen oder ein kleineres Format wählen."))
        return 1
    say("P", tr("100 Fertig"))
    say("OK", json.dumps({"files": files, "seconds": int(time.time() - started), "width": width, "height": height}))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare", action="store_true")
    ap.add_argument("--quantize", choices=["transformer", "text_encoder_2"])
    ap.add_argument("--encode", default=None)
    ap.add_argument("--emb", default="")
    ap.add_argument("--prompt", default="")
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--seed", type=int, default=-1)
    ap.add_argument("--width", type=int, default=1024)
    ap.add_argument("--height", type=int, default=1024)
    ap.add_argument("--steps", type=int, default=4)
    ap.add_argument("--out", default="/out")
    ap.add_argument("--prefix", default="bild")
    ap.add_argument("--prepare-style", action="store_true")
    ap.add_argument("--describe-style", default=None)
    ap.add_argument("--ref", default="")
    ap.add_argument("--ref-strength", type=float, default=0.0)
    args = ap.parse_args()
    try:
        if args.encode is not None:
            import torch
            try:
                return encode(args.encode, args.emb)
            except torch.cuda.OutOfMemoryError:
                say("ERR", tr("Der Grafikspeicher reicht nicht. Bitte andere Programme mit Grafikkarte (Spiele, 3D Studio, OBS) schließen und es noch einmal versuchen."))
                return 1
        if args.describe_style:
            import torch
            try:
                return describe_style(args.describe_style, args.emb)
            except torch.cuda.OutOfMemoryError:
                say("ERR", tr("Der Grafikspeicher reicht für die Stil-Erkennung nicht. Bitte andere Programme mit Grafikkarte schließen."))
                return 1
        if args.prepare_style:
            return prepare_style()
        if args.quantize:
            return quantize(args.quantize)
        if args.prepare:
            return prepare()
        if not args.prompt.strip():
            say("ERR", tr("Bitte beschreibe, was auf dem Bild sein soll."))
            return 1
        return generate(args)
    except Exception as error:  # noqa: BLE001 – lesbare Meldung statt Python-Ablaufverfolgung
        say("ERR", f"{type(error).__name__}: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
