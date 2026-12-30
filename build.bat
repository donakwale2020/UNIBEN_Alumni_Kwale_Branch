@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title UNIBEN Alumni Kwale - Reliable Build

set "LOG=%~dp0build.log"
set "STATE=%~dp0.build_state"
set "TMPLOG=%TEMP%\uniben_build_step.log"
set "PYEXE=%~dp0.venv\Scripts\python.exe"
set "STEP=1"

REM Pip network defaults: allow slow or unstable connections to finish.
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PIP_DEFAULT_TIMEOUT=300"
set "PIP_RETRIES=10"
set "PIP_RESUME_RETRIES=10"

if exist "%STATE%" (
  set /p STEP=<"%STATE%"
  echo.
  echo A previous build was interrupted at step !STEP!.
  choice /C RNS /N /M "Resume (R), restart (N), or show build log (S)? "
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
call :log "Pip network timeout=%PIP_DEFAULT_TIMEOUT%s; retries=%PIP_RETRIES%"
call :log "=========================================================="

where py >nul 2>&1
if errorlevel 1 (
  call :fail "Python Launcher (py) was not found. Install Python from python.org and select Add Python to PATH."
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
call :log "[1/12] Create/check project virtual environment"
if not exist "%PYEXE%" (
  py -3.12 -m venv .venv >nul 2>&1
  if errorlevel 1 py -3.13 -m venv .venv >nul 2>&1
  if errorlevel 1 py -m venv .venv
  if errorlevel 1 (
    call :fail "Could not create .venv. Install Python 3.12 or 3.13 (64-bit), then restart build."
    goto :endfail
  )
)
if not exist "%PYEXE%" (
  call :fail "Virtual environment Python executable was not created."
  goto :endfail
)
> "%STATE%" echo 2
set "STEP=2"
goto :step2

:step2
call :log "[2/12] Verify pip; upgrade is optional and must not block installation"
"%PYEXE%" -m ensurepip --upgrade > "%TMPLOG%" 2>&1
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
"%PYEXE%" -m pip --version
if errorlevel 1 (
  call :fail "pip is unavailable inside .venv. Check the Python installation."
  goto :endfail
)
REM Do not upgrade pip on a fresh machine: the bundled pip is sufficient and
REM downloading a newer pip first can fail on slow connections.
call :log "Using the pip version bundled with this Python installation."
> "%STATE%" echo 3
set "STEP=3"
goto :step3

:step3
call :log "[3/12] Install project requirements with extended timeout and retries"
set "RC=1"
set "ATTEMPT=1"
:install_retry
if "!ATTEMPT!"=="1" set "PIP_DEFAULT_TIMEOUT=300"
if "!ATTEMPT!"=="2" set "PIP_DEFAULT_TIMEOUT=600"
if "!ATTEMPT!"=="3" set "PIP_DEFAULT_TIMEOUT=900"
call :log "Dependency installation attempt !ATTEMPT!/3; timeout=!PIP_DEFAULT_TIMEOUT! seconds; retries=10"
"%PYEXE%" -m pip install --disable-pip-version-check --prefer-binary --retries 10 --resume-retries 10 --timeout !PIP_DEFAULT_TIMEOUT! -r requirements.txt > "%TMPLOG%" 2>&1
set "RC=!ERRORLEVEL!"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if "!RC!"=="0" goto :requirements_ok
if !ATTEMPT! GEQ 3 goto :requirements_failed
set /a ATTEMPT+=1
echo.
echo A package download timed out or was interrupted. Retrying in 10 seconds...
timeout /t 10 /nobreak >nul
goto :install_retry

:requirements_failed
call :fail "Dependency installation failed after three extended attempts. Check internet access and build.log for the package name. The build checkpoint is saved at step 3."
goto :endfail

:requirements_ok
"%PYEXE%" -c "import dotenv, django, pymysql; print('Core Python dependencies verified.')"
if errorlevel 1 (
  call :fail "Core dependencies are missing after installation. See build.log."
  goto :endfail
)
> "%STATE%" echo 4
set "STEP=4"
goto :step4

:step4
call :log "[4/12] Configure and test local database connection"
echo.
echo Enter local MariaDB/MySQL parameters. Password entry is hidden.
"%PYEXE%" setup_database.py
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  call :fail "Database connection/setup failed. Correct credentials, then run build.bat and choose Resume."
  goto :endfail
)
call :log "Database connection verified and local .env saved."
> "%STATE%" echo 5
set "STEP=5"
goto :step5

:step5
call :log "[5/12] Verify installed packages and Django system check"
REM Remove stale Python bytecode before loading Django modules. This prevents
REM old portal.views / portal.urls bytecode from shadowing the current source.
for /d /r %%D in (__pycache__) do @if exist "%%D" rd /s /q "%%D" 2>nul
for /r %%F in (*.pyc) do @if exist "%%F" del /q "%%F" 2>nul
"%PYEXE%" -m pip check
if errorlevel 1 (
  call :fail "Python dependency check found a conflict. See build.log."
  goto :endfail
)
"%PYEXE%" manage.py check > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (
  call :fail "Django system check failed. See build.log."
  goto :endfail
)
> "%STATE%" echo 6
set "STEP=6"
goto :step6

:step6
call :log "[6/12] Generate missing portal migrations"
"%PYEXE%" manage.py makemigrations portal --noinput > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "makemigrations failed." & goto :endfail)
> "%STATE%" echo 7
set "STEP=7"
goto :step7

