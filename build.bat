@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title UNIBEN Alumni Kwale - Resumable Build

set "LOG=%~dp0build.log"
set "STATE=%~dp0.build_state"
set "TMPLOG=%TEMP%\uniben_build_step.log"
set "PYEXE=%~dp0.venv\Scripts\python.exe"
set "STEP=1"

if exist "%STATE%" (
  set /p STEP=<"%STATE%"
  echo.
  echo A previous build was interrupted.
  echo Last saved step number: %STEP%
  choice /C RNS /N /M "Resume from failed step (R), start from beginning (N), or show log (S)? "
  if errorlevel 3 goto :showlog
  if errorlevel 2 set "STEP=1"
)
goto :start

:showlog
if exist "%LOG%" (notepad "%LOG%") else (echo No build log exists yet.)
exit /b 0

:start
call :log "=========================================================="
call :log "UNIBEN ALUMNI ASSOCIATION - KWALE BRANCH BUILD"
call :log "Build started. Resume step=%STEP%"
call :log "=========================================================="

where py >nul 2>&1
if errorlevel 1 (
  call :fail "Python launcher 'py' was not found."
  goto :endfail
)

if %STEP% LEQ 1 goto :step1
if %STEP% LEQ 2 goto :step2
if %STEP% LEQ 3 goto :step3
if %STEP% LEQ 4 goto :step4
if %STEP% LEQ 5 goto :step5
if %STEP% LEQ 6 goto :step6
if %STEP% LEQ 7 goto :step7
if %STEP% LEQ 8 goto :step8
if %STEP% LEQ 9 goto :step9
if %STEP% LEQ 10 goto :step10
if %STEP% LEQ 11 goto :step11
if %STEP% LEQ 12 goto :step12
goto :success

:step1
call :log "[1/9] Create/check Python virtual environment"
if not exist "%PYEXE%" (
  py -3.12 -m venv .venv
  if errorlevel 1 (
    call :log "Python 3.12 launcher unavailable; trying the default Python installation."
    py -m venv .venv
    if errorlevel 1 (call :fail "Virtual environment creation failed. Install Python 3.12 or a supported Python version." & goto :endfail)
  )
)
if not exist "%PYEXE%" (call :fail "Virtual environment Python executable was not created." & goto :endfail)
> "%STATE%" echo 2
set "STEP=2"
goto :step2

:step2
call :log "[2/9] Upgrade pip using the project virtual environment"
"%PYEXE%" -m pip install --upgrade pip > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "pip upgrade failed." & goto :endfail)
> "%STATE%" echo 3
set "STEP=3"
goto :step3

:step3
call :log "[3/9] Install and verify all project requirements"
"%PYEXE%" -m pip install -r requirements.txt > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Installing requirements failed." & goto :endfail)
"%PYEXE%" -c "import dotenv, django, pymysql; print('Core Python dependencies verified.')"
if errorlevel 1 (
  call :log "Repairing python-dotenv explicitly."
  "%PYEXE%" -m pip install python-dotenv==1.1.0
  if errorlevel 1 (call :fail "python-dotenv installation failed." & goto :endfail)
)
> "%STATE%" echo 4
set "STEP=4"
goto :step4

:step4
call :log "[4/9] Configure and test local database connection"
echo.
echo Enter local MariaDB/MySQL parameters. Password entry is hidden.
"%PYEXE%" setup_database.py
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (call :fail "Database connection/setup failed. Correct credentials, then run build.bat and choose Resume." & goto :endfail)
call :log "Database connection verified and local .env saved."
> "%STATE%" echo 5
set "STEP=5"
goto :step5

:step5
call :log "[5/9] Verify virtual environment packages and Django system check"
if not exist "%PYEXE%" (call :fail "Project virtual environment is missing. Choose N to restart build." & goto :endfail)
"%PYEXE%" -m pip install -r requirements.txt > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Dependency verification/repair failed." & goto :endfail)
"%PYEXE%" -c "import dotenv; print('python-dotenv is installed in the project environment.')"
if errorlevel 1 (
  "%PYEXE%" -m pip install python-dotenv==1.1.0
  if errorlevel 1 (call :fail "Could not install missing python-dotenv package." & goto :endfail)
)
"%PYEXE%" manage.py check > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Django system check failed." & goto :endfail)
> "%STATE%" echo 6
set "STEP=6"
goto :step6

