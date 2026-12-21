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
echo [1/4] Getting ComfyUI - local image, video, audio and workflow engine...
if not exist tools\optional\ComfyUI (
  git clone --depth 1 https://github.com/Comfy-Org/ComfyUI.git tools\optional\ComfyUI
) else (
  echo ComfyUI already exists. Skipping clone.
)
if errorlevel 1 goto failed
echo.
echo [2/4] Getting MuseTalk - audio-driven lip-sync implementation...
if not exist tools\optional\MuseTalk (
  git clone --depth 1 https://github.com/TMElyralab/MuseTalk.git tools\optional\MuseTalk
) else (
  echo MuseTalk already exists. Skipping clone.
)
if errorlevel 1 goto failed
echo.
echo [3/4] Installing local transcription and scene-analysis packages...
where py >nul 2>nul
if errorlevel 1 (
  python -m pip install --upgrade faster-whisper "scenedetect[opencv]"
) else (
  py -3 -m pip install --upgrade faster-whisper "scenedetect[opencv]"
)
if errorlevel 1 (
  echo Optional Python packages could not be installed. The source repositories are still available.
)
echo.
echo [4/4] Finished downloading optional tool source.
echo.
echo IMPORTANT:
echo - ComfyUI needs its own Python environment, PyTorch build and model files.
echo - MuseTalk needs its own compatible environment and model weights.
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
