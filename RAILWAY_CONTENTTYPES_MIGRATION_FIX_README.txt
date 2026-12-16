V45 RAILWAY MIGRATION AND STARTUP FIX

This update changes railway_start.py only. It addresses the deployment failure
where Django tries to recreate an existing django_content_type table and where
a subprocess CalledProcessError hides the useful underlying migration output.

Startup sequence:
1. Validate Railway's numeric PORT value.
2. Generate portal migrations when the ZIP/repository does not contain them.
3. Inspect django_content_type and Django's migration history.
4. Fake contenttypes.0001_initial only when the existing table has the core
   columns required by Django and that migration is not already recorded.
5. Fake contenttypes.0002_remove_content_type_name only when the existing table
   no longer has the legacy name column and that migration is not recorded.
6. Apply all remaining migrations with --fake-initial, then run the existing
   schema preparation commands.
7. Start Gunicorn on 0.0.0.0:$PORT.

SAFETY:
- No database, table, or row is dropped or deleted.
- No general migration is faked. Only the two named contenttypes migrations
  are conditionally reconciled using the live schema and migration history.
- If django_content_type is missing required columns, startup stops with a
  clear error instead of guessing or modifying the table.
- Failed manage.py commands now print their captured stdout/stderr and exit
  with the original command's exit code, making the real database error visible.

RAILWAY:
- Keep the Start Command as: python railway_start.py
- Keep the confirmed database endpoint in DB_HOST and DB_PORT. For the public
  TCP endpoint previously supplied, use the matching host and port values.
- Do not use the web service PORT as DB_PORT.
- Back up the database before deployment, as with any schema change.
