from django.db.models.signals import post_migrate
from django.dispatch import receiver
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

@receiver(post_migrate)
def create_branch_roles(sender, **kwargs):
    if sender.name != "portal":
        return
    role_names = ["Chairman", "Secretary", "Treasurer", "Financial Secretary", "Welfare Officer", "Media Officer", "Elections Committee", "Member"]
    for name in role_names:
        Group.objects.get_or_create(name=name)
    # Least-privilege starter permissions. Administrators may refine these in Django Admin.
    grants = {
        "Secretary": {"member": {"view", "change"}, "meeting": {"view", "add", "change"}, "meetingminutes": {"view", "add", "change"}, "announcement": {"view", "add", "change"}, "diaryentry": {"view", "add", "change"}},
        "Treasurer": {"financialassessment": {"view", "add", "change"}, "payment": {"view", "add", "change"}, "bankstatementimport": {"view", "add", "change"}, "bankstatementline": {"view", "change"}},
        "Financial Secretary": {"financialassessment": {"view"}, "payment": {"view", "change"}},
        "Welfare Officer": {"welfarerequest": {"view", "change"}},
        "Media Officer": {"mediaitem": {"view", "add", "change"}, "downloaditem": {"view", "add", "change"}},
        "Elections Committee": {"alumnielection": {"view", "add", "change"}, "electionnomination": {"view", "add", "change"}, "electionballot": {"view"}, "electionparticipation": {"view"}, "secretballot": {"view"}},
        "Chairman": {"member": {"view", "change"}, "executive": {"view"}, "past executive": {"view"}, "meeting": {"view"}, "meetingminutes": {"view"}, "announcement": {"view"}},
    }
    for group_name, models in grants.items():
        group = Group.objects.get(name=group_name)
        for model_name, actions in models.items():
            ct = ContentType.objects.filter(app_label="portal", model=model_name.replace(" ", "").lower()).first()
            if not ct:
                continue
            perms = Permission.objects.filter(content_type=ct, codename__in=[f"{action}_{ct.model}" for action in actions])
            group.permissions.add(*perms)
