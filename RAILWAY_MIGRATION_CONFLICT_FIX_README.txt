V45 RAILWAY MIGRATION CONFLICT FIX

Problem observed in Railway:
django.db.utils.OperationalError (1050): Table 'django_content_type' already exists.

Cause:
The Railway MySQL database already contains Django system tables, while
Django's migration recorder/history does not fully match those tables.
A normal `migrate` can attempt to create a table that is already present.

Change:
railway_start.py now runs:
    python manage.py migrate --fake-initial --noinput

Django's --fake-initial option recognises existing tables for initial
migrations and records those initial migrations as applied rather than
trying to create the tables again. It does not delete tables or records.

IMPORTANT:
- Keep DB_HOST=iriguchi.proxy.rlwy.net and DB_PORT=52214 if those are
  the verified working public database connection values.
- Do not drop django_content_type, django_migrations, or any alumni table.
- Back up the Railway database before deploying.
- --fake-initial checks table existence, not every column definition.
  If a later error reports a missing column or another schema mismatch,
  that must be handled separately and safely.
