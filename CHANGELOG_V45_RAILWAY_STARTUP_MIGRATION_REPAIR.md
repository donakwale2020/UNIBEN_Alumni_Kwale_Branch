V45 – Railway startup and migration repair

- Generate missing portal migration files before applying migrations.
- Detect an already-existing django_content_type table and reconcile only the
  exact contenttypes initial/name-removal migrations when the schema supports it.
- Preserve all existing database tables and records.
- Capture and print the actual manage.py stdout/stderr when a command fails,
  rather than leaving only a generic subprocess CalledProcessError.
- Retain Railway PORT validation and Gunicorn binding.
