# Version 13 – Interactive Superuser credential prompt

- Clarified that `ensure_admin_group` creates a permission group, not a Superuser login.
- Added build step 12: checks whether a Django Superuser exists after migrations and setup.
- If no Superuser exists, runs Django `createsuperuser` interactively and requests username, email and password. Password entry is hidden by Django.
- If a Superuser already exists, preserves it and does not generate or overwrite credentials.
- Added `create_superuser.bat` for later interactive creation of additional Superusers.
- No database schema changes or migrations are required.
