from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

import agent

DATA = Path(os.environ.get("VIDEODIRECTOR_HOME", Path.home() / "VideoDirectorAI"))
APP_ROOT = Path(__file__).resolve().parents[1]
STATE_LOCK = threading.Lock()
STATE = {
    "running": False, "status": "idle", "step": "", "progress": 0,
    "logs": [], "error": "", "started_at": None, "finished_at": None,
    "installed": {}
}

PIPER_REPO = "https://huggingface.co/rasmusjs/nb_NO-vox-medium/resolve/main"
PIPER_FILES = ("nb_NO-vox-medium.onnx", "nb_NO-vox-medium.onnx.json")


def _log(message: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
    with STATE_LOCK:
        STATE["logs"].append({"time": stamp, "message": str(message)[:1200]})
        STATE["logs"] = STATE["logs"][-250:]


def snapshot() -> dict:
    with STATE_LOCK:
        result = json.loads(json.dumps(STATE))
    settings = agent.get_settings()
    piper_model = Path(settings.get("piper_model_path", "")) if settings.get("piper_model_path") else None
    piper_python = Path(settings.get("piper_python_path", "")) if settings.get("piper_python_path") else None
    muse_root = Path(settings.get("musetalk_dir", "")) if settings.get("musetalk_dir") else None
    result["detected"] = {
        "piper": bool(piper_model and piper_model.is_file() and piper_python and piper_python.is_file()),
        "musetalk": bool(muse_root and (muse_root / "scripts" / "inference.py").is_file()
                         and settings.get("musetalk_python") and Path(settings["musetalk_python"]).is_file()
                         and settings.get("musetalk_unet") and Path(settings["musetalk_unet"]).is_file()
                         and settings.get("musetalk_unet_config") and Path(settings["musetalk_unet_config"]).is_file()
                         and settings.get("musetalk_whisper_dir") and Path(settings["musetalk_whisper_dir"]).is_dir())
    }
    return result


def _run(command, *, cwd=None, env=None, label="Running command", timeout=None):
    _log(label + ": " + " ".join(map(str, command)))
    proc = subprocess.Popen(
        list(map(str, command)), cwd=str(cwd) if cwd else None, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace", bufsize=1,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    )
    lines = []
    def read_output():
        for line in proc.stdout:
            line = line.rstrip()
            if line:
                lines.append(line)
                _log(line)
    reader = threading.Thread(target=read_output, daemon=True)
    reader.start()
    try:
        code = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        reader.join(timeout=5)
        raise RuntimeError(label + " timed out after " + str(timeout) + " seconds.")
    reader.join(timeout=10)
    if code:
        tail = "\n".join(lines[-30:])
        raise RuntimeError(label + " failed (exit " + str(code) + ").\n" + tail[-5000:])
    return "\n".join(lines)


def _download(url: str, dest: Path, label: str):
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = dest.with_suffix(dest.suffix + ".part")
    _log("Downloading " + label)
    request = urllib.request.Request(url, headers={"User-Agent": "VideoDirectorAI/0.3"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response, temp.open("wb") as out:
            total = int(response.headers.get("Content-Length", "0") or 0)
            done = 0
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if total:
                    _log(label + ": " + str(round(done * 100 / total)) + "% (" + str(done // (1024 * 1024)) + " MB)")
        if temp.stat().st_size < 1000:
            raise RuntimeError("Downloaded file is unexpectedly small: " + label)
        temp.replace(dest)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    _log("Downloaded " + label)


def _python_launcher(version="3.11"):
    launcher = shutil.which("py")
    if launcher:
        command = [launcher, "-" + version]
    else:
        python = shutil.which("python")
        if not python:
            raise RuntimeError("Python " + version + " is required. Install it and retry from the in-app Setup Center.")
        command = [python]
    try:
        check = subprocess.run(command + ["-c", "import sys; print(str(sys.version_info.major)+'.'+str(sys.version_info.minor))"],
                               capture_output=True, text=True, timeout=20)
        actual = check.stdout.strip()
    except Exception as exc:
        raise RuntimeError("Could not verify Python " + version + ": " + str(exc))
    if check.returncode or actual != version:
        raise RuntimeError("This setup requires Python " + version + ". Detected " + (actual or "an unavailable Python runtime") + ".")
    return command


def _install_piper():
    with STATE_LOCK:
        STATE["step"] = "Installing Norwegian Piper voice"
        STATE["progress"] = 5
    python = _python_launcher("3.11")
    piper_venv = DATA / "venvs" / "piper"
    piper_python = piper_venv / "Scripts" / "python.exe" if os.name == "nt" else piper_venv / "bin" / "python"
    if not piper_python.is_file():
        _run(python + ["-m", "venv", str(piper_venv)], label="Creating isolated Piper environment", timeout=300)
    _run([str(piper_python), "-m", "pip", "install", "--upgrade", "pip", "piper-tts"], label="Installing Piper TTS", timeout=1800)
    voice_dir = DATA / "models" / "piper" / "nb_NO-vox-medium"
    for filename in PIPER_FILES:
        _download(PIPER_REPO + "/" + filename, voice_dir / filename, filename)
    settings = agent.get_settings()
    settings["piper_model_path"] = str(voice_dir / PIPER_FILES[0])
    settings["piper_python_path"] = str(piper_python)
    agent.save_settings(settings)
    # A real synthesis smoke test proves the runtime, model and config work together.
    test_wav = DATA / "setup-tests" / "piper-smoke-test.wav"
    test_wav.parent.mkdir(parents=True, exist_ok=True)
    _run([str(piper_python), "-m", "piper", "-m", str(voice_dir / PIPER_FILES[0]),
                   "-f", str(test_wav), "--", "Dette er en test av den norske stemmen."],
         label="Testing Norwegian Piper voice", timeout=300)
    if not test_wav.is_file() or test_wav.stat().st_size < 1000:
        raise RuntimeError("Piper smoke test did not produce a valid WAV file.")
    with STATE_LOCK:
        STATE["installed"]["piper"] = True
        STATE["progress"] = 35
    _log("Piper and Norwegian Bokmål voice are installed and passed a synthesis test.")


def _install_musetalk():
    with STATE_LOCK:
        STATE["step"] = "Preparing MuseTalk environment"
        STATE["progress"] = 40
    if os.name != "nt":
        raise RuntimeError("The automated MuseTalk installer currently targets Windows. Piper can still be installed separately.")
    git = shutil.which("git")
    if not git:
        raise RuntimeError("Git is required for MuseTalk. Install Git for Windows and retry.")
    py = _python_launcher("3.10")
    root = DATA / "tools" / "MuseTalk"
    root.parent.mkdir(parents=True, exist_ok=True)
    if not (root / "scripts" / "inference.py").is_file():
        if root.exists():
            shutil.rmtree(root, ignore_errors=True)
        _run([git, "clone", "--depth", "1", "https://github.com/TMElyralab/MuseTalk.git", str(root)],
             label="Downloading MuseTalk source", timeout=1800)
    venv = DATA / "venvs" / "musetalk"
    vpy = venv / "Scripts" / "python.exe"
    if not vpy.is_file():
        _run(py + ["-m", "venv", str(venv)], label="Creating isolated MuseTalk Python 3.10 environment", timeout=300)
    with STATE_LOCK:
        STATE["step"] = "Installing MuseTalk dependencies"
        STATE["progress"] = 48
    _run([str(vpy), "-m", "pip", "install", "--upgrade", "pip", "setuptools", "wheel"],
         label="Updating MuseTalk package installer", timeout=900)
    # MuseTalk's published environment targets CUDA 11.7-era dependencies.
    # Install a CUDA 11.8 PyTorch build suitable for RTX 40-series cards first.
    _run([str(vpy), "-m", "pip", "install", "torch==2.0.1", "torchvision==0.15.2",
          "--index-url", "https://download.pytorch.org/whl/cu118"],
         label="Installing MuseTalk PyTorch CUDA runtime", timeout=3600)
    _run([str(vpy), "-m", "pip", "install", "-r", str(root / "requirements.txt")],
         label="Installing MuseTalk requirements", timeout=3600)
    _run([str(vpy), "-m", "pip", "install", "--no-cache-dir", "-U", "openmim"],
         label="Installing OpenMIM", timeout=1200)
    _run([str(vpy), "-m", "mim", "install", "mmengine"],
         label="Installing MMEngine", timeout=1800)
    _run([str(vpy), "-m", "mim", "install", "mmcv==2.0.1"],
         label="Installing MMCV", timeout=2400)
    _run([str(vpy), "-m", "mim", "install", "mmdet==3.1.0"],
         label="Installing MMDetection", timeout=2400)
    _run([str(vpy), "-m", "mim", "install", "mmpose==1.1.0"],
         label="Installing MMPose", timeout=2400)
    with STATE_LOCK:
        STATE["step"] = "Downloading MuseTalk model files"
        STATE["progress"] = 68
    # Use the upstream Windows downloader so all required model folders and
    # auxiliary weights are obtained from the repositories specified upstream.
    downloader = root / "download_weights.bat"
    if not downloader.is_file():
        raise RuntimeError("MuseTalk's official download_weights.bat is missing.")
    download_env = os.environ.copy()
    download_env["PATH"] = str(venv / "Scripts") + os.pathsep + download_env.get("PATH", "")
    _run(["cmd", "/c", str(downloader)], cwd=root, env=download_env, label="Downloading MuseTalk v1.5 and auxiliary weights", timeout=14400)
    model_dir = root / "models"
    required = [
        model_dir / "musetalkV15" / "unet.pth",
        model_dir / "musetalkV15" / "musetalk.json",
        model_dir / "whisper",
        model_dir / "dwpose" / "dw-ll_ucoco_384.pth",
        model_dir / "sd-vae" / "diffusion_pytorch_model.bin",
    ]
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        raise RuntimeError("MuseTalk model download finished but required files/folders are missing: " + ", ".join(missing))
    settings = agent.get_settings()
    settings.update({
        "musetalk_dir": str(root),
        "musetalk_python": str(vpy),
        "musetalk_unet": str(model_dir / "musetalkV15" / "unet.pth"),
        "musetalk_unet_config": str(model_dir / "musetalkV15" / "musetalk.json"),
        "musetalk_whisper_dir": str(model_dir / "whisper"),
    })
    agent.save_settings(settings)
    with STATE_LOCK:
        STATE["installed"]["musetalk"] = True
        STATE["progress"] = 95
    _log("MuseTalk files and paths are configured. Runtime inference still needs a real GPU smoke test.")


def _worker(target):
    try:
        if target in ("all", "piper"):
            _install_piper()
        if target in ("all", "musetalk"):
            _install_musetalk()
        with STATE_LOCK:
            STATE["status"] = "completed"
            STATE["step"] = "Setup completed"
            STATE["progress"] = 100
            STATE["running"] = False
            STATE["finished_at"] = datetime.now(timezone.utc).isoformat()
        _log("Setup completed. Open Tool status to review the detected components.")
    except Exception as exc:
        with STATE_LOCK:
            STATE["status"] = "failed"
            STATE["error"] = str(exc)[:5000]
            STATE["running"] = False
            STATE["finished_at"] = datetime.now(timezone.utc).isoformat()
        _log("SETUP FAILED: " + str(exc)[:5000])


def start(target="all"):
    if target not in {"all", "piper", "musetalk"}:
        raise ValueError("Choose all, piper or musetalk.")
    with STATE_LOCK:
        if STATE["running"]:
            already_running = True
        else:
            already_running = False
            STATE.update({
                "running": True, "status": "running", "step": "Starting setup",
                "progress": 1, "logs": [], "error": "", "started_at": datetime.now(timezone.utc).isoformat(),
                "finished_at": None, "installed": {}
            })
    if not already_running:
        threading.Thread(target=_worker, args=(target,), daemon=True).start()
    return snapshot()
