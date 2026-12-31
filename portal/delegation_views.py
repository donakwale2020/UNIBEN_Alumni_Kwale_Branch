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
    requested_scope = (request.GET.get("scope") or request.POST.get("scope") or "").strip().upper()
    allowed_scopes = set()
    if _is_system_admin(request.user):
        allowed_scopes.update({"CHAIRMAN", "SECRETARY"})
    if "chairman" in groups or "chairman" in exco:
        allowed_scopes.add("CHAIRMAN")
    if "secretary" in groups or "secretary" in exco:
        allowed_scopes.add("SECRETARY")
    if not allowed_scopes:
        raise PermissionDenied("Only the Chairman or Secretary may delegate these officer permissions.")
    # Honour the scope selected on the dashboard. This matters when one account
    # has both appointments: the Secretary must still be able to delegate the
    # Secretary scope instead of always being routed to Chairman.
    scope = requested_scope if requested_scope in allowed_scopes else (
        "CHAIRMAN" if "CHAIRMAN" in allowed_scopes else "SECRETARY"
    )

    target_role = "Vice Chairman" if scope == "CHAIRMAN" else "Assistant Secretary"
    # Accept legacy/plural position labels while preferring the canonical role.
    target_candidates = Executive.objects.filter(active=True).select_related(
        "member__user"
    ).order_by("display_order", "pk")
    target = None
    for candidate in target_candidates:
        label = " ".join((candidate.position or "").lower().replace("_", " ").replace("-", " ").split())
        tokens = set(__import__("re").findall(r"[a-z0-9]+", label))
        if scope == "CHAIRMAN":
            matches = "chairman" in tokens and bool({"vice", "deputy"} & tokens)
        else:
            matches = "secretary" in tokens and bool({"assistant", "asst", "deputy"} & tokens)
        if matches:
            target = candidate
            break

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
