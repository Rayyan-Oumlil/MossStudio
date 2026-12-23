"""Validation of what the browser sends. Fails fast with a readable message."""
import base64
import binascii
import random
import re
from dataclasses import dataclass

from .config import CONFIG
from .workflows import MODELS

SAFE_NAME = re.compile(r"^[\w.\- ]+$")
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
VIDEO_STEP = 32  # Wan 2.2 VAE needs sides that are multiples of 32
VIDEO_MAX = 1280


class ValidationError(ValueError):
    """The request is malformed; the message is shown to the user."""


@dataclass(frozen=True)
class GenerateRequest:
    prompt: str
    model: str
    negative: str
    width: int
    height: int
    seed: int
    image_png: bytes | None
    reference_png: bytes | None = None  # original photo, kept as a second reference when editing
    kind: str = "image"  # "image" | "video"
    seconds: int = 2


def to_int(value: object, label: str) -> int:
    try:
        return int(value)  # type: ignore[call-overload]
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{label} invalide.") from exc


def snap_side(value: object, step: int = CONFIG.side_step, max_side: int = CONFIG.max_side) -> int:
    n = (to_int(value, "Dimension") // step) * step
    return max(CONFIG.min_side, min(max_side, n))


def decode_png(data_url: str) -> bytes:
    try:
        raw = base64.b64decode(data_url.split(",", 1)[-1], validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValidationError("La photo n'a pas pu être lue.") from exc
    if not raw.startswith(PNG_MAGIC):
        raise ValidationError("La photo doit être une image PNG valide.")
    return raw


def parse_generate(payload: dict) -> GenerateRequest:
    prompt = str(payload.get("prompt", "")).strip()
    if not prompt:
        raise ValidationError("Écris un prompt.")
    model = str(payload.get("model", "fast"))
    if model not in MODELS:
        raise ValidationError("Modèle inconnu.")
    seed_raw = payload.get("seed")
    seed = to_int(seed_raw, "Seed") if seed_raw not in (None, "") else random.randint(1, 2**31 - 1)
    image = payload.get("image")
    reference = payload.get("reference")
    kind = str(payload.get("kind", "image"))
    if kind not in ("image", "video"):
        raise ValidationError("Type de génération inconnu.")
    video = kind == "video"
    step, max_side = (VIDEO_STEP, VIDEO_MAX) if video else (CONFIG.side_step, CONFIG.max_side)
    seconds = to_int(payload.get("seconds", 2), "Durée")
    if video and not 1 <= seconds <= 5:
        raise ValidationError("La durée doit être de 1 à 5 secondes.")
    return GenerateRequest(
        prompt=prompt,
        model=model,
        negative=str(payload.get("negative", "")).strip(),
        width=snap_side(payload.get("width", 1024), step, max_side),
        height=snap_side(payload.get("height", 1024), step, max_side),
        seed=seed,
        image_png=decode_png(image) if image else None,
        reference_png=decode_png(reference) if reference and image else None,
        kind=kind,
        seconds=seconds,
    )
