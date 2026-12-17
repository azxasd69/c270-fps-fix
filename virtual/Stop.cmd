@echo off
if exist "%LOCALAPPDATA%\C270Fix\relay-v1\Scripts\python.exe" (
  "%LOCALAPPDATA%\C270Fix\relay-v1\Scripts\python.exe" "%~dp0relay.py" --stop
) else (
  python "%~dp0relay.py" --stop
)
