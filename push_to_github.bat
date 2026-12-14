@echo off
cd /d "%~dp0"
set /p REPO=Enter your existing GitHub repository URL (https://github.com/USER/REPO.git):
if not exist .git git init
git add .
git commit -m "Build UNIBEN Alumni Kwale Branch portal"
git branch -M main
git remote get-url origin >nul 2>&1
if errorlevel 1 git remote add origin %REPO%
git push -u origin main
pause
