@echo off
setlocal
cd /d "%~dp0"

echo Building required local Docker images for SaaS Website...
echo.
echo This may download Docker, Python, and Node dependency layers the first time.
echo Use RUN_LOCAL_SERVERS.bat for normal daily startup after this is done.
echo.

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0RUN_LOCAL_SERVERS.ps1" -Build %*

echo.
echo Build/start command finished.
pause
