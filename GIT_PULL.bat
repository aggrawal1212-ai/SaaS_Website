@echo off
for /f "tokens=*" %%i in ('git branch --show-current') do set BRANCH=%%i
if "%BRANCH%"=="" set BRANCH=main
echo Pulling latest changes for branch %BRANCH%...
git pull origin %BRANCH%
pause
