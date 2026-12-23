"""Thin client for the local ComfyUI HTTP API."""
import json
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass

from .config import CONFIG


class ComfyError(Exception):
    """ComfyUI is unreachable or rejected the request."""


@dataclass(frozen=True)
class JobResult:
    state: str  # "running" | "done" | "error"
    filename: str = ""
    subfolder: str = ""
    image_type: str = "temp"
    detail: str = ""


class ComfyClient:
    def __init__(self, base_url: str = CONFIG.comfy_url, timeout: float = CONFIG.comfy_timeout_s) -> None:
        self._base = base_url
        self._timeout = timeout

    def _request(self, path: str, data: bytes | None = None, headers: dict[str, str] | None = None) -> bytes:
        req = urllib.request.Request(self._base + path, data=data, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            body = exc.read().decode(errors="replace")[:1500]
            raise ComfyError(f"ComfyUI a refusé la requête : {body}") from exc
        except OSError as exc:
            raise ComfyError("ComfyUI ne répond pas. Vérifie qu'il est démarré.") from exc

    def is_up(self) -> bool:
        try:
            self._request("/system_stats")
            return True
        except ComfyError:
            return False

    def upload_png(self, png: bytes) -> tuple[str, str]:
        """Upload to ComfyUI's temp folder (not input/). Returns (name for LoadImage, plain file name)."""
        name = f"studio_{uuid.uuid4().hex[:10]}.png"
        boundary = uuid.uuid4().hex
        type_part = (f'--{boundary}\r\nContent-Disposition: form-data; name="type"\r\n\r\ntemp\r\n').encode()
        head = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\n'
                "Content-Type: image/png\r\n\r\n").encode()
        body = type_part + head + png + f"\r\n--{boundary}--\r\n".encode()
        raw = self._request("/upload/image", body, {"Content-Type": f"multipart/form-data; boundary={boundary}"})
        stored = str(json.loads(raw)["name"])
        return f"{stored} [temp]", stored

    def queue(self, graph: dict) -> str:
        raw = self._request("/prompt", json.dumps({"prompt": graph}).encode(), {"Content-Type": "application/json"})
        return str(json.loads(raw)["prompt_id"])

    def result(self, prompt_id: str) -> JobResult:
        history = json.loads(self._request(f"/history/{urllib.parse.quote(prompt_id)}"))
        entry = history.get(prompt_id)
        if not entry:
            return JobResult("running")
        if entry.get("status", {}).get("status_str") == "error":
            return JobResult("error", detail="ComfyUI a signalé une erreur pendant la génération.")
        images = [img for out in entry.get("outputs", {}).values() for img in out.get("images", [])]
        if not images:
            return JobResult("running")
        first = images[0]
        return JobResult("done", first["filename"], first.get("subfolder", ""), first.get("type", "temp"))

    def view(self, filename: str, subfolder: str, image_type: str) -> bytes:
        query = urllib.parse.urlencode({"filename": filename, "subfolder": subfolder, "type": image_type})
        return self._request(f"/view?{query}")
