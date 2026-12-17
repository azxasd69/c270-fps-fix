@echo off
where.exe ffmpeg.exe >nul 2>nul
if errorlevel 1 (
 echo FFmpeg is required for optional diagnostics. See README.md.
 pause
 exit /b 1
)
echo Testing the C270 for six seconds. Audio is off. No video is saved.
powershell.exe -NoProfile -File "%~dp0Diagnose.ps1"
pause
