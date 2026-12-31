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



def reconcile_existing_portal_migration_schema():
    """Apply portal migrations while adopting schema pieces already in Railway.

    Some imported databases contain a column such as account_name_snapshot even
    though Django has not recorded the migration that introduced it.  A normal
    migrate then attempts to add that existing column and MySQL raises 1060.
    We apply the migration normally, but skip only CreateModel/AddField database
    operations whose table/column is already present.  Their state_forwards()
    operations still run, so Django's migration state remains accurate.  Missing
    schema pieces and all other migration operations are still executed.
    """
    from django.db.migrations.executor import MigrationExecutor
    from django.db.migrations.operations.models import CreateModel
    from django.db.migrations.operations.fields import AddField

    _, connection, _, _ = django_database_state()
    executor = MigrationExecutor(connection)
    targets = executor.loader.graph.leaf_nodes()
    plan = executor.migration_plan(targets)
    state = executor._create_project_state(with_applied_migrations=True)

    for migration, backwards in plan:
        if backwards:
            # Railway startup only advances migrations; rollback plans are not
            # expected from leaf targets.
            continue

        patched = []
        if migration.app_label == "portal":
            tables = set(connection.introspection.table_names())
            for operation in migration.operations:
                skip = False
                if isinstance(operation, CreateModel):
                    table = operation.options.get("db_table") or (
                        f"{migration.app_label}_{operation.name}".lower()
                    )
                    skip = table in tables
                    if skip:
                        print(
                            f"[Railway startup] {table} already exists; "
                            "adopting its table instead of recreating it.",
                            flush=True,
                        )
                elif isinstance(operation, AddField):
                    try:
                        model = __import__("django.apps", fromlist=["apps"]).apps.get_model(
                            migration.app_label, operation.model_name
                        )
                    except LookupError:
                        model = None
                    if model is not None:
                        table = model._meta.db_table
                        if table in tables:
                            with connection.cursor() as cursor:
                                columns = {
                                    col.name for col in
                                    connection.introspection.get_table_description(cursor, table)
                                }
                            # Migration operation fields are not bound to a
                            # model class, so Django has not populated Field.column.
                            # Derive the database column from db_column/name instead.
                            field = operation.field
                            column = field.db_column or operation.name
                            if field.many_to_one or field.one_to_one:
                                if not field.db_column:
                                    column = f"{operation.name}_id"
                            skip = column in columns
                            if skip:
                                print(
                                    f"[Railway startup] {table}.{column} "
                                    "already exists; skipping duplicate AddField.",
                                    flush=True,
                                )
                if skip:
                    original = getattr(operation, "database_forwards", None)
                    operation.database_forwards = (
                        lambda app_label, schema_editor, from_state, to_state: None
                    )
                    patched.append((operation, original))

        try:
            state = executor.apply_migration(state, migration)
        finally:
            for operation, original in patched:
                if original is None:
                    try:
                        del operation.database_forwards
                    except AttributeError:
                        pass
                else:
                    operation.database_forwards = original

    print(
        "[Railway startup] Migration plan completed with existing portal "
        "tables/columns safely adopted.",
        flush=True,
    )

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
    # Apply migrations with per-operation schema adoption. This handles imported
    # databases where a table/column exists but its migration record is absent.
    reconcile_existing_portal_migration_schema()

    for command in (
        ("ensure_member_registration_schema",),
        ("ensure_admin_group",),
        ("ensure_site_settings_schema",),
        ("ensure_thrift_schema",),
    ):
        run_manage(*command)

    # Password-reset SMTP calls must be allowed to time out and return a
    # controlled response instead of having Gunicorn kill the worker at its
    # 30-second default. SMTP itself is capped at 10 seconds in settings.py.
    # The longer worker timeout also protects other legitimate slower requests.
    os.execvp(
        "gunicorn",
        [
            "gunicorn",
            "config.wsgi:application",
            "--bind", f"0.0.0.0:{port}",
            "--timeout", "90",
            "--graceful-timeout", "30",
            "--access-logfile", "-",
            "--error-logfile", "-",
            "--capture-output",
        ],
    )


if __name__ == "__main__":
    main()
