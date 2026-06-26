@echo off
setlocal
cd /d "%~dp0"

echo Starting SaaS Website backend and frontend without rebuilding...
echo.

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0RUN_LOCAL_SERVERS.ps1" %*

echo.
echo Launcher finished. If services started successfully, keep using:
echo   http://localhost:3000
echo.
pause
