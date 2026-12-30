# Version 78 – stale Python bytecode and delegation import fix

- Removed all generated `__pycache__` directories and `.pyc` files from the release archive.
- Updated `build.bat` to clear stale Python bytecode immediately before the Django system check.
- Preserved the officer delegation view and URL route through `views.delegate_officer_permissions`.
- Preserved application source, migrations, templates, configuration, and database setup behaviour.
- Python source compilation was checked after the changes. A full Django runtime check could not be run in this environment because Django dependencies are not installed and package-network access is unavailable.
