@echo off
setlocal
echo Stop the Guardian background service for this project?
echo Save Agent work first. Strict protection may block actions while Guardian is off.
echo This does not disconnect Hooks or delete records. Close Guardian windows separately.
choice /C YN /N /M "Stop now? [Y/N] "
if errorlevel 2 exit /b 0
if errorlevel 1 goto stop
exit /b 1
:stop
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop-background.ps1"
set "GUARDIAN_RESULT=%ERRORLEVEL%"
if not "%GUARDIAN_RESULT%"=="0" echo Stop did not complete. No forced termination was requested.
pause
exit /b %GUARDIAN_RESULT%
