V45 RAILWAY PARTIAL-TABLE IMPORT / MIGRATION REPAIR

WHY THE PREVIOUS DEPLOYMENT FAILED
The Railway database already contains most imported tables, but Django's
portal initial migration is not recorded in django_migrations. Django's
--fake-initial only adopts an initial migration when all tables required by
that migration exist. If even one portal table is missing, Django attempts
to execute the complete initial migration and collides with existing tables,
for example portal_alumnielection (MySQL error 1050).

WHAT THIS UPDATE DOES
1. Runs makemigrations portal because this project package does not include a
   generated portal/0001_initial.py.
2. Inspects the live Railway database for every managed portal model table.
3. Leaves every existing table and every existing row untouched.
4. Creates only portal model table(s) that are genuinely absent, using the
   current Django model definition and foreign-key dependency order. A newly
   created missing table starts empty; no existing application data is copied,
   deleted, or overwritten.
5. Verifies all portal model tables exist before running Django migrations.
6. Safely reconciles the two contenttypes migrations only when the live
   django_content_type schema supports doing so.
7. Runs remaining migrations and the existing schema preparation commands.
8. Prints the real stdout/stderr of failed management commands in Railway logs.

IMPORTANT DATABASE SAFETY
- Do NOT drop the Railway database or any of the 50 existing tables.
- Do NOT delete portal_alumnielection. The log confirms that it already exists.
- The missing table is detected from the live database at startup; the code
  does not assume which of the 51 imported tables failed.
- If all portal model tables are already present, startup creates none of them.
- Existing tables are not truncated, renamed, or recreated.
- Back up Railway before deploying, as with any schema operation.

DEPLOYMENT
- Keep Railway Start Command: python railway_start.py
- Keep DB_HOST / DB_PORT set to the verified Railway database endpoint.
- DB_PORT is the database endpoint port, not the web service PORT.
- Deploy this full package (or replace the listed modified files in the repo).

AFTER DEPLOYMENT
Check Deploy Logs for messages beginning:
  [Railway startup] Missing portal tables detected
or
  [Railway startup] All managed portal model tables already exist
If one missing portal table is created, the log names it. The migration then
records the initial portal migration after verifying the required tables.
If the absent table belongs to a non-portal schema or an existing table has
incompatible columns, the subsequent log will identify the next precise issue;
this update will not drop or overwrite existing tables to guess a repair.
