from django.db import migrations, models
import django.db.models.deletion


def link_legacy_appointments_to_thrift_members(apps, schema_editor):
    Committee = apps.get_model("portal", "ThriftCommitteeMember")
    ThriftMember = apps.get_model("portal", "ThriftMember")
    db = schema_editor.connection.alias

    for appointment in Committee.objects.using(db).filter(
        member__isnull=False, thrift_member__isnull=True
    ).iterator():
        thrift_member = ThriftMember.objects.using(db).filter(
            association_member_id=appointment.member_id,
            status="ACTIVE",
        ).order_by("pk").first()
        if thrift_member and not Committee.objects.using(db).filter(
            thrift_member_id=thrift_member.pk
        ).exclude(pk=appointment.pk).exists():
            Committee.objects.using(db).filter(pk=appointment.pk).update(
                thrift_member_id=thrift_member.pk
            )


class Migration(migrations.Migration):
    dependencies = [
        ("portal", "0005_thriftcommittee_prelogin_appointments"),
    ]

    operations = [
        migrations.AddField(
            model_name="thriftcommitteemember",
            name="thrift_member",
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="committee_appointment",
                to="portal.thriftmember",
            ),
        ),
        migrations.RunPython(
            link_legacy_appointments_to_thrift_members,
            migrations.RunPython.noop,
        ),
    ]
