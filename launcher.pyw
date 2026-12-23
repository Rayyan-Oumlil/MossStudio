"""Double-click entry point: starts ComfyUI + the Studio server, opens an app window,
and shuts both down when the window is closed (frees the GPU)."""
import ctypes
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
COMFY_DIR = Path(os.environ.get("MOSS_COMFY_DIR", Path.home() / "ComfyUI"))
PY = COMFY_DIR / "venv" / "Scripts" / "python.exe"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PROFILE = HERE / ".app-profile"
NO_WINDOW = subprocess.CREATE_NO_WINDOW


def up(url: str) -> bool:
    try:
        urllib.request.urlopen(url, timeout=1.5)
        return True
    except OSError:
        return False


def wait_for(url: str, seconds: int) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if up(url):
            return True
        time.sleep(0.5)
    return False


def start_comfy() -> subprocess.Popen:
    return subprocess.Popen(
        [str(PY), "main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch"],
        cwd=COMFY_DIR, creationflags=NO_WINDOW)


def fail(msg: str) -> None:
    ctypes.windll.user32.MessageBoxW(0, msg, "MOSS Studio", 0x10)
    sys.exit(1)


def main() -> None:
    started: list[subprocess.Popen] = []
    if not PY.exists():
        fail(f"ComfyUI introuvable : {PY}")
    if not up("http://127.0.0.1:8188/system_stats"):
        started.append(start_comfy())
    if not up("http://127.0.0.1:7860/api/models"):
        started.append(subprocess.Popen([str(PY), "-m", "server"], cwd=HERE, creationflags=NO_WINDOW))
    if not wait_for("http://127.0.0.1:7860/api/models", 20):
        fail("Le serveur de MOSS Studio n'a pas démarré.")
    comfy_ok = wait_for("http://127.0.0.1:8188/system_stats", 120)

    browser = EDGE if EDGE.exists() else CHROME
    if not browser.exists():
        fail("Ni Edge ni Chrome n'ont été trouvés.")
    win = subprocess.Popen([str(browser), "--app=http://127.0.0.1:7860", f"--user-data-dir={PROFILE}",
                            "--window-size=1320,860", "--no-first-run", "--disable-features=Translate"])
    if not comfy_ok:
        ctypes.windll.user32.MessageBoxW(0, "ComfyUI met du temps à démarrer. Réessaie dans un instant.", "MOSS Studio", 0x30)
    # Watchdog: if ComfyUI stops while the window is open, start it again.
    while win.poll() is None:
        time.sleep(5)
        if not up("http://127.0.0.1:8188/system_stats"):
            started.append(start_comfy())
    for p in started:
        p.terminate()


if __name__ == "__main__":
    main()
