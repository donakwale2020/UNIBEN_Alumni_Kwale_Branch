from django.core.management.base import BaseCommand
from django.db import connection
from portal.models import ContributionActivity, FinancialYearOpening, Expenditure, Payment

class Command(BaseCommand):
    help = "Create Association contribution, opening-balance and expenditure tables and add Payment.contribution_activity for existing databases."

    def handle(self, *args, **options):
        models = [ContributionActivity, FinancialYearOpening, Expenditure]
        with connection.cursor() as cursor:
            tables = set(connection.introspection.table_names(cursor))
        for model in models:
            if model._meta.db_table not in tables:
                with connection.schema_editor() as editor:
                    editor.create_model(model)
                tables.add(model._meta.db_table)
                self.stdout.write(self.style.SUCCESS(f"Created {model._meta.db_table}"))
        with connection.cursor() as cursor:
            columns = {c.name for c in connection.introspection.get_table_description(cursor, Payment._meta.db_table)}
        missing = [field for field in Payment._meta.local_fields if field.column not in columns]
        if missing:
            with connection.schema_editor() as editor:
                for field in missing:
                    editor.add_field(Payment, field)
            self.stdout.write(self.style.SUCCESS("Added Payment fields: " + ", ".join(field.name for field in missing)))
        self.stdout.write(self.style.SUCCESS("Association finance schema is ready."))