:step6
call :log "[6/9] Generate missing portal migrations"
"%PYEXE%" manage.py makemigrations portal --noinput > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "makemigrations failed." & goto :endfail)
> "%STATE%" echo 7
set "STEP=7"
goto :step7

:step7
call :log "[7/9] Apply database migrations"
"%PYEXE%" manage.py migrate --noinput > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Database migration failed." & goto :endfail)
> "%STATE%" echo 8
set "STEP=8"
goto :step8

:step8
call :log "[8/9] Verify membership registration database schema"
"%PYEXE%" manage.py ensure_member_registration_schema > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Membership schema verification failed." & goto :endfail)
> "%STATE%" echo 9
set "STEP=9"
goto :step9

:step9
call :log "[9/9] Collect static files"
"%PYEXE%" manage.py collectstatic --noinput > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "collectstatic failed." & goto :endfail)
> "%STATE%" echo 10
set "STEP=10"
goto :step10

:step10
call :log "[10/10] Create/update Admin permission group"
"%PYEXE%" manage.py ensure_admin_group > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Admin permission group setup failed." & goto :endfail)
> "%STATE%" echo 11
set "STEP=11"
goto :step11

:step11
call :log "[11/11] Repair/check missing SiteSettings columns for existing databases"
"%PYEXE%" manage.py ensure_site_settings_schema > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Site settings schema repair failed." & goto :endfail)
"%PYEXE%" manage.py ensure_thrift_schema > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Thrift schema setup failed." & goto :endfail)
del "%STATE%" >nul 2>&1
goto :step12

:step12
call :log "[12/12] Check for a Superuser account; prompt interactively only if none exists"
"%PYEXE%" -c "import os; os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings'); import django; django.setup(); from django.contrib.auth import get_user_model; print('SUPERUSER_EXISTS' if get_user_model().objects.filter(is_superuser=True).exists() else 'NO_SUPERUSER') " > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Could not check for an existing superuser." & goto :endfail)
findstr /C:"NO_SUPERUSER" "%TMPLOG%" >nul
if not errorlevel 1 (
  call :log "No Superuser exists. Starting Django's interactive createsuperuser prompt."
  echo.
  echo FIRST SUPERUSER SETUP
  echo Enter the username, email and password when Django prompts.
  echo Password characters will not be displayed while typing.
  "%PYEXE%" manage.py createsuperuser
  set "RC=%ERRORLEVEL%"
  if not "%RC%"=="0" (call :fail "Interactive Superuser creation failed or was cancelled." & goto :endfail)
  call :log "Initial Superuser account created through Django's interactive prompt."
 ) else (
  call :log "An existing Superuser was found. Asking whether another account is required."
  echo.
  choice /C YN /N /M "A Superuser already exists. Create another Superuser now? (Y/N) "
  if errorlevel 2 (
    call :log "Existing Superuser retained; no additional account requested."
  ) else (
    echo.
    echo CREATE ADDITIONAL SUPERUSER
    echo Enter a unique username, email and password when prompted.
    "%PYEXE%" manage.py createsuperuser
    set "RC=%ERRORLEVEL%"
    if not "%RC%"=="0" (call :fail "Additional Superuser creation failed or was cancelled." & goto :endfail)
    call :log "Additional Superuser account created."
  )
)
del "%STATE%" >nul 2>&1
goto :success

:success
call :log "BUILD COMPLETED SUCCESSFULLY."
echo.
echo ==========================================================
echo BUILD COMPLETED SUCCESSFULLY.
echo Build log: "%LOG%"
echo Superuser setup is checked on every completed build.
echo If none exists, Django prompts for username, email and password.
echo To create another Superuser later, use create_superuser.bat.
echo Start server: "%PYEXE%" manage.py runserver
echo ==========================================================
pause
exit /b 0

:fail
call :log "ERROR: %~1"
call :log "Build stopped. Checkpoint remains at step %STEP%."
exit /b 1

:endfail
echo.
echo BUILD FAILED. Completed steps are saved.
echo Run build.bat again and choose RESUME to continue from the failed step.
echo Log file: "%LOG%"
pause
exit /b 1

:log
echo [%DATE% %TIME%] %~1
>>"%LOG%" echo [%DATE% %TIME%] %~1
exit /b 0
