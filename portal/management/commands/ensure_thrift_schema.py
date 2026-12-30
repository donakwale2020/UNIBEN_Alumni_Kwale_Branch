from django.core.management.base import BaseCommand
from django.db import connection

from portal.models import (
    DownloadItem,
    ThriftMember,
    ThriftSettings,
    ThriftFinancialYear,
    ThriftContributionRate,
    ThriftCommitteeMember,
    ThriftPayment,
    ThriftMonthAllocation,
    ThriftLoan,
    ThriftLoanSurety,
    ThriftLoanRepayment,
    ThriftLoanSnapshot,
    ThriftOtherIncome,
    ThriftDividendRun,
    ThriftDividendLine,
)


class Command(BaseCommand):
    help = (
        "Safely create missing thrift tables in dependency order and add the "
        "thrift-download visibility column. Existing tables and records are preserved."
    )

    # Keep this order dependency-aware. In particular, ThriftMember MUST exist
    # before ThriftCommitteeMember because the latter has a FK to it. Likewise,
    # payment/loan/run parent tables must exist before their dependent tables.
    MODEL_CREATION_ORDER = (
        ThriftMember,
        ThriftSettings,
        ThriftFinancialYear,
        ThriftContributionRate,
        ThriftCommitteeMember,
        ThriftPayment,
        ThriftMonthAllocation,
        ThriftLoan,
        ThriftLoanSurety,
        ThriftLoanRepayment,
        ThriftLoanSnapshot,
        ThriftOtherIncome,
        ThriftDividendRun,
        ThriftDividendLine,
    )

    def _table_names(self):
        with connection.cursor() as cursor:
            return set(connection.introspection.table_names(cursor))

    def _columns(self, table_name):
        # Do not ask Django to describe a table which has not been created.
        if table_name not in self._table_names():
            return set()
        with connection.cursor() as cursor:
            return {
                column.name
                for column in connection.introspection.get_table_description(cursor, table_name)
            }

    def handle(self, *args, **options):
        tables = self._table_names()

        for model in self.MODEL_CREATION_ORDER:
            table_name = model._meta.db_table
            if table_name in tables:
                continue

            # Refresh before each create because schema_editor may create
            # intermediary tables (for example, auto-created M2M tables).
            tables = self._table_names()
            if table_name in tables:
                continue

            try:
                with connection.schema_editor() as editor:
                    editor.create_model(model)
            except Exception as exc:
                raise RuntimeError(
                    f"Could not create {table_name}. Check that its referenced "
                    f"parent tables exist and that their FK column types, indexes "
                    f"and storage engines are compatible. Original database error: {exc}"
                ) from exc

            tables = self._table_names()
            self.stdout.write(self.style.SUCCESS(f"Created {table_name}"))

        # Add the optional DownloadItem field only when its parent table exists.
        download_table = DownloadItem._meta.db_table
        tables = self._table_names()
        if download_table not in tables:
            self.stdout.write(self.style.WARNING(
                f"Skipped {download_table}.thrift_report because {download_table} "
                "does not exist; run Django migrations first."
            ))
        else:
            field = DownloadItem._meta.get_field("thrift_report")
            columns = self._columns(download_table)
            if field.column not in columns:
                with connection.schema_editor() as editor:
                    editor.add_field(DownloadItem, field)
                self.stdout.write(self.style.SUCCESS("Added DownloadItem.thrift_report"))

        # Safely add fields introduced in later releases to existing tables.
        for model in (ThriftSettings, ThriftPayment, ThriftLoanRepayment, ThriftLoan):
            table_name = model._meta.db_table
            if table_name not in self._table_names():
                continue
            columns = self._columns(table_name)
            missing = [
                field for field in model._meta.local_fields
                if field.column not in columns
            ]
            if missing:
                with connection.schema_editor() as editor:
                    for field in missing:
                        editor.add_field(model, field)
                self.stdout.write(self.style.SUCCESS(
                    f"Updated {table_name}: " + ", ".join(field.name for field in missing)
                ))

        self.stdout.write(self.style.SUCCESS("Thrift schema verification complete."))
