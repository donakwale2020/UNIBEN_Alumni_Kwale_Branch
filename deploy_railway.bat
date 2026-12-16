@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title UNIBEN Alumni Kwale Branch - Deploy to Existing Railway Project

echo ==========================================================
echo   UNIBEN ALUMNI ASSOCIATION - KWALE BRANCH
echo   DEPLOY TO YOUR EXISTING RAILWAY ACCOUNT
echo ==========================================================
echo This script uses the Railway account already signed in.
echo It will NOT run railway login, create a new project, or
echo rename your existing Railway project.
echo.

where railway >nul 2>&1
if errorlevel 1 (
  echo Railway CLI not found.
  echo Install Node.js, then run: npm install -g @railway/cli
  pause
  exit /b 1
)

echo Checking the currently authenticated Railway account...
railway whoami
if errorlevel 1 (
  echo.
  echo No active Railway login was detected.
  echo Sign in manually with your FORMER Railway account, then rerun this file:
  echo   railway login
  pause
  exit /b 1
)

echo.
echo Checking whether this project folder is linked to Railway...
railway status >nul 2>&1
if errorlevel 1 (
  echo This folder is not linked to a Railway project.
  echo Select LINK TO EXISTING PROJECT when Railway prompts you.
  echo Do NOT select create new project.
  railway link
  if errorlevel 1 (
    echo ERROR: Existing Railway project could not be linked.
    pause
    exit /b 1
  )
)

echo.
echo Confirm the linked Railway project before deploying:
railway status
if errorlevel 1 (
  echo ERROR: Could not verify the linked project.
  pause
  exit /b 1
)

echo.
set "SERVICE_NAME=UNIBEN Alumni Kwale Branch"
set /p "SERVICE_NAME=Existing Railway WEB SERVICE name (Enter keeps UNIBEN Alumni Kwale Branch): "
if not defined SERVICE_NAME set "SERVICE_NAME=UNIBEN Alumni Kwale Branch"

echo.
echo IMPORTANT: Confirm this is the existing production project and service.
choice /C YN /N /M "Deploy this code to the linked existing Railway service now? (Y/N): "
if errorlevel 2 (
  echo Deployment cancelled. No new project was created.
  pause
  exit /b 0
)

echo.
echo Deploying UNIBEN Alumni Kwale Branch to existing service "%SERVICE_NAME%"...
railway up --service "%SERVICE_NAME%" --message "UNIBEN Alumni Kwale Branch deployment"
if errorlevel 1 (
  echo.
  echo DEPLOYMENT FAILED. Review the Railway build/deployment logs.
  pause
  exit /b 1
)

echo.
echo Railway accepted and completed the deployment command successfully.
echo The existing Railway project and service names were not renamed.
pause
exit /b 0
