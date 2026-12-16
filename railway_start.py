"""Railway startup with safe port handling and legacy contenttypes migration repair.

The alumni database may have been imported with django_content_type already
present. This helper only fakes contenttypes.0002 when the legacy "name"
column is already absent; all other migrations run normally.
"""
import os
import subprocess
import sys


def run_manage(*args):
    command = [sys.executable, "manage.py", *args]
    print("Running:", " ".join(command), flush=True)
    subprocess.run(command, check=True)


def reconcile_contenttypes_name_migration():
    # Ensure the initial contenttypes migration is recorded (or created).
    run_manage(
        "migrate", "contenttypes", "0001_initial",
        "--fake-initial", "--noinput"
    )

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    django.setup()

    from django.db import connection
    from django.db.migrations.recorder import MigrationRecorder

    table_name = "django_content_type"
    tables = set(connection.introspection.table_names())
    if table_name not in tables:
        # The normal migration engine will create the table if it is absent.
        return

    with connection.cursor() as cursor:
        columns = {
            column.name
            for column in connection.introspection.get_table_description(
                cursor, table_name
            )
        }

    applied = MigrationRecorder(connection).applied_migrations()
    migration = ("contenttypes", "0002_remove_content_type_name")

    # Django's 0002 removes this column. If an imported schema already lacks
    # it, executing the migration would fail with "Can't DROP ... name".
    # Fake only this exact migration, and only after verifying the column
    # is already absent. If the column exists, let Django perform the change.
    if "name" not in columns and migration not in applied:
        print(
            "Legacy schema detected: django_content_type.name is already "
            "absent; recording only contenttypes.0002 as applied.",
            flush=True,
        )
        run_manage(
            "migrate", "contenttypes", "0002_remove_content_type_name",
            "--fake", "--noinput"
        )


def main():
    raw_port = os.environ.get("PORT", "8000").strip()
    try:
        port = int(raw_port)
    except (TypeError, ValueError):
        raise SystemExit(
            f"Invalid Railway PORT value {raw_port!r}. PORT must be numeric."
        )
    if not 1 <= port <= 65535:
        raise SystemExit(f"Invalid Railway PORT value {port}. Expected 1-65535.")

    reconcile_contenttypes_name_migration()

    # Run every remaining migration normally. --fake-initial is retained for
    # imported initial tables; later migrations are not globally faked.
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
