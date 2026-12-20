# Merge migration: joins the committee appointment and financial-year branches.
# No database operations are required; both branches are preserved.
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("portal", "0006_thriftcommittee_uses_thriftmember"),
        ("portal", "0007_thriftfinancialyear"),
    ]

    operations = []
