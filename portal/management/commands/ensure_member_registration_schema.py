from django.core.management.base import BaseCommand
from django.db import connection
from portal.models import Member

class Command(BaseCommand):
    help = (
        "Idempotently add the new membership-registration columns when upgrading "
        "a database whose original generated initial migration is already marked applied."
    )

    def handle(self, *args, **options):
        table = Member._meta.db_table
        with connection.cursor() as cursor:
            tables = connection.introspection.table_names(cursor)
        if table not in tables:
            self.stdout.write(self.style.WARNING(
                f"{table} does not exist yet; run migrate before this command."
            ))
            return

        with connection.cursor() as cursor:
            existing = {
                col.name for col in connection.introspection.get_table_description(cursor, table)
            }

        added = []
        # Add missing concrete fields using Django's schema editor so field types,
        # indexes and FK constraints follow the configured MariaDB backend.
        fields = [
            field for field in Member._meta.local_fields
            if field.column not in existing and field.name not in ("id",)
        ]
        # Add ordinary columns before foreign keys to keep the operation predictable.
        fields.sort(key=lambda f: bool(getattr(f, "remote_field", None)))
        with connection.schema_editor() as schema_editor:
            for field in fields:
                schema_editor.add_field(Member, field)
                added.append(field.column)
        if added:
            self.stdout.write(self.style.SUCCESS(
                "Added missing membership columns: " + ", ".join(added)
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                "Membership registration schema is already up to date."
            ))
