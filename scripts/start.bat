@echo off
setlocal
cd /d "%~dp0.."
where py >nul 2>nul
if %errorlevel%==0 (set PY=py) else (set PY=python)
%PY% --version >nul 2>nul
if errorlevel 1 (
  echo Python 3 is required. Install Python from python.org and enable Add to PATH.
  pause
  exit /b 1
)
call scripts\setup-tools.bat
if errorlevel 1 (
  echo Could not download all upstream tools. You can still start the workspace after fixing Git access.
  pause
  exit /b 1
)
start "" http://127.0.0.1:8765
%PY% app\videodirector.py
pause
