from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

class Command(BaseCommand):
    help = "Create/update the Admin group with full portal and user/group administration permissions."

    def handle(self, *args, **options):
        group, _ = Group.objects.get_or_create(name="Admin")
        portal_permissions = Permission.objects.filter(content_type__app_label="portal")
        auth_permissions = Permission.objects.filter(
            content_type__app_label="auth",
            content_type__model__in=["user", "group"]
        )
        group.permissions.set(list(portal_permissions) + list(auth_permissions))
        self.stdout.write(self.style.SUCCESS(
            f"Admin group ready with {group.permissions.count()} permissions. "
            "Assign trusted staff users to this group and set is_staff=True."
        ))
