@echo off
setlocal
cd /d "%~dp0"
set "ENV=%LOCALAPPDATA%\C270Fix\relay-v1"
if not exist "%ENV%\Scripts\python.exe" (
  echo Creating a user-only Python environment.
  python -m venv "%ENV%" || goto fail
)
if not exist "%ENV%\ready" (
  echo Installing pinned NumPy and pyvirtualcam wheels from PyPI.
  "%ENV%\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt || goto fail
  echo 1>"%ENV%\ready"
)
"%ENV%\Scripts\python.exe" relay.py %*
if errorlevel 1 goto fail
exit /b 0
:fail
echo Review the error above and the setup instructions in README.md.
pause
exit /b 1
