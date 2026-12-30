from django.core.management.base import BaseCommand
from django.db import connection
from portal.models import SiteSettings


class Command(BaseCommand):
    help = (
        "Safely add SiteSettings columns missing from an existing V10 or earlier "
        "database. This repairs legacy tables without dropping records."
    )

    # These are the fields introduced or expanded for the website content editor.
    # Use Django's schema editor so MariaDB column types/defaults match the model.
    CONTENT_FIELDS = (
        "about_title",
        "about_text",
        "mission",
        "vision",
        "whatsapp_url",
        "facebook_url",
        "instagram_url",
        "x_url",
        "linkedin_url",
        "youtube_url",
        "tiktok_url",
        "worldwide_url",
        "anthem_audio_url",
        "anthem_video_url",
    )

    def handle(self, *args, **options):
        table = SiteSettings._meta.db_table

        with connection.cursor() as cursor:
            tables = set(connection.introspection.table_names(cursor))

        if table not in tables:
            # Repair databases whose migration history says the initial schema
            # was applied even though this table is absent. SiteSettings has no
            # foreign-key dependencies, so it can be safely recreated without
            # touching any other table or existing data.
            with connection.schema_editor() as schema_editor:
                schema_editor.create_model(SiteSettings)
            self.stdout.write(self.style.SUCCESS(
                f"Created missing {table} table; no existing records were changed."
            ))
            tables = set(connection.introspection.table_names())

        with connection.cursor() as cursor:
            existing = {
                column.name
                for column in connection.introspection.get_table_description(cursor, table)
            }

        added = []
        missing_fields = []
        for field_name in self.CONTENT_FIELDS:
            field = SiteSettings._meta.get_field(field_name)
            if field.column not in existing:
                missing_fields.append(field)

        if missing_fields:
            with connection.schema_editor() as schema_editor:
                for field in missing_fields:
                    schema_editor.add_field(SiteSettings, field)
                    added.append(field.column)

        if added:
            self.stdout.write(self.style.SUCCESS(
                "Site settings schema repaired. Added columns: " + ", ".join(added)
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                "Site settings schema is already up to date; no columns needed adding."
            ))
