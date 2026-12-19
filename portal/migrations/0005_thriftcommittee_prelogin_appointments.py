from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def link_existing_appointments(apps, schema_editor):
    Committee = apps.get_model("portal", "ThriftCommitteeMember")
    Member = apps.get_model("portal", "Member")
    db = schema_editor.connection.alias
    for appointment in Committee.objects.using(db).filter(user__isnull=False, member__isnull=True).iterator():
        member = Member.objects.using(db).filter(user_id=appointment.user_id).first()
        if member:
            Committee.objects.using(db).filter(pk=appointment.pk).update(member_id=member.pk)


class Migration(migrations.Migration):
    dependencies = [
        ("portal", "0004_thriftsettings_contribution_change_cutoff_month"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="thriftcommitteemember",
            name="member",
            field=models.OneToOneField(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name="thrift_committee_appointment", to="portal.member",
            ),
        ),
        migrations.AlterField(
            model_name="thriftcommitteemember",
            name="user",
            field=models.OneToOneField(
                blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                related_name="thrift_committee_role", to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(link_existing_appointments, migrations.RunPython.noop),
    ]
