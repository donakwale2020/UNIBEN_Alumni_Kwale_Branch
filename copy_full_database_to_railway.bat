@echo off
setlocal
cd /d "%~dp0"
title UNIBEN Alumni Kwale - Schema Only Deployment to Railway

echo ================================================================
echo   UNIBEN ALUMNI ASSOCIATION - KWALE BRANCH
echo   DATABASE STRUCTURE ONLY: MARIADB TO RAILWAY MYSQL
echo ================================================================
echo Copies all table structures from ONE selected database.
echo Copies NO member, payment, thrift or other application records.
echo EXCEPTION: Admin/Superuser login accounts and linked permissions.
echo Does NOT import seeds, fixtures, loaddata or run migrations.
echo.
echo WARNING: Replace mode DROPS existing Railway tables. Back up first.
echo.

set "PYEXE=%~dp0.venv\Scripts\python.exe"
if exist "%PYEXE%" goto :venv
where py >nul 2>&1
if errorlevel 1 (
    echo Python was not found. Install Python or run build.bat first.
    pause
    exit /b 1
)
py -c "import pymysql" >nul 2>&1
if errorlevel 1 (
    echo Installing PyMySQL...
    py -m pip install --disable-pip-version-check --prefer-binary --timeout 300 --retries 10 PyMySQL==1.1.1
    if errorlevel 1 (echo PyMySQL installation failed.& pause & exit /b 1)
)
py "%~dp0copy_full_database_to_railway.py"
goto :finish

:venv
"%PYEXE%" -c "import pymysql" >nul 2>&1
if errorlevel 1 (
    echo Installing PyMySQL in project virtual environment...
    "%PYEXE%" -m pip install --disable-pip-version-check --prefer-binary --timeout 300 --retries 10 PyMySQL==1.1.1
    if errorlevel 1 (echo PyMySQL installation failed.& pause & exit /b 1)
)
"%PYEXE%" "%~dp0copy_full_database_to_railway.py"

:finish
if errorlevel 1 (echo DATABASE STRUCTURE DEPLOYMENT FAILED.) else (echo Database structure deployment process completed.)
pause
