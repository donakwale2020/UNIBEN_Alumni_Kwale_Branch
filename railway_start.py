"""Safe Railway startup for a partially pre-imported UNIBEN Alumni database.

The imported Railway database may already contain most portal tables while
Django's initial migration is not recorded.  Django's --fake-initial only
fakes an initial migration when *all* tables in that migration exist.  If one
is missing, Django executes the whole migration and collides with existing
portal tables.  This startup repairs that situation by creating only missing
portal model tables, then allowing Django to record the initial migration.
Existing tables and rows are never dropped, truncated, or recreated.
"""
import os
import subprocess
import sys


def run_manage(*args):
    """Run a management command and print the underlying error clearly."""
    command = [sys.executable, "manage.py", *args]
    print("\n[Railway startup] Running:", " ".join(command), flush=True)
    result = subprocess.run(
        command, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        check=False,
    )
    if result.stdout:
        print(result.stdout, end="" if result.stdout.endswith("\n") else "\n", flush=True)
    if result.stderr:
        print(result.stderr, end="" if result.stderr.endswith("\n") else "\n", file=sys.stderr, flush=True)
    if result.returncode:
        print(
            f"[Railway startup] Command failed with exit code {result.returncode}: "
            f"{' '.join(command)}", file=sys.stderr, flush=True,
        )
        raise SystemExit(result.returncode)
    return result


def django_database_state():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    django.setup()
    from django.apps import apps
    from django.db import connection
    from django.db.migrations.recorder import MigrationRecorder
    tables = set(connection.introspection.table_names())
    applied = MigrationRecorder(connection).applied_migrations()
    return apps, connection, tables, applied


def ensure_missing_portal_tables():
    """Create only portal tables that are genuinely absent from Railway.

    The project has no committed portal migration files; makemigrations is
    therefore run first.  Existing tables (including portal_alumnielection)
    are left untouched.  Missing tables are created from the current Django
    model definitions in FK dependency order, with no application rows.
    """
    apps, connection, tables, _ = django_database_state()
    portal_config = apps.get_app_config("portal")
    pending = []
    for model in portal_config.get_models():
        if not model._meta.managed or model._meta.proxy or model._meta.swapped:
            continue
        table = model._meta.db_table
        if table not in tables:
            pending.append(model)

    if not pending:
        print(
            "[Railway startup] All managed portal model tables already exist; "
            "no portal table will be recreated.", flush=True,
        )
        return

    print(
        "[Railway startup] Missing portal tables detected; creating only these "
        "empty table structures:", flush=True,
    )
    for model in pending:
        print(f"  - {model._meta.db_table}", flush=True)

    # Respect portal-to-portal foreign-key dependencies.  Models whose target
    # tables already exist can be created first; repeat until all are handled.
    created = []
    while pending:
        progressed = False
        for model in list(pending):
            dependencies = set()
            for field in model._meta.local_fields:
                remote = getattr(field, "remote_field", None)
                target = getattr(remote, "model", None) if remote else None
                if target is not None and not isinstance(target, str):
                    if target._meta.app_label == "portal" and target._meta.managed:
                        dependencies.add(target._meta.db_table)
            if not dependencies.issubset(tables):
                continue
            table = model._meta.db_table
            try:
                with connection.schema_editor() as editor:
                    editor.create_model(model)
            except Exception as exc:
                raise RuntimeError(
                    f"Could not create missing table {table!r}. Existing tables "
                    f"were not dropped. Original error: {exc}"
                ) from exc
            tables.update(connection.introspection.table_names())
            if table not in tables:
                raise RuntimeError(
                    f"Django reported creation of {table!r}, but the table is "
                    "still absent from Railway."
                )
            created.append(table)
            pending.remove(model)
            progressed = True
        if not progressed:
            unresolved = ", ".join(
                f"{m._meta.db_table} (needs related portal tables)" for m in pending
            )
            raise RuntimeError(
                "Could not safely order creation of missing portal tables: "
                f"{unresolved}. No existing tables were changed."
            )

    print(
        "[Railway startup] Created missing empty portal table(s): "
        + ", ".join(created), flush=True,
    )

    # Verify every managed portal model table exists before Django evaluates
    # the initial migration. This prevents a partial migration from attempting
    # to recreate already-imported tables.
    final_tables = set(connection.introspection.table_names())
    still_missing = [
        m._meta.db_table for m in portal_config.get_models()
        if m._meta.managed and not m._meta.proxy and not m._meta.swapped
        and m._meta.db_table not in final_tables
    ]
    if still_missing:
        raise RuntimeError(
            "Portal schema is still incomplete after safe table preparation: "
            + ", ".join(still_missing)
        )


