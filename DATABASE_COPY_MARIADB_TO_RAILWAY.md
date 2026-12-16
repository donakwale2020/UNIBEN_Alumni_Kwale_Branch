# MariaDB to Railway MySQL — schema-only deployment

Run `copy_full_database_to_railway.bat` on Windows. Select the source database name at the prompt (default `uniben_alumni_kwale`) and enter the Railway MySQL connection details. From a local computer, use Railway TCP proxy/public host and port, not an internal Railway hostname.

## What is copied

- Every base table structure in the selected source database, including columns, primary keys, indexes, foreign-key definitions and auto-increment definitions.
- **No application/business records**: member profiles, membership data, payments, thrift transactions, announcements, uploads metadata and other business rows are not copied.
- **Only data exception:** rows in Django `auth_user` where `is_staff=1` OR `is_superuser=1`, preserving their password hashes and login details. Their linked user-group and user-permission rows, plus the minimum related group/permission/content-type metadata, are copied so assigned access can remain effective.

## What is not copied/run

- No normal users or members.
- No application/business table records.
- No Django sessions or admin log history.
- No seed data, fixtures, `loaddata`, or Django migrations.
- Views and stored routines are not copied.

After creating the schema, deploy the application and run its normal Django migrations against Railway as appropriate. The Railway database must already exist and the DB user must have privileges to drop/create tables and insert the limited auth records.

## Destination safety

`A` aborts if Railway already contains tables/views. `R` drops existing destination tables/views before recreating the selected source database structure. Back up Railway before selecting `R`; a failure after replacement begins can leave a partial schema.
