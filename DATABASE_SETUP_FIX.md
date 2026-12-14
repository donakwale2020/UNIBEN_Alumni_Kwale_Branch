# Database setup and Build.bat correction

## What caused the error in the supplied screenshots?

The important error is:

`django.db.utils.OperationalError: (1045, "Access denied for user 'root'@'localhost' ...")`

Django could not authenticate to the local MariaDB/MySQL server. This is a database username/password/host permission issue, not a model-creation error. The earlier batch file did not stop after failed commands, so it continued to `collectstatic` and printed "Build completed" even though the database migration had failed.

The static collection warning also came from listing the app's own `portal/static` folder twice: once through `STATICFILES_DIRS` and again through Django's app static-file finder. The duplicate `STATICFILES_DIRS` entry has been removed.

## New behaviour

`build.bat` and `run_dev.bat` now:
1. Install dependencies.
2. Prompt for database host, port, database name, username and password (password input is hidden).
3. Test the server connection before Django migrations run.
4. Create the selected database if it does not exist and the database account has permission.
5. Save the local connection parameters to `.env`.
6. Run Django checks, migrations, membership schema check and static collection.
7. Stop immediately if any command fails. They no longer print a false success message.

The `.env` file is excluded by `.gitignore`. Never commit it or share its password.

## Typical local MariaDB settings

- Host: `127.0.0.1`
- Port: `3307` (use the actual port configured in your MariaDB installation)
- Database: `uniben_alumni_kwale`
- Username: your MariaDB account, often `root`
- Password: the actual password for that account; leave blank only if that account genuinely has no password.

If you receive error 1045 again, check the password and MariaDB account grants. Do not repeatedly guess passwords. If your root account is configured for socket authentication or disallows TCP password login, create a dedicated application user with privileges on this database and use that account instead.

## Existing database

The setup script uses `CREATE DATABASE IF NOT EXISTS`; it does not drop or erase an existing database. Django migrations are then applied normally. Back up an existing V5 database before running migrations.

## Railway

This interactive helper is for local development only. Railway continues to use the Railway service's `DATABASE_URL` environment variable. Do not upload `.env` to GitHub.
