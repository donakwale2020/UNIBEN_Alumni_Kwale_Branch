# Python dotenv error correction

The reported failure was `ModuleNotFoundError: No module named 'dotenv'` during Django settings import.

The revised build uses the project's exact interpreter at `.venv\\Scripts\\python.exe` for every Python and pip command. It no longer relies on whichever global `python` happens to be first on PATH. It installs requirements and explicitly checks/repairs `python-dotenv` before `manage.py check`.

## What to do with the current failed build

1. Extract this updated ZIP into a new folder, or replace the existing `build.bat` with this version.
2. Keep your existing `.env` file and database; do not delete them.
3. Run `build.bat` and select **R** to resume at step 5.
4. The script will install/verify dependencies into `.venv` before running Django.
5. If the virtual environment itself is damaged or missing, choose **N** to rebuild it.

The MariaDB connection that already succeeded should not need to be entered again if the existing `.env` is retained and the checkpoint resumes at step 5.

## Why this is safer

Every command now uses the same virtual-environment interpreter, avoiding accidental execution under global Python 3.13. The checkpoint file is written using explicit output redirection (`> file echo value`), so the saved step number is reliable.
