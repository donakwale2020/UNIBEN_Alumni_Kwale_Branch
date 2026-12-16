@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title UNIBEN Alumni Kwale Branch - Create Repository and Push

set "DEFAULT_REPO=UNIBEN-Alumni-Kwale-Branch"
set "DEFAULT_BRANCH=main"
set "REPO_URL="
set "REPO_FULL="
set "GH_USER="

echo ==========================================================
echo   UNIBEN ALUMNI ASSOCIATION - KWALE BRANCH
echo   CREATE GITHUB REPOSITORY AND PUSH PROJECT
echo ==========================================================
echo The script creates the GitHub repository when it does not
 echo already exist, then pushes this project to the main branch.
echo.

where git >nul 2>&1
if errorlevel 1 (
  echo ERROR: Git is not installed or not available in PATH.
  goto :failed
)
where gh >nul 2>&1
if errorlevel 1 (
  echo ERROR: GitHub CLI (gh) is not installed or not available in PATH.
  echo Install it from https://cli.github.com/ and reopen this window.
  goto :failed
)

gh auth status >nul 2>&1
if errorlevel 1 (
  echo You are not signed in to GitHub through GitHub CLI.
  echo A browser sign-in will be started now.
  gh auth login
  if errorlevel 1 goto :failed
)

for /f "delims=" %%U in ('gh api user --jq .login 2^>nul') do set "GH_USER=%%U"
if not defined GH_USER (
  echo ERROR: Could not determine your GitHub username.
  goto :failed
)
echo GitHub account: !GH_USER!
echo.

if not exist ".git" (
  echo Initialising Git in this project folder...
  git init
  if errorlevel 1 goto :failed
)

git branch -M %DEFAULT_BRANCH%
if errorlevel 1 goto :failed

REM Preserve and inspect an existing origin. Do not replace it automatically.
git remote get-url origin >nul 2>&1
if not errorlevel 1 (
  for /f "delims=" %%R in ('git remote get-url origin') do set "REPO_URL=%%R"
  echo Existing origin URL:
  echo !REPO_URL!
  echo.
  gh repo view "!REPO_URL!" --json nameWithOwner --jq .nameWithOwner > "%TEMP%\uniben_repo_check.txt" 2>nul
  if not errorlevel 1 (
    set /p "REPO_FULL="<"%TEMP%\uniben_repo_check.txt"
    del "%TEMP%\uniben_repo_check.txt" >nul 2>&1
    echo Confirmed existing GitHub repository: !REPO_FULL!
  ) else (
    del "%TEMP%\uniben_repo_check.txt" >nul 2>&1
    echo The configured remote repository could not be found or accessed.
    echo Enter the owner/repository name to create or use.
    set /p "REPO_FULL=GitHub owner/repository [!GH_USER!/%DEFAULT_REPO%]: "
    if not defined REPO_FULL set "REPO_FULL=!GH_USER!/%DEFAULT_REPO%"
    gh repo view "!REPO_FULL!" --json nameWithOwner --jq .nameWithOwner >nul 2>&1
    if errorlevel 1 goto :create_repo
    echo Repository already exists: !REPO_FULL!
    set "REPO_URL=https://github.com/!REPO_FULL!.git"
    git remote set-url origin "!REPO_URL!"
    if errorlevel 1 goto :failed
  )
) else (
  echo No origin remote is configured.
  set /p "REPO_FULL=GitHub owner/repository [!GH_USER!/%DEFAULT_REPO%]: "
  if not defined REPO_FULL set "REPO_FULL=!GH_USER!/%DEFAULT_REPO%"
  gh repo view "!REPO_FULL!" --json nameWithOwner --jq .nameWithOwner >nul 2>&1
  if errorlevel 1 goto :create_repo
  echo Repository already exists: !REPO_FULL!
  set "REPO_URL=https://github.com/!REPO_FULL!.git"
  git remote add origin "!REPO_URL!"
  if errorlevel 1 goto :failed
)
goto :repo_ready

:create_repo
echo.
echo GitHub repository does not exist or is not accessible.
echo Repository to create: !REPO_FULL!
echo.
echo Choose repository visibility:
choice /C PUV /N /M "[P]rivate, p[U]blic, or [V]iew/cancel? "
if errorlevel 3 goto :failed
if errorlevel 2 (
  set "VISIBILITY=--public"
) else (
  set "VISIBILITY=--private"
)
echo Creating GitHub repository...
gh repo create "!REPO_FULL!" !VISIBILITY! --description "UNIBEN Alumni Association Kwale Branch Portal"
if errorlevel 1 (
  echo ERROR: GitHub repository creation failed. Check the name and account permissions.
  goto :failed
)
set "REPO_URL=https://github.com/!REPO_FULL!.git"
git remote get-url origin >nul 2>&1
if errorlevel 1 (
  git remote add origin "!REPO_URL!"
) else (
  git remote set-url origin "!REPO_URL!"
)
if errorlevel 1 goto :failed

echo.
echo Repository created successfully: !REPO_URL!

:repo_ready
echo.
echo Staging project files...
git add -A
if errorlevel 1 goto :failed

git diff --cached --quiet
if not errorlevel 1 (
  echo No new changes to commit. Existing committed files will be pushed.
) else (
  set /p "COMMIT_MSG=Enter commit message (press Enter for default): "
  if not defined COMMIT_MSG set "COMMIT_MSG=Update UNIBEN Alumni Kwale Branch"
  git commit -m "!COMMIT_MSG!"
  if errorlevel 1 (
    echo ERROR: Commit failed. Check Git username/email and staged changes.
    goto :failed
  )
)

echo.
echo Pushing project to GitHub branch %DEFAULT_BRANCH%...
git push -u origin %DEFAULT_BRANCH%
if errorlevel 1 (
  echo.
  echo PUSH FAILED. Check GitHub permissions, authentication and remote URL.
  goto :failed
)

echo.
echo ==========================================================
echo SUCCESS: UNIBEN Alumni Kwale Branch pushed to GitHub.
echo Repository: !REPO_FULL!
echo Branch: %DEFAULT_BRANCH%
echo URL: !REPO_URL!
echo ==========================================================
pause
exit /b 0

:failed
echo.
echo OPERATION STOPPED. Review the error above and try again.
pause
exit /b 1
