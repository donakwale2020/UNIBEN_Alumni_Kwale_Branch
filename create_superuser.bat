@echo off
setlocal
cd /d "%~dp0"
title UNIBEN Alumni Kwale - Create Superuser

set "PYEXE=%~dp0.venv\Scripts\python.exe"
if not exist "%PYEXE%" (
  echo Project virtual environment not found. Run build.bat first.
  pause
  exit /b 1
)

echo ==========================================================
echo CREATE DJANGO SUPERUSER
echo ==========================================================
echo Django will prompt you for username, email and password.
echo Password input is hidden. No default credentials are created.
echo.
"%PYEXE%" manage.py createsuperuser
if errorlevel 1 (
  echo.
  echo Superuser creation failed or was cancelled.
  pause
  exit /b 1
)
echo.
echo Superuser account created successfully.
pause
