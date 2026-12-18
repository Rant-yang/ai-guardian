@echo off
setlocal
chcp 65001 >nul
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\scripts\new-trial.ps1" %*
if errorlevel 1 (
  echo Guardian practice setup failed. Check Python and the temporary folder.
  pause
  exit /b 1
)
endlocal
