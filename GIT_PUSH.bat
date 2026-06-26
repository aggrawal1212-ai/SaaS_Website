@echo off
for /f "tokens=*" %%i in ('git branch --show-current') do set BRANCH=%%i
if "%BRANCH%"=="" set BRANCH=main
echo Staging all changes...
git add .
set /p msg="Enter commit message (press Enter for default): "
if "%msg%"=="" set msg=Update changes
echo Committing with message: "%msg%"...
git commit -m "%msg%"
echo Pushing branch %BRANCH% to origin...
git push -u origin %BRANCH%
pause
