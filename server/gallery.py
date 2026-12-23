"""The gallery is a view of the save folder (ComfyUI/output): list, serve, delete, open in Explorer."""
import os
import re
from dataclasses import dataclass
from pathlib import Path

from .config import CONFIG, TMP_PREFIX

SAFE_NAME = re.compile(r"^[\w.\- ]+$")
SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".webm"}
CONTENT_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
                 ".mp4": "video/mp4", ".webm": "video/webm"}


@dataclass(frozen=True)
class GalleryItem:
    name: str
    size: int
    modified: float


def list_images() -> list[GalleryItem]:
    folder = CONFIG.save_dir
    if not folder.is_dir():
        return []
    items = [GalleryItem(p.name, p.stat().st_size, p.stat().st_mtime)
             for p in folder.iterdir()
             if p.is_file() and p.suffix.lower() in SUFFIXES and not p.name.startswith(TMP_PREFIX)]
    return sorted(items, key=lambda i: i.modified, reverse=True)


def resolve(name: str) -> Path | None:
    """A file of the save folder, or None. Never accepts a path, only a plain file name."""
    if not SAFE_NAME.match(name) or name.startswith(TMP_PREFIX) or Path(name).suffix.lower() not in SUFFIXES:
        return None
    path = CONFIG.save_dir / name
    return path if path.is_file() else None


def delete(name: str) -> bool:
    path = resolve(name)
    if path is None:
        return False
    path.unlink()
    return True


def open_folder() -> None:
    CONFIG.save_dir.mkdir(parents=True, exist_ok=True)
    os.startfile(CONFIG.save_dir)  # noqa: S606 (Windows only; the path is our own config, not user input)
