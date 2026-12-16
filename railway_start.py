"""Reliable Railway startup and non-destructive legacy migration handling.

The Railway database may already contain tables imported from the legacy
application.  This entry point generates missing Django migration files,
reconciles the two contenttypes migrations only when the live schema proves
that this is safe, then applies the remaining migrations before starting
Gunicorn.
"""
import os
import subprocess
import sys


def run_manage(*args):
    """Run manage.py and preserve the real Django/MySQL error in Railway logs."""
    command = [sys.executable, "manage.py", *args]
    print("\n[Railway startup] Running:", " ".join(command), flush=True)
    result = subprocess.run(
        command,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.stdout:
        print(result.stdout, end="" if result.stdout.endswith("\n") else "\n", flush=True)
    if result.stderr:
        print(result.stderr, end="" if result.stderr.endswith("\n") else "\n", file=sys.stderr, flush=True)
    if result.returncode:
        print(
            f"[Railway startup] Command failed with exit code {result.returncode}: "
            f"{' '.join(command)}",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(result.returncode)
    return result


def django_database_state():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    django.setup()

    from django.db import connection
    from django.db.migrations.recorder import MigrationRecorder

    tables = set(connection.introspection.table_names())
    applied = MigrationRecorder(connection).applied_migrations()
    return connection, tables, applied


def reconcile_contenttypes_migrations():
    """Adopt an existing contenttypes table without attempting to recreate it."""
    connection, tables, applied = django_database_state()
    table_name = "django_content_type"
    initial = ("contenttypes", "0001_initial")
    remove_name = ("contenttypes", "0002_remove_content_type_name")

    if table_name not in tables:
        if initial not in applied:
            run_manage("migrate", "contenttypes", "0001_initial", "--noinput")
        return

    # Do not fake an incomplete or unrelated table.  The core columns are the
    # minimum structure expected by Django's ContentType model.
    with connection.cursor() as cursor:
        columns = {
            column.name
            for column in connection.introspection.get_table_description(cursor, table_name)
        }
    required_columns = {"id", "app_label", "model"}
    if not required_columns.issubset(columns):
        missing = sorted(required_columns - columns)
        raise RuntimeError(
            "Railway table django_content_type exists but is missing required "
            f"columns: {', '.join(missing)}. No migration was faked and no data was changed."
        )

    if initial not in applied:
        print(
            "[Railway startup] Existing django_content_type table detected; "
            "recording contenttypes.0001_initial as applied without recreating it.",
            flush=True,
        )
        run_manage("migrate", "contenttypes", "0001_initial", "--fake", "--noinput")

    # Refresh migration history after the command above.
    _, _, applied = django_database_state()
    if "name" not in columns and remove_name not in applied:
        print(
            "[Railway startup] django_content_type.name is already absent; "
            "recording only contenttypes.0002_remove_content_type_name as applied.",
            flush=True,
        )
        run_manage(
            "migrate", "contenttypes", "0002_remove_content_type_name",
            "--fake", "--noinput",
        )


def main():
    raw_port = os.environ.get("PORT", "8000").strip()
    try:
        port = int(raw_port)
    except (TypeError, ValueError):
        raise SystemExit(f"Invalid Railway PORT value {raw_port!r}; PORT must be numeric.")
    if not 1 <= port <= 65535:
        raise SystemExit(f"Invalid Railway PORT value {port}; expected 1-65535.")

    # This project ZIP may not contain a generated portal/0001_initial.py.
    # Generate it at runtime before migrate; Django records it in the database.
    run_manage("makemigrations", "portal", "--noinput")

    reconcile_contenttypes_migrations()

    # --fake-initial adopts complete imported initial tables, while all later
    # migrations still execute normally.  No database/table/row is dropped.
    run_manage("migrate", "--fake-initial", "--noinput")

    for command in (
        ("ensure_member_registration_schema",),
        ("ensure_admin_group",),
        ("ensure_site_settings_schema",),
        ("ensure_thrift_schema",),
    ):
        run_manage(*command)

    os.execvp(
        "gunicorn",
        ["gunicorn", "config.wsgi:application", "--bind", f"0.0.0.0:{port}"],
    )


if __name__ == "__main__":
    main()
