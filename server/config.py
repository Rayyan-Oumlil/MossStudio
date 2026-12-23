"""Static configuration. Everything is local: nothing here points outside 127.0.0.1."""
import os
from dataclasses import dataclass
from pathlib import Path


# Videos are rendered into the save folder under this prefix, read once, then deleted (privacy rule).
TMP_PREFIX = "moss_tmp_"


@dataclass(frozen=True)
class Config:
    host: str = "127.0.0.1"
    port: int = int(os.environ.get("MOSS_PORT", "7860"))
    comfy_url: str = "http://127.0.0.1:8188"
    comfy_dir: Path = Path(os.environ.get("MOSS_COMFY_DIR", r"C:\Users\rayya\ComfyUI"))
    web_dir: Path = Path(__file__).resolve().parent.parent / "web"
    assets_dir: Path = Path(__file__).resolve().parent.parent / "assets"
    max_body_bytes: int = 40 * 1024 * 1024
    comfy_timeout_s: float = 30.0
    min_side: int = 256
    max_side: int = 2048
    side_step: int = 16

    @property
    def temp_dir(self) -> Path:
        return self.comfy_dir / "temp"

    @property
    def save_dir(self) -> Path:
        return self.comfy_dir / "output"


CONFIG = Config()
