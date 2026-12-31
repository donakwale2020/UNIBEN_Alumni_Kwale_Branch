"""Officer permission delegation views.

The endpoint is deliberately isolated from portal.views to avoid import cycles.
It also tolerates legacy Executive rows whose optional member link is stale.
"""
import logging
import re

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect, render

logger = logging.getLogger(__name__)


@login_required
def delegate_officer_permissions(request):
    """Chairman delegates to Vice Chairman; Secretary delegates to Assistant Secretary."""
    from .models import Executive, Member
    from .views import _is_system_admin, _normalised_group_names, _executive_role_names

    groups = _normalised_group_names(request.user)
    exco = _executive_role_names(request.user)
    requested_scope = (
        request.GET.get("scope") or request.POST.get("scope") or ""
    ).strip().upper()

    allowed_scopes = set()
    if _is_system_admin(request.user):
        allowed_scopes.update({"CHAIRMAN", "SECRETARY"})
    if "chairman" in groups or "chairman" in exco:
        allowed_scopes.add("CHAIRMAN")
    if "secretary" in groups or "secretary" in exco:
        allowed_scopes.add("SECRETARY")

    if not allowed_scopes:
        raise PermissionDenied(
            "Only the Chairman or Secretary may delegate these officer permissions."
        )

    scope = requested_scope if requested_scope in allowed_scopes else (
        "CHAIRMAN" if "CHAIRMAN" in allowed_scopes else "SECRETARY"
    )
    target_role = "Vice Chairman" if scope == "CHAIRMAN" else "Assistant Secretary"

    # Do not dereference Executive.member.user in the loop. Older imports may
    # contain a stale member_id because the FK was intentionally unconstrained.
    target = None
    target_user = None
    candidates = Executive.objects.filter(active=True).order_by("display_order", "pk")
    for candidate in candidates:
        label = " ".join(
            (candidate.position or "").lower().replace("_", " ").replace("-", " ").split()
        )
        tokens = set(re.findall(r"[a-z0-9]+", label))
        if scope == "CHAIRMAN":
            is_target_role = "chairman" in tokens and bool({"vice", "deputy"} & tokens)
        else:
            is_target_role = "secretary" in tokens and bool(
                {"assistant", "asst", "deputy"} & tokens
            )
        if not is_target_role:
            continue
        target = candidate
        if candidate.member_id:
            linked_member = Member.objects.filter(pk=candidate.member_id).select_related("user").first()
            if linked_member and linked_member.user_id:
                target_user = linked_member.user
        break

    if request.method == "POST":
        if not target or not target_user:
            messages.error(
                request,
                f"Register {target_role} and link the officer to an active member login before delegating permissions.",
            )
            return redirect(f"{request.path}?scope={scope}")

        # Use distinct delegated groups. Adding the canonical Chairman or
        # Secretary group would incorrectly confer the principal officer role.
        delegated_group_name = f"Delegated {scope.title()}"
        with transaction.atomic():
            delegated_group, _ = Group.objects.get_or_create(name=delegated_group_name)
            if request.POST.get("action") == "revoke":
                target_user.groups.remove(delegated_group)
                messages.success(
                    request, f"Delegated {scope.title()} permissions revoked from {target_role}."
                )
            else:
                target_user.groups.add(delegated_group)
                messages.success(
                    request, f"{target_role} has been granted delegated {scope.title()} permissions."
                )
        return redirect(f"{request.path}?scope={scope}")

    granted = bool(
        target_user and target_user.groups.filter(
            name=f"Delegated {scope.title()}"
        ).exists()
    )
    return render(request, "portal/delegate_officer_permissions.html", {
        "scope": scope,
        "target_role": target_role,
        "target": target,
        "target_user": target_user,
        "granted": granted,
    })
