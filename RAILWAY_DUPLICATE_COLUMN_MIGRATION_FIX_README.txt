RAILWAY DUPLICATE-COLUMN MIGRATION FIX (V58)

Observed deployment error:
  django.db.utils.OperationalError: (1060, "Duplicate column name 'account_name_snapshot'")
while running:
  python manage.py migrate --fake-initial --noinput

Cause:
The Railway database already contains one or more columns that an unapplied,
generated AddField-only migration is attempting to add. Django's
--fake-initial only adopts initial migrations; it does not automatically
adopt later AddField migrations whose columns were imported or added earlier.

Fix:
railway_start.py now checks pending migration operations before the normal
migrate command. It marks a migration as applied ONLY when:
  1. every operation in that migration is AddField;
  2. every target table already exists; and
  3. every target column already exists in that table.

Migrations containing CreateModel, RemoveField, AlterField, constraints, or
any other operation are not faked by this check and are left to Django.

Database safety:
- No table is dropped, recreated, truncated, or renamed.
- No column is dropped or modified.
- No application rows are deleted or overwritten.
- Existing account_name_snapshot values are preserved.
- Back up the Railway database before deployment.

Deploy:
Replace railway_start.py from this package (or deploy the full package).
Keep the Railway start command: python railway_start.py.
Check logs for:
  [Railway startup] Existing database columns already satisfy ...
Then confirm the service starts and test association and thrift payment flows.
