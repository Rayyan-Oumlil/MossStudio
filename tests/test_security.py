import sys
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server import app  # noqa: E402


@pytest.fixture
def port(monkeypatch):
    monkeypatch.setattr(app.gallery, "open_folder", lambda: None)
    monkeypatch.setattr(app.gallery, "delete", lambda name: True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()
    server.server_close()


def status(port, method, path, headers=None):
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request(method, path, headers=headers or {})
    code = conn.getresponse().status
    conn.close()
    return code


@pytest.mark.parametrize("method,path", [("GET", "/"), ("POST", "/api/gallery/open"),
                                         ("DELETE", "/api/gallery?name=a.png")])
def test_foreign_host_is_refused(port, method, path):
    assert status(port, method, path, {"Host": f"evil.example:{port}"}) == 403


@pytest.mark.parametrize("headers", [{"Origin": "https://evil.example"}, {"Origin": "null"},
                                     {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}])
@pytest.mark.parametrize("method,path", [("GET", "/api/models"), ("POST", "/api/gallery/open"),
                                         ("DELETE", "/api/gallery?name=a.png")])
def test_cross_site_request_is_refused(port, method, path, headers):
    assert status(port, method, path, headers) == 403


def test_the_app_itself_is_allowed(port):
    for host in (f"127.0.0.1:{port}", f"localhost:{port}"):
        own = {"Host": host, "Origin": f"http://{host}", "Sec-Fetch-Site": "same-origin"}
        assert status(port, "POST", "/api/gallery/open", own) == 200
        assert status(port, "DELETE", "/api/gallery?name=a.png", own) == 200
    assert status(port, "GET", "/", {"Sec-Fetch-Site": "none"}) == 200
    assert status(port, "GET", "/api/models") == 200  # the launcher sends neither header


@pytest.mark.parametrize("url_path", ["/\\\\attacker\\share\\x", "/C:/Windows/win.ini", "/js\\api.js",
                                      "/../server/app.py", "/js/../index.html", "/a\x00b"])
def test_unsafe_static_path_never_touches_the_disk(monkeypatch, url_path):
    def touched(*args, **kwargs):
        raise AssertionError("filesystem accessed for an unsafe path")

    monkeypatch.setattr(Path, "resolve", touched)
    monkeypatch.setattr(Path, "is_file", touched)
    assert app.resolve_static(url_path) is None


def test_normal_static_paths_still_resolve():
    assert app.resolve_static("/js/api.js") is not None
    assert app.resolve_static("/icon.png") is not None
