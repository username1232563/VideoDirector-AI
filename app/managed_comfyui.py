from __future__ import annotations

"""Private, app-managed ComfyUI runtime for the Windows desktop build.

ComfyUI is installed below the user's VideoDirectorAI data directory and is
started as a hidden child process. It is never opened as a second application.
"""

import json
import os
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(os.environ.get("VIDEODIRECTOR_HOME", Path.home() / "VideoDirectorAI"))
RUNTIME = DATA / "runtime"
COMFY_ROOT = RUNTIME / "ComfyUI"
ARCHIVE = RUNTIME / "ComfyUI_windows_portable_nvidia.7z"
SEVEN_ZIP = RUNTIME / "7zr.exe"
BASE_URL = "http://127.0.0.1:8188"
PORTABLE_URL = "https://github.com/Comfy-Org/ComfyUI/releases/latest/download/ComfyUI_windows_portable_nvidia.7z"
SEVEN_ZIP_URL = "https://www.7-zip.org/a/7zr.exe"
_LOCK = threading.RLock()
_PROCESS = None
_STATE = {
    "status": "not_started",
    "step": "Waiting for first launch",
    "progress": 0,
    "error": "",
    "installed": False,
    "running": False,
    "updated_at": None,
}
_WORKER = None


def _set(**values):
    with _LOCK:
        _STATE.update(values)
        _STATE["updated_at"] = datetime.now(timezone.utc).isoformat()


def _log(message):
    RUNTIME.mkdir(parents=True, exist_ok=True)
    with (RUNTIME / "comfyui-manager.log").open("a", encoding="utf-8") as f:
        f.write(datetime.now(timezone.utc).isoformat() + " " + str(message)[:2000] + "\n")


