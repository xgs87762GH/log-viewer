@echo off
rem Launcher Hub entry - start Log Viewer (idempotent)
setlocal EnableExtensions
cd /d "%~dp0"
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%~dp0scripts\lh-start.ps1" %*
set "RC=%ERRORLEVEL%"
endlocal & exit /b %RC%
