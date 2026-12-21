@echo off
setlocal
cd /d "%~dp0.."
where git >nul 2>nul
if errorlevel 1 (
  echo Git is required. Install Git for Windows first.
  pause
  exit /b 1
)
if not exist tools\optional mkdir tools\optional
echo.
echo [1/6] Getting ComfyUI - local image, video, audio and workflow engine...
if not exist tools\optional\ComfyUI (
  git clone --depth 1 https://github.com/Comfy-Org/ComfyUI.git tools\optional\ComfyUI
) else (
  echo ComfyUI already exists. Skipping clone.
)
if errorlevel 1 goto failed
echo.
echo [2/6] Getting MuseTalk - audio-driven lip-sync implementation...
if not exist tools\optional\MuseTalk (
  git clone --depth 1 https://github.com/TMElyralab/MuseTalk.git tools\optional\MuseTalk
) else (
  echo MuseTalk already exists. Skipping clone.
)
if errorlevel 1 goto failed
echo.
echo [3/6] Getting IPAdapter Plus - optional ComfyUI reference-image conditioning...
if not exist tools\optional\ComfyUI\custom_nodes\ComfyUI_IPAdapter_plus (
  if not exist tools\optional\ComfyUI\custom_nodes mkdir tools\optional\ComfyUI\custom_nodes
  git clone --depth 1 https://github.com/cubiq/ComfyUI_IPAdapter_plus.git tools\optional\ComfyUI\custom_nodes\ComfyUI_IPAdapter_plus
) else (
  echo IPAdapter Plus already exists. Skipping clone.
)
if errorlevel 1 goto failed
echo.
echo [4/6] Getting Piper - local text-to-speech source...
if not exist tools\optional\Piper (
  git clone --depth 1 https://github.com/OHF-Voice/piper1-gpl.git tools\optional\Piper
) else (
  echo Piper already exists. Skipping clone.
)
if errorlevel 1 goto failed
echo.
echo [5/6] Installing local voice, transcription and scene-analysis packages...
where py >nul 2>nul
if errorlevel 1 (
  python -m pip install --upgrade piper-tts faster-whisper "scenedetect[opencv]"
) else (
  py -3 -m pip install --upgrade piper-tts faster-whisper "scenedetect[opencv]"
)
if errorlevel 1 (
  echo Optional Python packages could not be installed. Source repositories are still available.
)
echo.
echo.
echo [6/6] Finished downloading optional tool source.
echo.
echo IMPORTANT:
echo - ComfyUI needs its own Python environment, PyTorch build and model files.
echo - MuseTalk needs its own compatible environment and model weights.
echo - IPAdapter Plus is a GPL-3.0 ComfyUI extension in maintenance-only mode.
echo - Piper source is GPL-3.0; install its runtime and a Norwegian voice model separately.
echo - Do not copy model weights into this repository or the EXE package.
echo - Read docs\AI_TOOLS.md before configuring either tool.
echo - Voice likeness work must only use voices and faces you own or have permission to use.
echo.
pause
exit /b 0
:failed
echo.
echo A repository download failed. Check your internet connection and run this script again.
pause
exit /b 1
