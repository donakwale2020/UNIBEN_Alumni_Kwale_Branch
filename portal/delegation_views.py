"""Officer permission delegation views.

Kept separate from portal.views so URL loading does not depend on a symbol
being present in the large legacy views module (which previously caused the
Django URL system check to fail on some Windows installations).
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render


@login_required
def delegate_officer_permissions(request):
    """Chairman delegates Chairman scope to Vice Chairman; Secretary to Assistant Secretary."""
    # Import the project helpers and model only when the endpoint is requested.
    # This avoids circular imports while portal.urls is being loaded.
    from .models import Executive
    from .views import _is_system_admin, _normalised_group_names, _executive_role_names

    groups = _normalised_group_names(request.user)
    exco = _executive_role_names(request.user)
    if _is_system_admin(request.user):
        scope = (request.GET.get("scope") or request.POST.get("scope") or "").upper()
        if scope not in {"CHAIRMAN", "SECRETARY"}:
            scope = "CHAIRMAN"
    elif "chairman" in groups or "chairman" in exco:
        scope = "CHAIRMAN"
    elif "secretary" in groups or "secretary" in exco:
        scope = "SECRETARY"
    else:
        raise PermissionDenied("Only the Chairman or Secretary may delegate these officer permissions.")

    target_role = "Vice Chairman" if scope == "CHAIRMAN" else "Assistant Secretary"
    # Accept legacy/plural position labels while preferring the canonical role.
    target_positions = [target_role]
    if scope == "CHAIRMAN":
        target_positions += ["Vice Chairmen", "Vice Chairman"]
    else:
        target_positions += ["Assistant Secretary"]
    target = Executive.objects.filter(
        active=True, position__in=target_positions
    ).select_related("member__user").order_by("position", "pk").first()

    if request.method == "POST":
        if not target or not target.member_id or not target.member.user_id:
            messages.error(
                request,
                f"Register {target_role} and link the officer to a member login before delegating permissions.",
            )
        else:
            delegated_group, _ = Group.objects.get_or_create(name=scope.title())
            user = target.member.user
            if request.POST.get("action") == "revoke":
                user.groups.remove(delegated_group)
                messages.success(request, f"Delegated {scope.title()} permissions revoked from {target_role}.")
            else:
                user.groups.add(delegated_group)
                messages.success(request, f"{target_role} has been granted delegated {scope.title()} permissions.")
        return redirect("delegate_officer_permissions")

    granted = bool(
        target and target.member_id and target.member.user_id
        and target.member.user.groups.filter(name=scope.title()).exists()
    )
    return render(request, "portal/delegate_officer_permissions.html", {
        "scope": scope,
        "target_role": target_role,
        "target": target,
        "granted": granted,
    })
