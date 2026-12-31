from .models import SiteSettings, ThriftCommitteeMember, Member
import json

def site_settings(request):
    # Password-reset pages must remain available even if the optional site
    # settings table is temporarily unavailable on the production database.
    # These public authentication pages can render safely without site_config.
    if request.path_info.startswith("/password/reset/"):
        return {"site_config": None}
    try:
        return {"site_config": SiteSettings.objects.first()}
    except Exception:
        import logging
        logging.getLogger(__name__).exception("Unable to load optional site settings")
        return {"site_config": None}

def _is_system_admin(user):
    """Recognise all system administrator tiers consistently in navigation."""
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    # Support the Admin, primary/secondary Admin and Superuser group labels
    # used by installations created under earlier versions of the portal.
    for group_name in user.groups.values_list("name", flat=True):
        normalized = " ".join(group_name.lower().replace("_", " ").replace("-", " ").split())
        if "admin" in normalized or "superuser" in normalized or "super user" in normalized:
            return True
    return False

def thrift_navigation(request):
    user = request.user
    if user.is_authenticated:
        is_admin = _is_system_admin(user)
        team = ThriftCommitteeMember.objects.filter(user=user, active=True).first()
        is_team = bool(team) or is_admin
        can_appoint = is_admin or user.groups.filter(name__in=["Chairman","Secretary"]).exists()
        finance_dash = is_admin or user.groups.filter(name__in=["Chairman", "Secretary", "Financial Secretary"]).exists()
        finance_manage = is_admin or user.groups.filter(name__in=["Chairman", "Secretary", "Financial Secretary"]).exists()
        bank_account_central = is_admin or user.groups.filter(name__in=["Chairman", "Treasurer"]).exists()
        bank_account_thrift = is_admin or bool(team and team.role in ["CHAIRMAN", "SECRETARY"])
        member = Member.objects.filter(user=user).only("access_modules").first()
        try:
            member_modules = json.loads(member.access_modules or "[]") if member else []
        except (TypeError, ValueError):
            member_modules = []
        return {
            "member_access_modules": member_modules,
            "member_can_access_thrift": is_admin or "thrift" in member_modules,
            "member_can_access_finance": is_admin or "finance" in member_modules,
            "is_thrift_team_member": is_team,
            "thrift_team_role": team.role if team else ("ADMIN" if is_admin else ""),
            "can_manage_thrift_committee": can_appoint,
            "can_view_financial_update": finance_dash,
            "can_manage_association_finance": finance_manage,
            "can_manage_association_bank_accounts": bank_account_central,
            "can_manage_thrift_bank_accounts": bank_account_thrift,
            "is_system_admin": is_admin,
        }
    return {
        "member_access_modules": [],
        "member_can_access_thrift": False,
        "member_can_access_finance": False,
        "is_thrift_team_member": False,
        "thrift_team_role": "",
        "can_manage_thrift_committee": False,
        "can_view_financial_update": False,
        "can_manage_association_finance": False,
        "can_manage_association_bank_accounts": False,
        "can_manage_thrift_bank_accounts": False,
        "is_system_admin": False,
    }
