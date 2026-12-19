from django.core.management.base import BaseCommand
from django.db import connection
from portal.models import (
    DownloadItem, ThriftCommitteeMember, ThriftSettings, ThriftMember,
    ThriftContributionRate, ThriftPayment, ThriftMonthAllocation, ThriftLoan, ThriftLoanRepayment,
    ThriftLoanSnapshot, ThriftOtherIncome, ThriftDividendRun, ThriftDividendLine, ThriftLoanSurety,
)

class Command(BaseCommand):
    help = "Safely create missing dedicated thrift tables and the thrift-download visibility column."

    def handle(self, *args, **options):
        models = [
            ThriftCommitteeMember, ThriftSettings, ThriftMember, ThriftContributionRate, ThriftPayment,
            ThriftMonthAllocation, ThriftLoan, ThriftLoanRepayment,
            ThriftLoanSnapshot, ThriftOtherIncome, ThriftDividendRun, ThriftDividendLine, ThriftLoanSurety,
        ]
        with connection.cursor() as cursor:
            tables = set(connection.introspection.table_names(cursor))
        for model in models:
            if model._meta.db_table not in tables:
                with connection.schema_editor() as editor:
                    editor.create_model(model)
                tables.add(model._meta.db_table)
                self.stdout.write(self.style.SUCCESS(f"Created {model._meta.db_table}"))
        with connection.cursor() as cursor:
            columns = {col.name for col in connection.introspection.get_table_description(cursor, DownloadItem._meta.db_table)}
        field = DownloadItem._meta.get_field("thrift_report")
        if field.column not in columns:
            with connection.schema_editor() as editor:
                editor.add_field(DownloadItem, field)
            self.stdout.write(self.style.SUCCESS("Added DownloadItem.thrift_report"))
        # Add fields introduced to existing payment and loan-repayment tables.
        for model in (ThriftSettings, ThriftPayment, ThriftLoanRepayment, ThriftLoan):
            with connection.cursor() as cursor:
                columns = {c.name for c in connection.introspection.get_table_description(cursor, model._meta.db_table)}
            missing = [f for f in model._meta.local_fields if f.column not in columns]
            if missing:
                with connection.schema_editor() as editor:
                    for field in missing:
                        editor.add_field(model, field)
                self.stdout.write(self.style.SUCCESS(f"Updated {model._meta.db_table}: {', '.join(f.name for f in missing)}"))
        self.stdout.write(self.style.SUCCESS("Thrift schema verification complete."))