def _url_ok(path="/system_stats", timeout=2):
    try:
        req = urllib.request.Request(BASE_URL + path, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status == 200
    except Exception:
        return False


def _download(url, target, label, minimum_bytes=1024):
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    _log("Downloading " + label + " from " + url)
    request = urllib.request.Request(url, headers={"User-Agent": "VideoDirectorAI/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=90) as response, partial.open("wb") as output:
            total = int(response.headers.get("Content-Length", "0") or 0)
            received = 0
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                output.write(chunk)
                received += len(chunk)
                if total:
                    _set(step="Downloading " + label, progress=min(45, int(received * 45 / total)))
        if partial.stat().st_size < minimum_bytes:
            raise RuntimeError(label + " download was unexpectedly small.")
        partial.replace(target)
    except Exception:
        partial.unlink(missing_ok=True)
        raise
    _log("Downloaded " + label)


def _find_portable_root(extract_dir):
    candidates = [extract_dir, *extract_dir.iterdir()]
    for candidate in candidates:
        if (candidate / "python_embeded" / "python.exe").is_file() and (candidate / "ComfyUI" / "main.py").is_file():
            return candidate
    raise RuntimeError("The official ComfyUI archive did not contain the expected portable Python and ComfyUI files.")


def install():
    if os.name != "nt":
        raise RuntimeError("The managed ComfyUI portable runtime currently supports Windows only.")
    python_exe = COMFY_ROOT / "python_embeded" / "python.exe"
    main_py = COMFY_ROOT / "ComfyUI" / "main.py"
    if python_exe.is_file() and main_py.is_file():
        _set(installed=True, status="installed", step="ComfyUI portable runtime is installed", progress=100)
        return str(COMFY_ROOT)

    RUNTIME.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(DATA).free
    if free < 18 * 1024**3:
        raise RuntimeError("At least 18 GB of free disk space is recommended to download and extract the ComfyUI portable runtime. Free up disk space and restart VideoDirector-AI.")

    _set(status="installing", step="Preparing the built-in ComfyUI engine", progress=2, error="")
    if not SEVEN_ZIP.is_file():
        _download(SEVEN_ZIP_URL, SEVEN_ZIP, "7-Zip extraction helper", 100_000)
    if not ARCHIVE.is_file():
        _download(PORTABLE_URL, ARCHIVE, "official ComfyUI NVIDIA portable package", 100_000)

    extract_dir = RUNTIME / "comfyui-extract"
    if extract_dir.exists():
        shutil.rmtree(extract_dir, ignore_errors=True)
    extract_dir.mkdir(parents=True, exist_ok=True)
    _set(step="Unpacking ComfyUI inside VideoDirector-AI", progress=55)
    proc = subprocess.run(
        [str(SEVEN_ZIP), "x", "-y", "-bd", "-o" + str(extract_dir), str(ARCHIVE)],
        capture_output=True, text=True, timeout=7200,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if proc.returncode:
        raise RuntimeError("Could not unpack the ComfyUI runtime: " + (proc.stderr or proc.stdout or "7-Zip failed")[-1500:])

    source = _find_portable_root(extract_dir)
    staging = RUNTIME / "ComfyUI-installing"
    if staging.exists():
        shutil.rmtree(staging, ignore_errors=True)
    if source == extract_dir:
        shutil.copytree(source, staging, dirs_exist_ok=True)
    else:
        shutil.move(str(source), str(staging))
    if COMFY_ROOT.exists():
        shutil.rmtree(COMFY_ROOT, ignore_errors=True)
    staging.replace(COMFY_ROOT)
    shutil.rmtree(extract_dir, ignore_errors=True)

    if not python_exe.is_file() or not main_py.is_file():
        raise RuntimeError("ComfyUI installation verification failed: required files are missing.")
    _set(installed=True, status="installed", step="ComfyUI is installed inside VideoDirector-AI", progress=100)
    _log("ComfyUI portable runtime installed at " + str(COMFY_ROOT))
    return str(COMFY_ROOT)


def start():
    global _PROCESS
    if _url_ok():
        _set(installed=True, running=True, status="ready", step="ComfyUI engine is ready", progress=100, error="")
        return True
    if os.name != "nt":
        raise RuntimeError("Managed ComfyUI startup currently supports Windows only.")
    python_exe = COMFY_ROOT / "python_embeded" / "python.exe"
    main_py = COMFY_ROOT / "ComfyUI" / "main.py"
    if not python_exe.is_file() or not main_py.is_file():
        install()
    if _PROCESS is not None and _PROCESS.poll() is None:
        pass
    else:
        log_path = RUNTIME / "comfyui-process.log"
        log_file = log_path.open("a", encoding="utf-8")
        command = [
            str(python_exe), "-s", str(main_py),
            "--windows-standalone-build", "--listen", "127.0.0.1",
            "--port", "8188", "--disable-auto-launch",
        ]
        _log("Starting private ComfyUI child process.")
        _PROCESS = subprocess.Popen(
            command, cwd=str(COMFY_ROOT), stdin=subprocess.DEVNULL,
            stdout=log_file, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    _set(status="starting", step="Starting the built-in ComfyUI engine", progress=90, installed=True, running=False)
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        if _PROCESS is not None and _PROCESS.poll() is not None:
            raise RuntimeError("ComfyUI stopped during startup. Check the in-app runtime log for details.")
        if _url_ok():
            _set(status="ready", step="Built-in ComfyUI engine is ready", progress=100, running=True, installed=True, error="")
            _log("ComfyUI health check passed.")
            return True
        time.sleep(2)
    raise RuntimeError("ComfyUI did not become ready within 4 minutes. Check the in-app runtime log.")


def _worker():
    try:
        _set(status="installing", step="Preparing ComfyUI", progress=1, error="")
        install()
        start()
    except Exception as exc:
        _set(status="failed", step="ComfyUI setup failed", error=str(exc)[:3000], running=False)
        _log("ERROR: " + str(exc))


def ensure_started():
    """Start install/boot once in the background; safe to call on app startup."""
    global _WORKER
    if _url_ok():
        _set(installed=True, running=True, status="ready", step="Built-in ComfyUI engine is ready", progress=100)
        return
    with _LOCK:
        if _WORKER is not None and _WORKER.is_alive():
            return
        _WORKER = threading.Thread(target=_worker, name="VideoDirector-ComfyUI", daemon=True)
        _WORKER.start()


def snapshot():
    with _LOCK:
        result = dict(_STATE)
    result["installed"] = result["installed"] or (
        (COMFY_ROOT / "python_embeded" / "python.exe").is_file()
        and (COMFY_ROOT / "ComfyUI" / "main.py").is_file()
    )
    result["running"] = _url_ok()
    if result["running"]:
        result["status"] = "ready"
        result["step"] = "Built-in ComfyUI engine is ready"
        result["progress"] = 100
    result["runtime_path"] = str(COMFY_ROOT)
    result["log_path"] = str(RUNTIME / "comfyui-process.log")
    return result
