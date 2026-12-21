@echo off
setlocal
echo Initializing VideoDirector AI and downloading the original upstream tools...
git submodule sync --recursive
git submodule update --init --recursive
if errorlevel 1 (
  echo.
  echo Failed to download one or more upstream repositories.
  echo Make sure Git is installed and you have internet access.
  exit /b 1
)
echo.
echo All pinned upstream repositories are present.
echo Read UPSTREAM.md and INTEGRATION_PLAN.md for details.
