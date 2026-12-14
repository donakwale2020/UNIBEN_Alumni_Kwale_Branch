@echo off
cd /d "%~dp0"
where railway >nul 2>&1
if errorlevel 1 (
 echo Railway CLI not found. Install with: npm install -g @railway/cli
 pause
 exit /b 1
)
railway login
railway link
railway up
pause
