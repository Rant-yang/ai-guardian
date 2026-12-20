@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\update.ps1"
if errorlevel 1 (
  echo Guardian update did not finish. Keep your original installation.
  pause
  exit /b 1
)
pause
