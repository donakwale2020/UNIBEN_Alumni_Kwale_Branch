V45 RAILWAY CONTENTTYPES MIGRATION FIX

This full package preserves the existing project and changes railway_start.py.

What it does:
1. Uses Railway's numeric PORT for Gunicorn.
2. Runs contenttypes.0001_initial with --fake-initial.
3. Checks the actual django_content_type table columns.
4. Fakes only contenttypes.0002_remove_content_type_name, and only when
   the "name" column is already absent and that migration is not recorded.
5. Runs all remaining Django migrations normally.
6. Runs the existing project schema setup commands.

It does NOT drop tables, delete rows, or fake all migrations.

Deployment:
- Keep Railway Start Command: python railway_start.py
- Keep DB_HOST=iriguchi.proxy.rlwy.net and DB_PORT=52214 if those are
  the confirmed public database endpoint values for this database.
- Back up the Railway database before deploying.
