"""Privacy rule: nothing is kept on disk unless the user clicks "Télécharger".

Uploads and previews live in ComfyUI's temp folder and are deleted as soon as they are consumed.
"""
import logging
import re
import time
from pathlib import Path

from .config import CONFIG, TMP_PREFIX

log = logging.getLogger("moss-studio")
SAFE_NAME = re.compile(r"^[\w.\- ]+$")


def purge_temp(filename: str) -> None:
    """Delete one file from ComfyUI's temp folder. Silently ignores anything unsafe or missing."""
    if not SAFE_NAME.match(filename):
        return
    path = CONFIG.temp_dir / filename
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        log.warning("Suppression impossible de %s : %s", filename, exc)


def purge_render(name: str) -> None:
    """Delete a video render that ComfyUI wrote to the save folder under the temporary prefix."""
    if SAFE_NAME.match(name) and name.startswith(TMP_PREFIX):
        (CONFIG.save_dir / name).unlink(missing_ok=True)


def purge_all_renders() -> None:
    """Startup cleanup: renders left behind by a crash must never linger in the gallery folder."""
    if CONFIG.save_dir.is_dir():
        for path in CONFIG.save_dir.glob(f"{TMP_PREFIX}*"):
            path.unlink(missing_ok=True)


def save_download(data: bytes, seed: int, ext: str = "png") -> Path:
    """Write a file the user chose to keep. The file name is generated here, never taken from the client."""
    CONFIG.save_dir.mkdir(parents=True, exist_ok=True)
    path = CONFIG.save_dir / f"moss_{seed}_{time.strftime('%Y%m%d_%H%M%S')}.{ext}"
    path.write_bytes(data)
    return path