:step7
call :log "[7/12] Apply database migrations"
"%PYEXE%" manage.py migrate --fake-initial --noinput > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Database migration failed." & goto :endfail)
> "%STATE%" echo 8
set "STEP=8"
goto :step8

:step8
call :log "[8/12] Verify membership registration database schema"
"%PYEXE%" manage.py ensure_member_registration_schema > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Membership schema verification failed." & goto :endfail)
> "%STATE%" echo 9
set "STEP=9"
goto :step9

:step9
call :log "[9/12] Collect static files"
"%PYEXE%" manage.py collectstatic --noinput > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "collectstatic failed. See build.log." & goto :endfail)
> "%STATE%" echo 10
set "STEP=10"
goto :step10

:step10
call :log "[10/12] Create/update Admin permission group"
"%PYEXE%" manage.py ensure_admin_group > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Admin permission group setup failed." & goto :endfail)
> "%STATE%" echo 11
set "STEP=11"
goto :step11

:step11
call :log "[11/12] Repair/check site settings and thrift schema"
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
> "%STATE%" echo 12
set "STEP=12"
goto :step12

:step12
call :log "[12/12] Check for a Superuser account"
"%PYEXE%" -c "import os; os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings'); import django; django.setup(); from django.contrib.auth import get_user_model; print('SUPERUSER_EXISTS' if get_user_model().objects.filter(is_superuser=True).exists() else 'NO_SUPERUSER')" > "%TMPLOG%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPLOG%"
type "%TMPLOG%" >> "%LOG%"
if not "%RC%"=="0" (call :fail "Could not check for an existing superuser." & goto :endfail)
findstr /C:"NO_SUPERUSER" "%TMPLOG%" >nul
if not errorlevel 1 (
  echo.
  echo No Superuser exists. Create the first administrator now.
  "%PYEXE%" manage.py createsuperuser
  if errorlevel 1 (call :fail "Superuser creation failed or was cancelled." & goto :endfail)
) else (
  echo.
  choice /C YN /N /M "A Superuser already exists. Create another one? (Y/N) "
  if errorlevel 2 (
    call :log "Existing Superuser retained."
  ) else (
    "%PYEXE%" manage.py createsuperuser
    if errorlevel 1 (call :fail "Additional Superuser creation failed or was cancelled." & goto :endfail)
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
echo Start server using run_dev.bat.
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
echo Run build.bat again and choose RESUME to continue.
echo Log file: "%LOG%"
pause
exit /b 1

:log
echo [%DATE% %TIME%] %~1
>>"%LOG%" echo [%DATE% %TIME%] %~1
exit /b 0
