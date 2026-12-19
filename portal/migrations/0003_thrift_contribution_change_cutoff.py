# Generated manually to safely adopt databases where the column was already
# created by an earlier schema-repair/build attempt.
from django.db import migrations, models


def add_contribution_change_cutoff_if_missing(apps, schema_editor):
    """Add the field only when the physical database column is absent."""
    ThriftSettings = apps.get_model("portal", "ThriftSettings")
    table = ThriftSettings._meta.db_table
    connection = schema_editor.connection

    with connection.cursor() as cursor:
        tables = set(connection.introspection.table_names(cursor))
        if table not in tables:
            raise RuntimeError(
                f"Required thrift settings table {table!r} does not exist."
            )
        columns = {
            column.name
            for column in connection.introspection.get_table_description(cursor, table)
        }

    column_name = "contribution_change_cutoff_month"
    if column_name in columns:
        # The database has the column already, but Django may not have recorded
        # this migration. The state operation below will still record the field.
        return

    field = models.PositiveSmallIntegerField(
        default=12,
        help_text=(
            "Last calendar month in which members may change their proposed "
            "monthly contribution (inclusive)."
        ),
    )
    field.set_attributes_from_name(column_name)
    field.model = ThriftSettings
    schema_editor.add_field(ThriftSettings, field)


class Migration(migrations.Migration):
    dependencies = [
        ("portal", "0002_executive_member_executive_show_biography_and_more"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(
                    add_contribution_change_cutoff_if_missing,
                    migrations.RunPython.noop,
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="thriftsettings",
                    name="contribution_change_cutoff_month",
                    field=models.PositiveSmallIntegerField(
                        default=12,
                        help_text=(
                            "Last calendar month in which members may change "
                            "their proposed monthly contribution (inclusive)."
                        ),
                    ),
                ),
            ],
        ),
    ]
