@echo off
powershell.exe -NoProfile -File "%~dp0Setup.ps1" -Action Install
if errorlevel 1 echo Operation did not complete.
pause
