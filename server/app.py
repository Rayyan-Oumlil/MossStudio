"""HTTP layer: static files plus a small JSON API in front of ComfyUI."""
import json
import logging
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PureWindowsPath

from . import dictation, files, gallery, workflows
from .comfy import ComfyClient, ComfyError
from .config import CONFIG
from .schemas import PNG_MAGIC, SAFE_NAME, ValidationError, parse_generate

log = logging.getLogger("moss-studio")
comfy = ComfyClient()
uploads: dict[str, list[str]] = {}  # prompt_id -> temp file of the user's photo, deleted when the job ends

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
}


def resolve_static(url_path: str) -> Path | None:
    """Map a URL to a file inside web/ or assets/, refusing anything that escapes them."""
    rel = "index.html" if url_path == "/" else url_path.lstrip("/")
    # Checked before touching the disk: on Windows, merely resolving a UNC path contacts the remote host.
    if any(c in rel for c in "\\:\0") or ".." in PureWindowsPath(rel).parts:
        return None
    for root in (CONFIG.web_dir, CONFIG.assets_dir):
        candidate = (root / rel).resolve()
        if candidate.is_file() and candidate.is_relative_to(root.resolve()):
            return candidate
    return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: object) -> None:  # silence default stderr access log
        log.debug(fmt, *args)

    def _refuse_foreign(self) -> bool:
        """403 for anything but the app itself: a foreign Host is DNS rebinding, a foreign Origin is CSRF."""
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        if (self.headers.get("Host") in hosts
                and (origin is None or origin in {f"http://{h}" for h in hosts})
                and self.headers.get("Sec-Fetch-Site") in (None, "same-origin", "none")):
            return False
        self._json(403, {"error": "Requête refusée."})
        return True

    # ---- responses
    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj: dict) -> None:
        self._send(code, json.dumps(obj).encode(), "application/json")

    # ---- routes
    def do_GET(self) -> None:
        if self._refuse_foreign():
            return
        url = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(url.query)
        try:
            if url.path == "/api/health":
                return self._json(200, {"comfy": comfy.is_up(), "dictation": dictation.is_available()})
            if url.path == "/api/gallery":
                items = [{"name": i.name, "size": i.size, "modified": i.modified} for i in gallery.list_images()]
                return self._json(200, {"folder": str(CONFIG.save_dir), "items": items})
            if url.path == "/api/gallery/file":
                path = gallery.resolve(query["name"][0])
                if path is None:
                    return self._json(404, {"error": "Image introuvable."})
                return self._send(200, path.read_bytes(), gallery.CONTENT_TYPES[path.suffix.lower()])
            if url.path == "/api/models":
                return self._json(200, {k: v for k, v in workflows.MODELS.items()})
            if url.path == "/api/status":
                prompt_id = query["id"][0]
                job = comfy.result(prompt_id)
                if job.state != "running" and prompt_id in uploads:
                    for name in uploads.pop(prompt_id):
                        files.purge_temp(name)
                return self._json(200, {"state": job.state, "file": job.filename, "sub": job.subfolder,
                                        "type": job.image_type, "detail": job.detail})
            if url.path == "/api/image":
                name, sub = query["file"][0], query.get("sub", [""])[0]
                kind = query.get("type", ["temp"])[0]
                if kind not in ("temp", "output") or not SAFE_NAME.match(name) or (sub and not SAFE_NAME.match(sub)):
                    return self._json(400, {"error": "Nom de fichier invalide."})
                data = comfy.view(name, sub, kind)
                if kind == "temp":
                    files.purge_temp(name)  # privacy rule: the preview is read once, then gone from disk
                else:
                    files.purge_render(name)  # same rule for video renders (temporary prefix only)
                ctype = gallery.CONTENT_TYPES.get(Path(name).suffix.lower(), "image/png")
                return self._send(200, data, ctype)
            static = resolve_static(url.path)
            if static:
                ctype = CONTENT_TYPES.get(static.suffix, "application/octet-stream")
                return self._send(200, static.read_bytes(), ctype)
            self._json(404, {"error": "Introuvable."})
        except (KeyError, IndexError):
            self._json(400, {"error": "Requête incomplète."})
        except ComfyError as exc:
            self._json(502, {"error": str(exc)})

    def _transcribe(self, length: int) -> None:
        translate = "translate=1" in self.path
        try:
            text = dictation.transcribe(self.rfile.read(length), translate)
            self._json(200, {"text": text})
        except dictation.DictationUnavailable as exc:
            self._json(501, {"error": str(exc)})
        except Exception as exc:  # decoding or model failure: report, never crash the server
            log.exception("Dictation failed")
            self._json(500, {"error": f"La transcription a échoué : {exc}"})

    def _save(self, length: int) -> None:
        """The only place an image is written to disk, and only when the user clicks Télécharger."""
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        data = self.rfile.read(length)
        ext = query.get("ext", ["png"])[0]
        is_png = ext == "png" and data.startswith(PNG_MAGIC)
        is_mp4 = ext == "mp4" and data[4:8] == b"ftyp"
        if not (is_png or is_mp4):
            return self._json(400, {"error": "Fichier image PNG ou vidéo MP4 attendu."})
        try:
            seed = int(query.get("seed", ["0"])[0])
            self._json(200, {"path": str(files.save_download(data, seed, ext))})
        except (ValueError, OSError) as exc:
            self._json(500, {"error": f"Enregistrement impossible : {exc}"})

    def do_DELETE(self) -> None:
        if self._refuse_foreign():
            return
        url = urllib.parse.urlparse(self.path)
        if url.path != "/api/gallery":
            return self._json(404, {"error": "Introuvable."})
        name = urllib.parse.parse_qs(url.query).get("name", [""])[0]
        if gallery.delete(name):
            return self._json(200, {"ok": True})
        self._json(404, {"error": "Image introuvable."})

    def do_POST(self) -> None:
        if self._refuse_foreign():
            return
        route = urllib.parse.urlparse(self.path).path
        if route == "/api/gallery/open":
            gallery.open_folder()
            return self._json(200, {"ok": True})
        if route not in ("/api/generate", "/api/transcribe", "/api/save"):
            return self._json(404, {"error": "Introuvable."})
        length = int(self.headers.get("Content-Length", 0))
        if not 0 < length <= CONFIG.max_body_bytes:
            return self._json(413, {"error": "Requête vide ou trop volumineuse (40 Mo max)."})
        if route == "/api/transcribe":
            return self._transcribe(length)
        if route == "/api/save":
            return self._save(length)
        try:
            req = parse_generate(json.loads(self.rfile.read(length)))
            plain_names: list[str] = []
            annotated = reference = None
            if req.image_png is not None:
                annotated, plain = comfy.upload_png(req.image_png)
                plain_names.append(plain)
            if req.reference_png is not None:
                reference, plain = comfy.upload_png(req.reference_png)
                plain_names.append(plain)
            if req.kind == "video":
                graph = workflows.image_to_video(req.prompt, req.negative, annotated, req.width, req.height,
                                                 req.seconds, req.seed)
            elif annotated:
                graph = workflows.edit_image(req.prompt, annotated, req.seed, req.model, reference)
            else:
                graph = workflows.text_to_image(req.model, req.prompt, req.negative, req.width, req.height, req.seed)
            try:
                prompt_id = comfy.queue(graph)
            except ComfyError:
                for name in plain_names:
                    files.purge_temp(name)
                raise
            if plain_names:
                uploads[prompt_id] = plain_names
            self._json(200, {"id": prompt_id, "seed": req.seed})
        except (ValidationError, json.JSONDecodeError) as exc:
            self._json(400, {"error": str(exc)})
        except ComfyError as exc:
            log.error("ComfyUI error: %s", exc)
            self._json(502, {"error": str(exc)})


def serve() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    files.purge_all_renders()
    log.info("MOSS Studio : http://%s:%d (local uniquement)", CONFIG.host, CONFIG.port)
    ThreadingHTTPServer((CONFIG.host, CONFIG.port), Handler).serve_forever()
