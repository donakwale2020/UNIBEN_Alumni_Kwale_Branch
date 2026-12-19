# Merge migration: preserve both the ThriftMember.account_name field and
# ThriftSettings.contribution_change_cutoff_month field migrations.
#
# The cutoff field is added by 0003_thrift_contribution_change_cutoff.
# This migration intentionally contains no schema operations; it only joins
# the two migration branches into one history.
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("portal", "0003_thriftmember_account_name"),
        ("portal", "0003_thrift_contribution_change_cutoff"),
    ]

    operations = []
