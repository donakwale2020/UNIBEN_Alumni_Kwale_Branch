@echo off
setlocal
cd /d "%~dp0"
title UNIBEN Alumni Kwale - Development Server

echo This launcher first verifies the database and administrator account.
echo If no Superuser exists, build.bat will request username, email and password.
call build.bat
if errorlevel 1 (
  echo Build did not complete. Development server will not start.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Project virtual environment is missing.
  pause
  exit /b 1
)
echo.
echo Starting UNIBEN Alumni Kwale at http://127.0.0.1:8000
echo Member Login: http://127.0.0.1:8000/login/
echo Admin Login: http://127.0.0.1:8000/admin/
echo.
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
pause
