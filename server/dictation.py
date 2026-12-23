"""Local speech-to-text with faster-whisper. Audio never leaves this machine."""
import io
import logging
import threading

log = logging.getLogger("moss-studio")

MODEL_SIZE = "small"  # ~480 MB, good French accuracy on CPU


class DictationUnavailable(Exception):
    """faster-whisper is not installed; the message tells the user what to do."""


_model = None
_lock = threading.Lock()


def is_available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except ImportError:
        return False


def _load():
    global _model
    with _lock:
        if _model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise DictationUnavailable(
                    "La dictée n'est pas installée (paquet faster-whisper manquant).") from exc
            log.info("Chargement de Whisper (%s)…", MODEL_SIZE)
            # CPU on purpose: keeps the GPU free for image generation.
            _model = WhisperModel(MODEL_SIZE, device="cpu", compute_type="int8")
        return _model


def transcribe(audio: bytes, translate_to_english: bool) -> str:
    model = _load()
    segments, info = model.transcribe(
        io.BytesIO(audio),
        task="translate" if translate_to_english else "transcribe",
        vad_filter=True,
        beam_size=5,
    )
    text = " ".join(s.text.strip() for s in segments).strip()
    log.info("Dictée (%s) : %d caractères", info.language, len(text))
    return text
