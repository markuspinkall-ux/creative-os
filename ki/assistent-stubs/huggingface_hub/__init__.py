"""Platzhalter: Gibeon lädt das Spracherkennungs-Modell über creative-ki-setup (feste Quelle mit
Prüfsumme) – faster-whisper soll selbst nie etwas aus dem Internet holen."""


class _Fehler(Exception):
    pass


class utils:  # noqa: N801 – so heißt es in huggingface_hub
    LocalEntryNotFoundError = _Fehler


def snapshot_download(*_args, **_kwargs):
    raise RuntimeError("Gibeon OS lädt Modelle nur über creative-ki-setup.")
