@echo off
rem Launcher Hub entry - stop Log Viewer (idempotent)
setlocal EnableExtensions
cd /d "%~dp0"
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%~dp0scripts\lh-stop.ps1" %*
set "RC=%ERRORLEVEL%"
endlocal & exit /b %RC%
