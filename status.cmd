@echo off
rem Launcher Hub entry - print status; exit 0 = running (add -Json for one JSON object)
setlocal EnableExtensions
cd /d "%~dp0"
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%~dp0scripts\lh-status.ps1" %*
set "RC=%ERRORLEVEL%"
endlocal & exit /b %RC%