def reconcile_contenttypes_migrations():
    """Safely adopt an imported django_content_type table when compatible."""
    _, connection, tables, applied = django_database_state()
    table_name = "django_content_type"
    initial = ("contenttypes", "0001_initial")
    remove_name = ("contenttypes", "0002_remove_content_type_name")

    if table_name not in tables:
        print("[Railway startup] django_content_type is absent; Django will create it.", flush=True)
        return

    with connection.cursor() as cursor:
        columns = {
            column.name for column in
            connection.introspection.get_table_description(cursor, table_name)
        }
    required = {"id", "app_label", "model"}
    if not required.issubset(columns):
        raise RuntimeError(
            "Existing django_content_type table is missing required columns: "
            + ", ".join(sorted(required - columns))
            + ". No migration was faked and no existing data was changed."
        )

    if initial not in applied:
        print(
            "[Railway startup] Adopting existing django_content_type table: "
            "recording contenttypes.0001_initial as applied.", flush=True,
        )
        run_manage("migrate", "contenttypes", "0001_initial", "--fake", "--noinput")

    _, _, _, applied = django_database_state()
    if "name" not in columns and remove_name not in applied:
        print(
            "[Railway startup] django_content_type.name is already absent; "
            "recording contenttypes.0002_remove_content_type_name as applied.",
            flush=True,
        )
        run_manage(
            "migrate", "contenttypes", "0002_remove_content_type_name",
            "--fake", "--noinput",
        )



def reconcile_existing_addfield_migrations():
    """Fake only unapplied AddField-only migrations whose columns already exist.

    Imported Railway schemas can contain columns that Django's generated,
    not-yet-recorded follow-up migration is about to add.  MySQL then raises
    error 1060 (Duplicate column name).  We adopt such a migration only when
    every operation is an AddField and every target column is already present.
    Mixed migrations are deliberately left to Django; no table or data is
    altered by this check.
    """
    from django.db.migrations.loader import MigrationLoader
    from django.db.migrations.operations.fields import AddField

    apps, connection, tables, applied = django_database_state()
    loader = MigrationLoader(connection)
    candidates = []
    for key in loader.graph.leaf_nodes():
        for migration_key in loader.graph.forwards_plan(key):
            if migration_key in applied:
                continue
            migration = loader.disk_migrations.get(migration_key)
            if migration is None or not migration.operations:
                continue
            if not all(isinstance(operation, AddField) for operation in migration.operations):
                continue

            all_columns_present = True
            for operation in migration.operations:
                try:
                    model = apps.get_model(migration.app_label, operation.model_name)
                except LookupError:
                    all_columns_present = False
                    break
                table = model._meta.db_table
                if table not in tables:
                    all_columns_present = False
                    break
                with connection.cursor() as cursor:
                    columns = {
                        column.name for column in
                        connection.introspection.get_table_description(cursor, table)
                    }
                if operation.field.column not in columns:
                    all_columns_present = False
                    break

            if all_columns_present:
                candidates.append(migration_key)

    for app_label, migration_name in candidates:
        print(
            "[Railway startup] Existing database columns already satisfy "
            f"{app_label}.{migration_name}; recording this AddField-only "
            "migration as applied without altering data.",
            flush=True,
        )
        run_manage("migrate", app_label, migration_name, "--fake", "--noinput")
        _, connection, tables, applied = django_database_state()

def main():
    raw_port = os.environ.get("PORT", "8000").strip()
    try:
        port = int(raw_port)
    except (TypeError, ValueError):
        raise SystemExit(f"Invalid Railway PORT value {raw_port!r}; PORT must be numeric.")
    if not 1 <= port <= 65535:
        raise SystemExit(f"Invalid Railway PORT value {port}; expected 1-65535.")

    # This source package intentionally has no generated portal/0001_initial.py.
    run_manage("makemigrations", "portal", "--noinput")

    # Crucial partial-import repair: do this before migrate.  If 50/51 tables
    # exist, only the absent model table is created; existing 50 are untouched.
    ensure_missing_portal_tables()
    reconcile_contenttypes_migrations()
    reconcile_existing_addfield_migrations()

    # All initial portal tables now exist, so --fake-initial records the
    # initial migration instead of replaying CREATE TABLE statements.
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
