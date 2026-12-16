@echo off
setlocal
cd /d "%~dp0"
title UNIBEN Alumni Kwale Branch - Transfer Table to Railway MySQL

echo ==========================================================
echo   UNIBEN ALUMNI ASSOCIATION - KWALE BRANCH
echo   MARIA DB TO EXISTING RAILWAY MYSQL TABLE TRANSFER
echo ==========================================================
echo Default table: uniben_alumni_table
echo You will be asked for local MariaDB and Railway MySQL parameters.
echo Passwords are entered invisibly and are not saved to a file.
echo The Railway database must already exist.
echo.

set "PYEXE=%~dp0.venv\Scripts\python.exe"
if exist "%PYEXE%" goto :run

where py >nul 2>&1
if errorlevel 1 (
  echo Python was not found. Run build.bat first or install Python.
  pause
  exit /b 1
)
echo Project virtual environment not found. Using system Python.
py -c "import pymysql" >nul 2>&1
if errorlevel 1 (
  echo Installing PyMySQL required for this transfer...
  py -m pip install --disable-pip-version-check --prefer-binary --timeout 300 --retries 10 PyMySQL==1.1.1
  if errorlevel 1 (
    echo Could not install PyMySQL. Check internet and try again.
    pause
    exit /b 1
  )
)
py "%~dp0transfer_uniben_table_to_railway.py"
goto :done

:run
"%PYEXE%" -c "import pymysql" >nul 2>&1
if errorlevel 1 (
  "%PYEXE%" -m pip install --disable-pip-version-check --prefer-binary --timeout 300 --retries 10 PyMySQL==1.1.1
  if errorlevel 1 (
    echo Could not install PyMySQL in the project environment.
    pause
    exit /b 1
  )
)
"%PYEXE%" "%~dp0transfer_uniben_table_to_railway.py"

:done
if errorlevel 1 (
  echo.
  echo TABLE TRANSFER FAILED. Read the error above.
) else (
  echo.
  echo Table transfer process finished.
)
pause
