import uuid, requests, csv, io, os, re
from django.core.files.base import ContentFile
from decimal import Decimal
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth import update_session_auth_hash
from django.db.models import Sum, Count, Value, CharField
from django.db.models.functions import Lower, Trim, Replace
from django.db import IntegrityError, transaction
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.db.models import Q
from django.core.exceptions import PermissionDenied
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from .models import *
from .forms import (MemberRegistrationForm, MediaUploadForm, MemberDiaryForm, MeetingMinutesForm,
                    ExecutiveForm, PastLeadershipForm, SiteSettingsForm, AnnouncementForm,
                     DownloadItemForm, EmploymentOpportunityForm, AlumniAwardForm, BankPaymentSubmissionForm, MemberProfileChangeForm)



_PROFILE_CHANGE_SCHEMA_READY = False
def _ensure_profile_change_schema():
    global _PROFILE_CHANGE_SCHEMA_READY
    if _PROFILE_CHANGE_SCHEMA_READY: return
    from django.db import connection
    model = MemberProfileChangeRequest
    with connection.cursor() as cursor: tables = set(connection.introspection.table_names(cursor))
    if model._meta.db_table not in tables:
        with connection.schema_editor() as editor: editor.create_model(model)
    _PROFILE_CHANGE_SCHEMA_READY = True

def _audit_event(actor, action, model_name, object_id="", description=""):
    AuditTrail.objects.create(actor=actor, action=action, model_name=model_name, object_id=str(object_id), description=description)

_PAYMENT_SCHEMA_READY = False
_COLLECTION_BANK_SCHEMA_READY = False
_BANK_ALERT_SCHEMA_READY = False

def _bank_payment_authorised(user):
    if not user.is_authenticated:
        return False
    groups = {" ".join(n.lower().replace("_", " ").replace("-", " ").split()) for n in user.groups.values_list("name", flat=True)}
    return bool(user.is_superuser or user.has_perm("portal.change_payment") or _is_system_admin(user) or
                groups.intersection({"treasurer", "financial secretary", "admin", "chairman"}))

def _ensure_bank_alert_schema():
    global _BANK_ALERT_SCHEMA_READY
    if _BANK_ALERT_SCHEMA_READY: return
    from django.db import connection
    model = BankAlertVerification
    with connection.cursor() as cursor: tables = set(connection.introspection.table_names(cursor))
    if model._meta.db_table not in tables:
        with connection.schema_editor() as editor: editor.create_model(model)
    _BANK_ALERT_SCHEMA_READY = True
def _ensure_collection_bank_schema():
    global _COLLECTION_BANK_SCHEMA_READY
    if _COLLECTION_BANK_SCHEMA_READY: return
    from django.db import connection
    with connection.cursor() as cursor:
        tables = set(connection.introspection.table_names(cursor))
    if CollectionBankAccount._meta.db_table not in tables:
        with connection.schema_editor() as editor: editor.create_model(CollectionBankAccount)
        tables.add(CollectionBankAccount._meta.db_table)
    for model in (Payment, ThriftPayment, ThriftLoanRepayment):
        if model._meta.db_table not in tables:
            continue
        with connection.cursor() as cursor:
            cols = {c.name for c in connection.introspection.get_table_description(cursor, model._meta.db_table)}
        missing = [f for f in model._meta.local_fields if f.column not in cols and f.name in {
            "collection_account_id_snapshot", "bank_name_snapshot", "account_name_snapshot", "account_number_snapshot"
        }]
        if missing:
            with connection.schema_editor() as editor:
                for field in missing: editor.add_field(model, field)
    _COLLECTION_BANK_SCHEMA_READY = True

def _visible_collection_accounts(scope, category):
    _ensure_collection_bank_schema()
    return CollectionBankAccount.objects.filter(scope=scope, category=category, is_active=True).exclude(
        bank_name="").exclude(account_name="").exclude(account_number="").order_by("bank_name", "account_name")

def _snapshot_collection_account(obj, account):
    if account:
        obj.collection_account_id_snapshot = account.pk
        obj.bank_name_snapshot = account.bank_name
        obj.account_name_snapshot = account.account_name
        obj.account_number_snapshot = account.account_number

def _collection_account_from_post(request, scope, category):
    _ensure_collection_bank_schema()
    raw = request.POST.get("collection_account", "").strip()
    if not raw: return None
    account = CollectionBankAccount.objects.filter(pk=raw, scope=scope, category=category, is_active=True).first()
    if not account or not account.is_complete:
        raise ValueError("Select an active bank account with complete details.")
    return account

@login_required
def manage_collection_bank_accounts(request):
    _ensure_collection_bank_schema()
    groups = _normalised_group_names(request.user)
    is_admin = _is_system_admin(request.user)
    central_allowed = is_admin or "chairman" in groups or "treasurer" in groups
    thrift_allowed = is_admin or ThriftCommitteeMember.objects.filter(
        user=request.user, active=True, role__in=["CHAIRMAN", "SECRETARY"]
    ).exists()
    if not central_allowed and not thrift_allowed:
        raise PermissionDenied("You are not authorised to manage collection bank accounts.")
    scope = request.GET.get("scope", "ASSOCIATION").upper()
    if scope not in ("ASSOCIATION", "THRIFT"): scope = "ASSOCIATION"
    if scope == "ASSOCIATION" and not central_allowed: scope = "THRIFT"
    if scope == "THRIFT" and not thrift_allowed: scope = "ASSOCIATION"
    if request.method == "POST":
        action = request.POST.get("action", "save")
        account_id = request.POST.get("account_id")
        account = CollectionBankAccount.objects.filter(pk=account_id, scope=scope).first() if account_id else None
        if action == "toggle" and account:
            account.is_active = not account.is_active
            account.updated_by = request.user
            account.save(update_fields=["is_active", "updated_by", "updated_at"])
            _audit_event(request.user, "UPDATE", "CollectionBankAccount", account.pk,
                         f"{'Activated' if account.is_active else 'Deactivated'} {scope} collection account {account.bank_name} / {account.account_number}")
            messages.success(request, "Bank account status updated.")
            return redirect(f"{request.path}?scope={scope}")
        category = request.POST.get("category", "")
        allowed_categories = {k for k, label in CollectionBankAccount.CATEGORY_CHOICES if
            (scope == "ASSOCIATION" and k in ("DUES", "LEVY", "ASSOCIATION_OTHER")) or
            (scope == "THRIFT" and k in ("THRIFT_CONTRIBUTION", "LOAN_REPAYMENT", "LOAN_ADMIN_FEE"))}
        bank_name = request.POST.get("bank_name", "").strip() or "Unspecified Bank"
        account_name = request.POST.get("account_name", "").strip()
        account_number = request.POST.get("account_number", "").strip()
        if category not in allowed_categories or not bank_name or not account_name or not account_number:
            messages.error(request, "Complete all required bank details and select a valid collection category.")
        else:
            if account is None: account = CollectionBankAccount(scope=scope, created_by=request.user)
            account.category, account.bank_name = category, bank_name
            account.account_name, account.account_number = account_name, account_number
            account.notes = request.POST.get("notes", "").strip()
            account.is_active = request.POST.get("is_active") == "on"
            account.updated_by = request.user
            account.save()
            _audit_event(request.user, "SAVE", "CollectionBankAccount", account.pk,
                         f"Saved {scope} account {bank_name} / {account_number} for {category}")
            messages.success(request, "Collection bank account saved.")
            return redirect(f"{request.path}?scope={scope}")
    accounts = CollectionBankAccount.objects.filter(scope=scope).order_by("category", "bank_name")
    return render(request, "portal/manage_collection_bank_accounts.html", {
        "scope": scope, "accounts": accounts,
        "categories": [x for x in CollectionBankAccount.CATEGORY_CHOICES if
            (scope == "ASSOCIATION" and x[0] in ("DUES", "LEVY", "ASSOCIATION_OTHER")) or
            (scope == "THRIFT" and x[0] in ("THRIFT_CONTRIBUTION", "LOAN_REPAYMENT", "LOAN_ADMIN_FEE"))],
        "editing": CollectionBankAccount.objects.filter(pk=request.GET.get("edit"), scope=scope).first() if request.GET.get("edit") else None,
        "can_manage_association": central_allowed, "can_manage_thrift": thrift_allowed,
    })

def _ensure_payment_schema():
    """Add newly introduced payment columns safely to legacy databases."""
    _ensure_association_finance_schema()
    global _PAYMENT_SCHEMA_READY
    if _PAYMENT_SCHEMA_READY:
        return
    from django.db import connection
    model = Payment
    with connection.cursor() as cursor:
        columns = {col.name for col in connection.introspection.get_table_description(cursor, model._meta.db_table)}
    missing = [field for field in model._meta.local_fields if field.column not in columns]
    if missing:
        with connection.schema_editor() as editor:
            for field in missing:
                editor.add_field(model, field)
    _PAYMENT_SCHEMA_READY = True
    _ensure_collection_bank_schema()

def _ensure_thrift_finance_schema():
    """Safely add receipt and approval fields to legacy thrift tables."""
    from django.db import connection
    for model in (ThriftSettings, ThriftMember, ThriftPayment, ThriftLoanRepayment):
        with connection.cursor() as cursor:
            tables = set(connection.introspection.table_names(cursor))
        if model._meta.db_table not in tables:
            continue
        with connection.cursor() as cursor:
            columns = {c.name for c in connection.introspection.get_table_description(cursor, model._meta.db_table)}
        missing = [f for f in model._meta.local_fields if f.column not in columns]
        if missing:
            with connection.schema_editor() as editor:
                for field in missing:
                    editor.add_field(model, field)
    # Older thrift registrations predate the account-name field. Preserve their
    # existing bank details and initialise blank account names from registered names.
    try:
        with connection.cursor() as cursor:
            cursor.execute("UPDATE portal_thriftmember SET account_name = full_name WHERE account_name IS NULL OR TRIM(account_name) = ''")
    except Exception:
        pass

_ASSOC_FINANCE_SCHEMA_READY = False
def _ensure_association_finance_schema():
    """Create new finance tables and add the activity link on older installations."""
    global _ASSOC_FINANCE_SCHEMA_READY
    if _ASSOC_FINANCE_SCHEMA_READY:
        return
    from django.db import connection
    models_to_create = [ContributionActivity, FinancialYearOpening, Expenditure]
    with connection.cursor() as cursor:
        tables = set(connection.introspection.table_names(cursor))
    for model in models_to_create:
        if model._meta.db_table not in tables:
            with connection.schema_editor() as editor:
                editor.create_model(model)
            tables.add(model._meta.db_table)
    with connection.cursor() as cursor:
        payment_columns = {col.name for col in connection.introspection.get_table_description(cursor, Payment._meta.db_table)}
    activity_field = Payment._meta.get_field("contribution_activity")
    if activity_field.column not in payment_columns:
        with connection.schema_editor() as editor:
            editor.add_field(Payment, activity_field)
    _ASSOC_FINANCE_SCHEMA_READY = True

_EXECUTIVE_SCHEMA_READY = False
def _ensure_executive_refinement_schema():
    """Add V71 fields safely to databases created by earlier unmigrated builds."""
    global _EXECUTIVE_SCHEMA_READY
    if _EXECUTIVE_SCHEMA_READY:
        return
    from django.db import connection
    table = Executive._meta.db_table
    with connection.cursor() as cursor:
        tables = set(connection.introspection.table_names(cursor))
    if table in tables:
        with connection.cursor() as cursor:
            columns = {col.name for col in connection.introspection.get_table_description(cursor, table)}
        for field_name in ("member", "show_biography"):
            field = Executive._meta.get_field(field_name)
            if field.column not in columns:
                with connection.schema_editor() as editor:
                    editor.add_field(Executive, field)
    _EXECUTIVE_SCHEMA_READY = True


def home(request):
    _ensure_executive_refinement_schema()
    from datetime import date, timedelta
    today = timezone.localdate()
    birthday_rows = []
    birthdays_today = []
    for person in Member.objects.filter(status="ACTIVE", birthday_reminder_visible=True, date_of_birth__isnull=False):
        try:
            next_date = date(today.year, person.date_of_birth.month, person.date_of_birth.day)
        except ValueError:  # 29 February in a non-leap year
            next_date = date(today.year, 2, 28)
        if next_date < today:
            try:
                next_date = date(today.year + 1, person.date_of_birth.month, person.date_of_birth.day)
            except ValueError:
                next_date = date(today.year + 1, 2, 28)
        if person.date_of_birth.month == today.month and person.date_of_birth.day == today.day:
            birthdays_today.append({"name": person.full_name})
        if next_date <= today + timedelta(days=30):
            birthday_rows.append({"name": person.full_name, "date": next_date.strftime("%d %B"), "sort": next_date})
    birthday_rows.sort(key=lambda row: row["sort"])
    context = {
        "announcements": Announcement.objects.filter(published=True, publish_from__lte=timezone.now())[:4],
        "executives": Executive.objects.filter(active=True).order_by("display_order", "name"),
        "next_meeting": Meeting.objects.filter(completed=False, starts_at__gte=timezone.now()).first(),
        "member_count": Member.objects.filter(status="ACTIVE").count(),
        "photos": MediaItem.objects.filter(published=True, media_type="PHOTO")[:6],
        "upcoming_birthdays": birthday_rows,
        "birthdays_today": birthdays_today,
    }
    return render(request, "portal/home.html", context)

def about(request):
    _ensure_executive_refinement_schema()
    return render(request, "portal/about.html", {
        "executives": Executive.objects.filter(active=True),
        "past_executives": PastExecutive.objects.all(),
    })

def leadership(request):
    _ensure_executive_refinement_schema()
    past = PastExecutive.objects.all()
    return render(request, "portal/leadership.html", {
        "executives": Executive.objects.filter(active=True),
        "past_chairmen": past.filter(position="CHAIRMAN"),
        "past_vice_chairmen": past.filter(position="VICE_CHAIRMAN"),
        "past_secretaries": past.filter(position="SECRETARY"),
        "leadership_sections": [
            ("Past Chairmen", past.filter(position="CHAIRMAN")),
            ("Past Vice Chairmen", past.filter(position="VICE_CHAIRMAN")),
            ("Past Secretaries", past.filter(position="SECRETARY")),
        ],
    })

def _is_system_admin(user):
    """Primary/secondary Superusers and Admin-group accounts have full portal access."""
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    for group_name in user.groups.values_list("name", flat=True):
        normalized = " ".join(group_name.lower().replace("_", " ").replace("-", " ").split())
        if "admin" in normalized or "superuser" in normalized or "super user" in normalized:
            return True
    return False

def _normalised_group_names(user):
    """Return case/spacing-insensitive group labels for legacy role names."""
    if not user.is_authenticated:
        return set()
    return {
        " ".join(name.lower().replace("_", " ").replace("-", " ").split())
        for name in user.groups.values_list("name", flat=True)
    }

def _executive_role_names(user):
    """Return canonical active EXCO roles for the signed-in officer.

    Match legacy EXCO entries through the linked Member, email, or exact
    account/member name. Name matching is deliberately included even when an
    email exists because older imports often contain a different/blank email.
    """
    if not getattr(user, "is_authenticated", False):
        return set()

    identity = Q(member__user=user)
    member = Member.objects.filter(user=user).first()
    emails = {
        (getattr(user, "email", "") or "").strip(),
        ((member.email or "").strip() if member else ""),
    }
    for email in emails:
        if email:
            identity |= Q(email__iexact=email) | Q(member__email__iexact=email)

    names = set()
    for value in (
        getattr(user, "get_full_name", lambda: "")(),
        getattr(user, "username", ""),
        (member.full_name if member else ""),
        (member.former_name if member else ""),
    ):
        value = " ".join((value or "").strip().split())
        if value:
            names.add(value)
    if member:
        structured = " ".join(
            part for part in (member.first_name, member.other_name, member.surname)
            if (part or "").strip()
        ).strip()
        if structured:
            names.add(" ".join(structured.split()))
    for name in names:
        identity |= Q(name__iexact=name)

    # Legacy imports sometimes reverse name order or include extra spacing.
    # Compare normalised full-name tokens as a secondary exact-identity match.
    def _name_key(value):
        return " ".join(sorted(re.findall(r"[a-z0-9]+", (value or "").casefold())))

    name_keys = {_name_key(value) for value in names if _name_key(value)}
    if name_keys:
        matching_ids = [
            row_id for row_id, row_name in Executive.objects.filter(active=True).values_list("pk", "name")
            if _name_key(row_name) in name_keys
        ]
        if matching_ids:
            identity |= Q(pk__in=matching_ids)

    roles = set()
    for position in Executive.objects.filter(active=True).filter(identity).values_list("position", flat=True):
        label = " ".join((position or "").lower().replace("_", " ").replace("-", " ").split())
        if not label:
            continue
        roles.add(label)
        # Canonicalise position labels by role tokens. Branch/General/Financial
        # Secretary and Chairman (Branch) are valid labels, while Vice Chairman
        # and Assistant Secretary must never inherit the principal role.
        tokens = set(re.findall(r"[a-z0-9]+", label))
        if "chairman" in tokens and not ({"vice", "deputy"} & tokens):
            roles.add("chairman")
        elif "chairman" in tokens:
            roles.add("vice chairman")
        if "secretary" in tokens and not ({"assistant", "asst", "deputy"} & tokens):
            roles.add("secretary")
        elif "secretary" in tokens:
            roles.add("assistant secretary")
        if label in {"pro", "public relations officer"} or "public relations officer" in label:
            roles.add("pro")
    return roles


def _can_publish_announcements(user):
    if not user.is_authenticated:
        return False
    groups = _normalised_group_names(user)
    exco = _executive_role_names(user)
    return bool(
        _is_system_admin(user) or groups.intersection({"chairman", "secretary", "pro", "public relations officer"})
        or exco.intersection({"chairman", "secretary", "pro", "public relations officer"})
        or groups.intersection({"delegated chairman", "delegated secretary"})
        or ThriftCommitteeMember.objects.filter(user=user, active=True, role__in=["CHAIRMAN", "SECRETARY"]).exists()
    )


def _can_upload_minutes(user):
    if not user.is_authenticated:
        return False
    groups = _normalised_group_names(user)
    exco = _executive_role_names(user)
    return bool(_is_system_admin(user) or "secretary" in groups or "assistant secretary" in groups
                or "secretary" in exco or "assistant secretary" in exco or "delegated secretary" in groups)


def _is_membership_approver(user):
    """One approval by any authorised officer is sufficient for membership activation."""
    groups = _normalised_group_names(user)
    return bool(
        user.is_authenticated and (
            _is_system_admin(user)
            or "chairman" in groups
            or "secretary" in groups
        )
    )

def _can_manage_executive_register(user):
    """Chairman, Secretary and system administrators may maintain EXCO records."""
    groups = _normalised_group_names(user)
    return bool(user.is_authenticated and (
        _is_system_admin(user) or "chairman" in groups or "secretary" in groups
    ))


def _activate_legacy_single_approvals():
    """Synchronise every recorded one-officer approval to the canonical ACTIVE status.

    Older builds could save the approval actor/flags but later overwrite the
    status back to PENDING from the Django admin edit form.  Treat either
    approval flag or its recorded approver foreign key as authoritative.
    Audit entries are also checked for installations where an earlier build
    recorded the decision before the approval columns were synchronised.
    """
    approved_ids = set(
        Member.objects.filter(
            Q(secretary_approved=True) | Q(chairman_approved=True)
            | Q(secretary_approved_by__isnull=False)
            | Q(chairman_approved_by__isnull=False)
        ).values_list("pk", flat=True)
    )
    try:
        approved_ids.update(
            int(value) for value in AuditTrail.objects.filter(
                model_name="Member",
                action__in=[
                    "MEMBERSHIP_APPROVED", "ADMIN_FULL_APPROVE",
                    "SECRETARY_APPROVE", "CHAIRMAN_APPROVE",
                ],
            ).exclude(object_id="").values_list("object_id", flat=True)
            if str(value).isdigit()
        )
    except Exception:
        # Approval columns remain the primary source; do not block sign-up if
        # a legacy installation has no AuditTrail table yet.
        pass
    if approved_ids:
        Member.objects.filter(pk__in=approved_ids).exclude(
            status__in=["ACTIVE", "SUSPENDED", "DECLINED"]
        ).update(status="ACTIVE")

def _content_manager_required(user):
    # Admin-group membership is authoritative; is_staff is not additionally required.
    return _is_system_admin(user)

@login_required
def content_manager(request):
    if not _content_manager_required(request.user):
        raise PermissionDenied("Only authorised administrators can manage website content.")
    return render(request, "portal/content_manager.html")

@login_required
def manage_executives(request, pk=None):
    _ensure_executive_refinement_schema()
    if not _can_manage_executive_register(request.user):
        raise PermissionDenied("Only Admin, Superuser, Chairman or Secretary may register executives.")
    instance = get_object_or_404(Executive, pk=pk) if pk else None
    if request.method == "POST":
        form = ExecutiveForm(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            member = form.cleaned_data["member"]
            source = form.cleaned_data.get("photo_source") or "PROFILE"
            obj = form.save(commit=False)
            # Registered-member data is authoritative; do not accept manually altered details.
            obj.member = member
            obj.name = member.full_name
            obj.email = member.email or ""
            obj.phone = member.phone or ""
            if obj.position.strip().casefold() == "chairman":
                obj.show_biography = True
            uploaded = request.FILES.get("photograph")
            if source == "PROFILE":
                if member.photograph:
                    try:
                        member.photograph.open("rb")
                        obj.photograph.save(os.path.basename(member.photograph.name), ContentFile(member.photograph.read()), save=False)
                        member.photograph.close()
                    except Exception:
                        messages.error(request, "The selected member's profile photograph could not be read. Choose a file or capture a photograph instead.")
                        return render(request, "portal/manage_executives.html", {"form":form, "editing":bool(instance), "executives":Executive.objects.order_by("display_order","name"), "members":Member.objects.filter(status="ACTIVE").order_by("full_name")})
                elif not (instance and instance.photograph):
                    messages.error(request, "This member has no profile photograph. Choose a file or capture a photograph.")
                    return render(request, "portal/manage_executives.html", {"form":form, "editing":bool(instance), "executives":Executive.objects.order_by("display_order","name"), "members":Member.objects.filter(status="ACTIVE").order_by("full_name")})
            elif source in ("FILE", "CAMERA") and uploaded:
                obj.photograph = uploaded
            elif source in ("FILE", "CAMERA") and not uploaded and not (instance and instance.photograph):
                form.add_error("photograph", "Select a photograph or capture one with the camera.")
                return render(request, "portal/manage_executives.html", {"form":form, "editing":bool(instance), "executives":Executive.objects.order_by("display_order","name"), "members":Member.objects.filter(status="ACTIVE").order_by("full_name")})
            obj.save()
            # Ensure the PRO system role exists and is attached to the appointed PRO account.
            if obj.position.strip().casefold() in {"pro", "public relations officer"} and member.user_id:
                from django.contrib.auth.models import Group
                pro_group, _ = Group.objects.get_or_create(name="PRO")
                member.user.groups.add(pro_group)
            AuditTrail.objects.create(actor=request.user, action="UPDATE" if instance else "CREATE",
                model_name="Executive", object_id=str(obj.pk), description=f"EXCO profile saved: {obj.name} – {obj.position}")
            messages.success(request, "Serving EXCO profile saved using the selected registered member's details.")
            return redirect("manage_executives")
    else:
        form = ExecutiveForm(instance=instance)
    return render(request, "portal/manage_executives.html", {
        "form":form, "editing":bool(instance), "executives":Executive.objects.order_by("display_order","name"),
        "members":Member.objects.filter(status="ACTIVE").order_by("full_name")
    })

@login_required
@require_POST
def delete_executive(request, pk):
    if not _can_manage_executive_register(request.user): raise PermissionDenied
    obj = get_object_or_404(Executive, pk=pk)
    AuditTrail.objects.create(actor=request.user, action="DELETE", model_name="Executive",
        object_id=str(obj.pk), description=f"Deleted EXCO profile: {obj.name} – {obj.position}")
    obj.delete()
    messages.success(request, "EXCO profile deleted.")
    return redirect("manage_executives")

@login_required
def manage_past_leadership(request, pk=None):
    if not _can_manage_executive_register(request.user):
        raise PermissionDenied("Only Admin, Chairman or Secretary may register past executives.")
    instance = get_object_or_404(PastExecutive, pk=pk) if pk else None
    if request.method == "POST":
        form = PastLeadershipForm(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            obj = form.save()
            AuditTrail.objects.create(actor=request.user, action="UPDATE" if instance else "CREATE",
                model_name="PastExecutive", object_id=str(obj.pk), description=f"Past leadership saved: {obj.name} – {obj.position}")
            messages.success(request, "Past leadership record saved.")
            return redirect("manage_past_leadership")
    else:
        initial = {}
        requested_position = request.GET.get("position", "").upper()
        if not instance and requested_position in {"CHAIRMAN", "VICE_CHAIRMAN", "SECRETARY"}:
            initial["position"] = requested_position
        form = PastLeadershipForm(instance=instance, initial=initial)
    past_groups = [
        ("Past Chairmen", PastExecutive.objects.filter(position="CHAIRMAN").select_related()),
        ("Past Vice Chairmen", PastExecutive.objects.filter(position="VICE_CHAIRMAN").select_related()),
        ("Past Secretaries", PastExecutive.objects.filter(position="SECRETARY").select_related()),
    ]
    return render(request, "portal/manage_past_leadership.html", {
        "form": form,
        "editing": bool(instance),
        "past_groups": past_groups,
        "registered_member_count": Member.objects.filter(status="ACTIVE").count(),
    })

@login_required
@require_POST
def delete_past_leadership(request, pk):
    if not _can_manage_executive_register(request.user): raise PermissionDenied
    obj = get_object_or_404(PastExecutive, pk=pk)
    AuditTrail.objects.create(actor=request.user, action="DELETE", model_name="PastExecutive",
        object_id=str(obj.pk), description=f"Deleted past leadership: {obj.name} – {obj.position}")
    obj.delete()
    messages.success(request, "Past leadership record deleted.")
    return redirect("manage_past_leadership")

@login_required
def edit_site_content(request):
    if not _content_manager_required(request.user): raise PermissionDenied
    config = SiteSettings.objects.first()
    if not config:
        config = SiteSettings.objects.create()
    if request.method == "POST":
        form = SiteSettingsForm(request.POST, request.FILES, instance=config)
        if form.is_valid():
            obj = form.save()
            AuditTrail.objects.create(actor=request.user, action="UPDATE", model_name="SiteSettings",
                object_id=str(obj.pk), description="Updated branch About information, branding and social links.")
            messages.success(request, "Website information and social media links updated.")
            return redirect("content_manager")
    else:
        form = SiteSettingsForm(instance=config)
    return render(request, "portal/edit_site_content.html", {"form":form})


def _ensure_member_access_schema():
    """Add the member access profile column to older installations safely."""
    from django.db import connection
    table = Member._meta.db_table
    with connection.cursor() as cursor:
        tables = set(connection.introspection.table_names(cursor))
    if table not in tables:
        return
    with connection.cursor() as cursor:
        columns = {c.name for c in connection.introspection.get_table_description(cursor, table)}
    field = Member._meta.get_field("access_modules")
    if field.column not in columns:
        with connection.schema_editor() as editor:
            editor.add_field(Member, field)


def _assign_membership_numbers():
    """Backfill every legacy member in original registration order."""
    with transaction.atomic():
        members = list(Member.objects.select_for_update().order_by("joined_at", "pk"))
        if all(person.membership_no == f"UBAAKW{index:03d}" for index, person in enumerate(members, start=1)):
            return
        # A temporary unique pass avoids collisions when legacy numbers are out of order.
        for person in members:
            Member.objects.filter(pk=person.pk).update(membership_no=f"LEGACY-TMP-{person.pk}")
        for index, person in enumerate(members, start=1):
            Member.objects.filter(pk=person.pk).update(membership_no=f"UBAAKW{index:03d}")


def _next_membership_number():
    """Assign the next number after first backfilling legacy registrations."""
    _assign_membership_numbers()
    return f"UBAAKW{Member.objects.count() + 1:03d}"

def member_register(request):
    from .nigeria_locations import STATE_LGAS
    if request.method == "POST":
        _ensure_member_access_schema()
        form = MemberRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            member = form.save(commit=False)
            member.status = "PENDING"
            member.secretary_approved = False
            member.chairman_approved = False
            with transaction.atomic():
                _assign_membership_numbers()
                member.membership_no = f"UBAAKW{Member.objects.count() + 1:03d}"
                member.save()
            AuditTrail.objects.create(actor=request.user if request.user.is_authenticated else None,
                action="MEMBERSHIP_APPLICATION", model_name="Member", object_id=str(member.pk),
                description=f"New membership application received from {member.full_name}.")
            messages.success(request, "Your application has been received. It will become active after approval by the Chairman and Secretary, or by an authorised Admin/Superuser acting on their behalf.")
            return redirect("home")
    else:
        form = MemberRegistrationForm()
    return render(request, "portal/member_register.html", {
        "form": form, "state_lgas": STATE_LGAS,
    })

@login_required
@require_POST
def approve_member_registration(request, pk):
    """Approve a pending application safely; repeated submissions are harmless."""
    if not _is_membership_approver(request.user):
        raise PermissionDenied("Only the Admin, Superuser, Chairman or Secretary may approve membership applications.")

    with transaction.atomic():
        member = get_object_or_404(Member.objects.select_for_update(), pk=pk)
        if member.status == "ACTIVE":
            messages.info(request, f"{member.full_name}'s application has already been approved.")
            return redirect("dashboard")
        if member.status != "PENDING":
            messages.warning(request, f"{member.full_name}'s application is no longer pending (current status: {member.get_status_display()}).")
            return redirect("dashboard")

        now = timezone.now()
        # One authorised officer is sufficient under the branch's current approval rule.
        member.chairman_approved = True
        member.chairman_approved_by = request.user
        member.chairman_approved_at = now
        member.secretary_approved = True
        member.secretary_approved_by = request.user
        member.secretary_approved_at = now
        member.status = "ACTIVE"
        member.save(update_fields=[
            "chairman_approved", "chairman_approved_by", "chairman_approved_at",
            "secretary_approved", "secretary_approved_by", "secretary_approved_at", "status"
        ])
        AuditTrail.objects.create(
            actor=request.user, action="MEMBERSHIP_APPROVED", model_name="Member",
            object_id=str(member.pk),
            description=f"{member.full_name} approved and activated by authorised officer {request.user.username}; one-officer approval rule applied."
        )
    messages.success(request, f"Membership for {member.full_name} has been approved and activated.")
    return redirect("dashboard")


@login_required
@require_POST
def delete_user_account(request, user_id):
    """Allow Admin/Superuser to remove ordinary accounts, with critical-account safeguards."""
    from django.contrib.auth.models import User
    if not _is_system_admin(request.user):
        raise PermissionDenied("Only Admin or Superuser can delete user accounts.")
    target = get_object_or_404(User, pk=user_id)
    if target.pk == request.user.pk:
        messages.error(request, "You cannot delete the account currently in use.")
        return redirect("manage_user_permissions")
    if target.is_superuser:
        messages.error(request, "Superuser accounts are protected from deletion through this screen.")
        return redirect("manage_user_permissions")
    username = target.username
    AuditTrail.objects.create(
        actor=request.user, action="DELETE_USER_ACCOUNT", model_name="User",
        object_id=str(target.pk), description=f"Admin {request.user.username} deleted user account {username}."
    )
    target.delete()
    messages.success(request, f"User account '{username}' has been deleted. Any linked member record has been retained without its login account.")
    return redirect("manage_user_permissions")


def _member_full_name_expression():
    """Return a portable DB expression that normalises portal_member.full_name.

    Name lookup deliberately uses only the authoritative full_name column; it
    does not assemble or search surname/first_name/other_name independently.
    """
    expression = Trim("full_name")
    # Collapse repeated spaces in legacy full_name values (including runs of
    # several spaces) while remaining compatible with MariaDB and SQLite.
    for _ in range(5):
        expression = Replace(expression, Value("  "), Value(" "))
    return Lower(expression, output_field=CharField())


def _normalise_member_name(value):
    """Normalise whitespace in a supplied member name."""
    return " ".join((value or "").strip().split())


def _member_name_tokens(value):
    """Return order-independent name tokens from a full_name string."""
    return tuple(sorted(token.casefold() for token in _normalise_member_name(value).split()))


def _member_names_match(left, right):
    """Treat the same full-name components as a match regardless of order."""
    left_tokens = _member_name_tokens(left)
    right_tokens = _member_name_tokens(right)
    return bool(left_tokens) and left_tokens == right_tokens


def _normalise_member_phone(value):
    """Compare Nigerian phone numbers independent of spaces and punctuation."""
    digits = "".join(ch for ch in (value or "") if ch.isdigit())
    # Treat the common local and international forms as equivalent:
    # 080... and 23480... both become 23480...
    if digits.startswith("0") and len(digits) == 11:
        return "234" + digits[1:]
    if digits.startswith("234") and len(digits) == 13:
        return digits
    return digits


def _backfill_missing_member_full_names():
    """Populate blank portal_member.full_name values before name searches.

    Legacy/imported membership rows may have structured name fields populated
    while full_name is blank. This safely fills only blank full_name values and
    leaves any existing full_name value untouched.
    """
    missing_names = Member.objects.filter(
        Q(full_name__isnull=True) | Q(full_name__exact="")
    ).only("pk", "first_name", "other_name", "surname")
    for member in missing_names.iterator():
        canonical_parts = [
            (member.first_name or "").strip(),
            (member.other_name or "").strip(),
            (member.surname or "").strip(),
        ]
        canonical_name = " ".join(part for part in canonical_parts if part)
        if canonical_name:
            Member.objects.filter(pk=member.pk).update(full_name=canonical_name)


def members(request):
    _backfill_missing_member_full_names()
    qs = Member.objects.filter(status="ACTIVE", directory_visible=True)
    q = _normalise_member_name(request.GET.get("q", ""))
    year = request.GET.get("graduation_year", "").strip()
    letter = request.GET.get("letter", "").strip().upper()
    if q:
        # Name matching uses portal_member.full_name only and is insensitive
        # to the order in which the member's name components are entered.
        submitted_tokens = _member_name_tokens(q)
        name_matches = []
        if submitted_tokens:
            name_matches = [
                member.pk for member in qs.only("id", "full_name")
                if _member_name_tokens(member.full_name) == submitted_tokens
            ]
        search_filter = Q(pk__in=name_matches) | Q(membership_no__icontains=q)
        if q.isdigit():
            search_filter |= Q(graduation_year=int(q))
        qs = qs.filter(search_filter)
    if year.isdigit(): qs = qs.filter(graduation_year=int(year))
    if len(letter) == 1 and letter.isalpha(): qs = qs.filter(full_name__istartswith=letter)
    years = Member.objects.filter(status="ACTIVE", directory_visible=True, graduation_year__isnull=False).values_list("graduation_year", flat=True).distinct().order_by("-graduation_year")
    return render(request, "portal/members.html", {"members":qs.order_by("full_name"), "graduation_years":years, "alphabet":"ABCDEFGHIJKLMNOPQRSTUVWXYZ", "selected_letter":letter, "selected_year":year, "search_query":q})

def member_detail(request, pk):
    member = get_object_or_404(Member, pk=pk, status="ACTIVE", directory_visible=True)
    birthday = member.date_of_birth.strftime("%d %B") if member.birthday_reminder_visible and member.date_of_birth else None
    is_owner = request.user.is_authenticated and member.user_id == request.user.id
    pending = None
    if is_owner:
        _ensure_profile_change_schema()
        pending = MemberProfileChangeRequest.objects.filter(member=member, status="PENDING").first()
    return render(request, "portal/member_detail.html", {"member":member, "birthday_day_month":birthday, "is_owner":is_owner, "pending_profile_change":pending})


@login_required
def my_member_profile(request):
    """Read-only view of the complete registration record linked to the current login."""
    member = get_object_or_404(Member, user=request.user)
    return render(request, "portal/my_member_profile.html", {"member": member})


@login_required
def member_profile_edit(request):
    """Safely update the existing member row linked to this login."""
    import logging
    from django.db import transaction, DatabaseError
    from django.core.exceptions import ValidationError
    from .forms import MemberRegistrationForm

    logger = logging.getLogger(__name__)
    member = get_object_or_404(Member, user=request.user)
    if request.method == "POST":
        form = MemberRegistrationForm(request.POST, request.FILES, instance=member)
        if form.is_valid():
            old_photo_name = member.photograph.name if member.photograph else ""
            try:
                with transaction.atomic():
                    updated = form.save(commit=False)
                    # Identity, approval state and account linkage are never editable here.
                    updated.user = request.user
                    updated.membership_no = member.membership_no
                    updated.status = member.status
                    updated.secretary_approved = member.secretary_approved
                    updated.chairman_approved = member.chairman_approved
                    updated.save()
                    form.save_m2m()

                new_photo_name = updated.photograph.name if updated.photograph else ""
                # Delete the old image only after the database transaction commits.
                if old_photo_name and old_photo_name != new_photo_name:
                    storage = member.photograph.storage
                    transaction.on_commit(lambda: storage.delete(old_photo_name))

                try:
                    _audit_event(
                        request.user, "MEMBER_PROFILE_UPDATED", "Member", member.pk,
                        "Member updated their existing registration details and/or passport photograph."
                    )
                except Exception:
                    # Audit failure must not turn a successfully saved profile into a 500.
                    logger.exception("Member profile saved, but audit event could not be recorded.")

                messages.success(request, "Your existing membership profile has been updated successfully.")
                return redirect("dashboard")
            except Exception:
                logger.exception("Member profile update failed for member_id=%s", member.pk)
                messages.error(
                    request,
                    "Your profile could not be saved. Please check the photograph file and try again. "
                    "If the problem continues, contact the administrator."
                )
        else:
            messages.error(request, "Please correct the highlighted fields and try again.")
    else:
        form = MemberRegistrationForm(instance=member)
    return render(request, "portal/member_profile_edit.html", {"form": form, "member": member})

@login_required
def member_profile_change_requests(request):
    if not (_content_manager_required(request.user) or request.user.is_superuser): raise PermissionDenied("Only Admin or Superuser may review profile changes.")
    _ensure_profile_change_schema()
    pending = MemberProfileChangeRequest.objects.filter(status="PENDING").select_related("member")
    return render(request, "portal/member_profile_change_requests.html", {"pending_changes":pending})

@login_required
@require_POST
def review_member_profile_change(request, pk):
    if not (_content_manager_required(request.user) or request.user.is_superuser): raise PermissionDenied("Only Admin or Superuser may review profile changes.")
    _ensure_profile_change_schema()
    with transaction.atomic():
        change = get_object_or_404(MemberProfileChangeRequest.objects.select_for_update(), pk=pk, status="PENDING")
        decision = request.POST.get("decision")
        if decision not in ("APPROVED", "REJECTED"):
            messages.error(request, "Invalid review decision.")
            return redirect("member_profile_change_requests")
        if decision == "APPROVED":
            member = Member.objects.select_for_update().get(pk=change.member_id)
            member.phone, member.email, member.address = change.proposed_phone, change.proposed_email, change.proposed_address
            member.birthday_reminder_visible = change.proposed_birthday_reminder_visible
            if change.proposed_photograph: member.photograph = change.proposed_photograph
            member.save()
        change.status, change.reviewed_by, change.reviewed_at = decision, request.user, timezone.now()
        change.review_note = request.POST.get("review_note", "").strip()
        change.save()
        _audit_event(request.user, "PROFILE_CHANGE_" + decision, "MemberProfileChangeRequest", change.pk, f"{decision.title()} profile update for {change.member.full_name}.")
    messages.success(request, "Profile update " + decision.lower() + ".")
    return redirect("member_profile_change_requests")

def gallery(request):
    return render(request, "portal/gallery.html", {"items":MediaItem.objects.filter(published=True).order_by("-uploaded_at")})

def downloads(request):
    items=DownloadItem.objects.filter(published=True)
    if request.user.is_authenticated and ThriftCommitteeMember.objects.filter(user=request.user,active=True).exists():
        items=items.filter(thrift_report=False)
    return render(request, "portal/downloads.html", {"items":items.order_by("-uploaded_at"), "minutes":MeetingMinutes.objects.filter(published=True).select_related("meeting").order_by("-meeting_date")})

def announcements(request):
    return render(request, "portal/announcements.html", {"items":Announcement.objects.filter(published=True, publish_from__lte=timezone.now())})

def diary(request):
    return render(request, "portal/diary.html", {"items":DiaryEntry.objects.filter(published=True, visible_to_members=True).order_by("event_date")})



@login_required
def create_staff_account(request):
    from django.contrib.auth.models import User, Group
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError
    if not (request.user.is_superuser or
            (request.user.is_staff and request.user.groups.filter(name="Admin").exists())):
        raise PermissionDenied
    members = Member.objects.select_related("user").order_by("full_name")
    if request.method == "POST":
        member = get_object_or_404(Member, pk=request.POST.get("member_id"))
        username=request.POST.get("username","").strip()
        email=request.POST.get("email","").strip()
        password=request.POST.get("password1","")
        confirm=request.POST.get("password2","")
        account_type=request.POST.get("account_type","ADMIN")
        errors=[]
        existing_user = member.user
        if existing_user:
            # Reuse the member's sole login; never create a parallel staff/member account.
            user = existing_user
        else:
            user = None
            if not username or User.objects.filter(username__iexact=username).exists(): errors.append("Enter a unique username.")
            if not password: errors.append("Enter a password for this account.")
            if password != confirm: errors.append("Passwords do not match.")
            if password:
                try: validate_password(password)
                except ValidationError as exc: errors.extend(exc.messages)
        if account_type not in ("ADMIN", "SUPERUSER"): errors.append("Select a valid account type.")
        if account_type == "SUPERUSER" and not request.user.is_superuser: errors.append("Only an existing superuser can create another superuser.")
        if errors:
            for error in errors: messages.error(request,error)
        else:
            with transaction.atomic():
                if user is None:
                    user=User.objects.create_user(username=username,email=email,password=password,is_staff=True,
                        is_superuser=(account_type=="SUPERUSER"))
                    member.user=user
                    member.save(update_fields=["user"])
                else:
                    user.is_staff = True
                    if account_type == "SUPERUSER": user.is_superuser = True
                    user.email = email or user.email
                    user.save(update_fields=["is_staff","is_superuser","email"])
                if account_type=="ADMIN":
                    group=Group.objects.filter(name="Admin").first()
                    if group: user.groups.add(group)
                AuditTrail.objects.create(actor=request.user,action="CREATE_OR_ASSIGN_STAFF_ACCOUNT",model_name="User",
                    object_id=str(user.pk),description=f"Assigned {account_type} access to {member.full_name} using account {user.username}.")
            messages.success(request,f"{account_type.title()} access assigned to {member.full_name} using the member's existing account." if existing_user else f"{account_type.title()} account created and linked to {member.full_name}.")
            return redirect("content_manager")
    return render(request,"portal/create_staff_account.html",{"members":members})


@login_required
def manage_user_permissions(request):
    """Create member logins or edit any account's groups and direct permissions."""
    from django.contrib.auth.models import User, Group, Permission
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError
    import re

    actor_groups = _normalised_group_names(request.user)
    if not (_is_system_admin(request.user) or "chairman" in actor_groups):
        raise PermissionDenied("Only Admin, Chairman or Superuser can manage account permissions.")

    groups = Group.objects.all().order_by("name")
    permissions = Permission.objects.select_related("content_type").order_by(
        "content_type__app_label", "content_type__model", "codename"
    )
    members = list(Member.objects.select_related("user").order_by("full_name"))
    users = list(User.objects.prefetch_related("groups", "user_permissions").order_by("username"))
    # Repair legacy escaped/newline artefacts already stored in surnames and login names.
    for person in members:
        changed = []
        for attr in ("first_name", "other_name", "surname"):
            value = getattr(person, attr, "") or ""
            cleaned = re.sub(r"\s+", " ", value.replace("\\n", " ").replace("\\r", " ").replace("\n", " ").replace("\r", " ")).strip()
            if cleaned != value:
                setattr(person, attr, cleaned)
                changed.append(attr)
        if changed:
            person.save(update_fields=changed)
    for account in users:
        first = re.sub(r"\s+", " ", (account.first_name or "").replace("\\n", " ").replace("\\r", " ").replace("\n", " ").replace("\r", " ")).strip()
        last = re.sub(r"\s+", " ", (account.last_name or "").replace("\\n", " ").replace("\\r", " ").replace("\n", " ").replace("\r", " ")).strip()
        if first != account.first_name or last != account.last_name:
            account.first_name, account.last_name = first, last
            account.save(update_fields=["first_name", "last_name"])
    exclusive_roles = {"chairman", "secretary", "treasurer", "financialsecretary"}

    def role_key(value):
        return re.sub(r"[^a-z]", "", (value or "").casefold())

    def selected_role_conflicts(target, group_ids):
        chosen_groups = list(Group.objects.filter(pk__in=group_ids))
        protected_groups = [g for g in chosen_groups if role_key(g.name) in exclusive_roles]
        conflict_map = {}
        for group in protected_groups:
            for old_user in User.objects.filter(groups=group).exclude(pk=target.pk if target else None).distinct():
                conflict_map[old_user.pk] = old_user
        return list(conflict_map.values()), protected_groups

    def finish_save(payload, confirmed=False):
        member = get_object_or_404(Member, pk=payload["member_id"]) if payload.get("member_id") else None
        target = User.objects.filter(pk=payload.get("target_user_id")).first() if payload.get("target_user_id") else None
        if target is None and member is not None:
            target = member.user
        if target is None:
            if member is None:
                raise ValueError("Every new account must be associated with a registered member.")
            username = payload.get("username", "").strip()
            if not username or User.objects.filter(username__iexact=username).exists():
                raise ValueError("Enter a unique username for the new account.")
            password = payload.get("password1", "")
            if not password or password != payload.get("password2", ""):
                raise ValueError("Enter matching passwords for the new account.")
            try:
                validate_password(password)
            except ValidationError as exc:
                raise ValueError(" ".join(exc.messages))
        elif member is None and not payload.get("target_user_id"):
            raise ValueError("Select a registered member or an existing account.")

        group_ids = payload.get("group_ids", [])
        conflicts, chosen_protected = selected_role_conflicts(target, group_ids)
        if conflicts and not confirmed:
            request.session["pending_account_permission_change"] = payload
            request.session["pending_account_permission_conflicts"] = [u.pk for u in conflicts]
            return None, conflicts

        with transaction.atomic():
            if target is None:
                target = User.objects.create_user(
                    username=payload["username"].strip(),
                    email=payload.get("email", "").strip(),
                    password=payload["password1"],
                    is_staff=payload.get("is_staff") == "1",
                    first_name=member.first_name if member else "",
                    last_name=member.surname if member else "",
                )
            else:
                if payload.get("email"):
                    target.email = payload["email"].strip()
                target.is_staff = payload.get("is_staff") == "1" or target.is_staff
                target.save(update_fields=["email", "is_staff"])

            # On confirmed replacement, preserve the outgoing officer's complete
            # role and direct-permission set on the incoming account. The old
            # account remains available but loses the transferred privileges.
            transferred_groups, transferred_perms = set(), set()
            if confirmed:
                for old_user in conflicts:
                    transferred_groups.update(old_user.groups.values_list("pk", flat=True))
                    transferred_perms.update(old_user.user_permissions.values_list("pk", flat=True))
                if transferred_groups:
                    target.groups.add(*Group.objects.filter(pk__in=transferred_groups))
                if transferred_perms:
                    target.user_permissions.add(*Permission.objects.filter(pk__in=transferred_perms))
                for old_user in conflicts:
                    old_user.groups.clear()
                    old_user.user_permissions.clear()

            # The account editor is authoritative: selected roles and permissions
            # are applied as the final requested set, plus transferred privileges.
            final_group_ids = set(int(x) for x in group_ids)
            final_perm_ids = set(int(x) for x in payload.get("permission_ids", []))
            if confirmed:
                final_group_ids.update(transferred_groups)
                final_perm_ids.update(transferred_perms)
            target.groups.set(Group.objects.filter(pk__in=final_group_ids))
            target.user_permissions.set(Permission.objects.filter(pk__in=final_perm_ids))

            if member and member.user_id != target.pk:
                # Never silently replace an already-linked member login.
                if member.user_id:
                    raise ValueError(f"{member.full_name} is already linked to another login. Select that existing account instead.")
                other_member = Member.objects.filter(user=target).exclude(pk=member.pk).first()
                if other_member:
                    raise ValueError(f"This account is already linked to {other_member.full_name}.")
                member.user = target
                member.save(update_fields=["user"])

            role_names = ", ".join(target.groups.values_list("name", flat=True))
            AuditTrail.objects.create(
                actor=request.user, action="CREATE_OR_UPDATE_USER_WITH_PERMISSIONS",
                model_name="User", object_id=str(target.pk),
                description=f"Saved permissions for {target.username}; groups={role_names}; replaced_accounts={','.join(str(x.pk) for x in conflicts) if confirmed else 'none'}.",
            )
        return target, []

    if request.method == "POST":
        if request.POST.get("confirm_role_replacement") == "1":
            payload = request.session.pop("pending_account_permission_change", None)
            conflict_ids = request.session.pop("pending_account_permission_conflicts", [])
            if not payload:
                messages.error(request, "The replacement request expired. Please select the account and submit again.")
                return redirect("manage_user_permissions")
            conflicts = list(User.objects.filter(pk__in=conflict_ids))
            try:
                target, _ = finish_save(payload, confirmed=True)
            except ValueError as exc:
                messages.error(request, str(exc))
                return redirect("manage_user_permissions")
            messages.success(request, f"Role replacement completed. {target.username} now holds the selected role(s) and the former account's roles and direct permissions. The former account remains but has had those permissions removed.")
            return redirect("manage_user_permissions")

        payload = {
            "member_id": request.POST.get("member_id", "").strip(),
            "target_user_id": request.POST.get("target_user_id", "").strip(),
            "username": request.POST.get("username", "").strip(),
            "email": request.POST.get("email", "").strip(),
            "password1": request.POST.get("password1", ""),
            "password2": request.POST.get("password2", ""),
            "is_staff": "1" if request.POST.get("is_staff") == "on" else "0",
            "group_ids": request.POST.getlist("groups"),
            "permission_ids": request.POST.getlist("permissions"),
        }
        try:
            target, conflicts = finish_save(payload)
            if conflicts:
                return render(request, "portal/confirm_role_replacement.html", {
                    "target_label": payload["username"] or (target.username if target else "new account"),
                    "conflicting_accounts": conflicts,
                    "protected_roles": [g.name for g in Group.objects.filter(pk__in=payload["group_ids"]) if role_key(g.name) in exclusive_roles],
                })
            messages.success(request, "Account and permissions saved. Existing member logins are reused.")
            return redirect("manage_user_permissions")
        except ValueError as exc:
            messages.error(request, str(exc))

    selected_user = User.objects.filter(pk=request.GET.get("account_id")).first() if request.GET.get("account_id") else None
    return render(request, "portal/manage_user_permissions.html", {
        "groups": groups, "permissions": permissions, "users": users, "members": members,
        "selected_user": selected_user,
        "can_delete_accounts": _is_system_admin(request.user),
    })

def create_member_account(request):
    """Create a normal portal login for an active member after identity matching."""
    import hashlib
    import re
    from django.contrib.auth.models import User
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError
    from django.contrib.auth import login
    from django.core.cache import cache

    if request.method == "POST":
        # Rate-limit failed identity checks to slow automated guessing.
        remote_ip = request.META.get("REMOTE_ADDR", "unknown")
        member_id = request.POST.get("member_id", "").strip()
        selected_member = Member.objects.filter(pk=member_id, status="ACTIVE", user__isnull=True).first() if member_id.isdigit() else None
        member_name = _normalise_member_name(selected_member.full_name if selected_member else "")
        phone = request.POST.get("phone", "").strip()
        # Include the submitted identity in the key so a shared hosting proxy
        # does not cause one visitor to throttle every other visitor.
        fingerprint = "|".join((remote_ip, member_name.casefold(), _normalise_member_phone(phone)))
        throttle_key = "member-signup:" + hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
        attempts = cache.get(throttle_key, 0)
        if attempts >= 8:
            messages.error(request, "Too many unsuccessful attempts. Please try again in 15 minutes.")
            return render(request, "portal/create_member_account.html", {
                "eligible_members": Member.objects.filter(status="ACTIVE", user__isnull=True).order_by("full_name")
            }, status=429)

        _ensure_member_access_schema()

        username = request.POST.get("username", "").strip()
        password1 = request.POST.get("password1", "")
        password2 = request.POST.get("password2", "")

        valid_phone = bool(re.fullmatch(r"(?:0\d{10}|234\d{10})", _normalise_member_phone(phone)))
        valid_name = bool(selected_member and member_name and len(member_name) <= 180 and len(member_name.split()) >= 2)
        valid_username = bool(re.fullmatch(r"[A-Za-z0-9._@+-]{3,150}", username))
        errors = []
        if not valid_name or not valid_phone:
            errors.append("The membership details could not be verified. Check your registered full name and phone number.")
        if not valid_username or User.objects.filter(username__iexact=username).exists():
            errors.append("Choose a valid, unused username (3–150 letters, numbers or . _ @ + - characters).")
        if not password1:
            errors.append("Enter a password for your member login.")
        if password1 != password2:
            errors.append("The passwords do not match.")
        if password1:
            try:
                validate_password(password1)
            except ValidationError as exc:
                errors.extend(exc.messages)

        member = None
        if not errors:
            submitted_phone = _normalise_member_phone(phone)
            if selected_member and _normalise_member_phone(selected_member.phone) == submitted_phone:
                member = selected_member
            if not member:
                errors.append("The membership details could not be verified. Select your registered name and enter the phone number on that membership record.")

        if errors:
            cache.set(throttle_key, attempts + 1, 15 * 60)
            for error in errors:
                messages.error(request, error)
        else:
            try:
                with transaction.atomic():
                    # Lock and re-check to prevent duplicate accounts for one member.
                    locked_member = Member.objects.select_for_update().filter(
                        pk=member.pk, status="ACTIVE", user__isnull=True
                    ).first()
                    if not locked_member:
                        raise ValueError("This membership is already linked to an account.")
                    if User.objects.filter(username__iexact=username).exists():
                        raise ValueError("That username is already in use.")
                    user = User.objects.create_user(
                        username=username,
                        password=password1,
                        email=locked_member.email or "",
                        first_name=locked_member.first_name,
                        last_name=locked_member.surname,
                    )
                    locked_member.user = user
                    locked_member.save(update_fields=["user"])
                    # Only apply module permissions explicitly assigned by an administrator.
                    try:
                        import json
                        from django.contrib.auth.models import Permission
                        module_codes = json.loads(locked_member.access_modules or "[]")
                        if not isinstance(module_codes, list):
                            module_codes = []
                        if "finance" in module_codes:
                            user.user_permissions.add(*Permission.objects.filter(
                                codename__in=["view_payment", "view_financialassessment"]
                            ))
                        if "thrift" in module_codes:
                            user.user_permissions.add(*Permission.objects.filter(
                                codename__in=["view_thriftmember", "view_thriftpayment"]
                            ))
                    except (ValueError, TypeError):
                        # Malformed legacy permission data grants no permissions.
                        pass
                    AuditTrail.objects.create(
                        actor=None, action="ACCOUNT_CREATED", model_name="Member",
                        object_id=str(locked_member.pk),
                        description="A member self-service portal account was created.",
                    )
                cache.delete(throttle_key)
                login(request, user)
                messages.success(request, "Your member login has been created.")
                return redirect("dashboard")
            except (ValueError, IntegrityError) as exc:
                cache.set(throttle_key, attempts + 1, 15 * 60)
                messages.error(request, str(exc) if isinstance(exc, ValueError) else "The account could not be created because the username or membership is already linked.")

    return render(request, "portal/create_member_account.html", {
        "eligible_members": Member.objects.filter(status="ACTIVE", user__isnull=True).order_by("full_name")
    })

@login_required
def assign_member_permissions(request):
    """Admin tool for storing module-level access before or after member sign-up."""
    import json
    if not _content_manager_required(request.user):
        raise PermissionDenied("Only Admin/Superuser can assign member permissions.")
    _ensure_member_access_schema()
    modules = [
        ("dashboard", "Member Dashboard"), ("finance", "Membership Dues, Special Levy and Finance"),
        ("thrift", "Thrift Management and Loans"), ("elections", "E-Voting"),
        ("welfare", "Welfare Requests"), ("profile", "Member Profile and Personal Records"),
    ]
    selected_member = None
    if request.method == "POST":
        member_id = request.POST.get("member_id")
        selected_member = get_object_or_404(Member, pk=member_id)
        selected = [x for x, _ in modules if x in request.POST.getlist("modules")]
        selected_member.access_modules = json.dumps(selected)
        selected_member.save(update_fields=["access_modules"])
        AuditTrail.objects.create(actor=request.user, action="ASSIGN_MEMBER_ACCESS", model_name="Member",
            object_id=str(selected_member.pk), description=f"Assigned module access: {', '.join(selected) or 'default only'}")
        messages.success(request, f"Access permissions saved for {selected_member.full_name}. They will apply to their linked login.")
    elif request.GET.get("member"):
        selected_member = get_object_or_404(Member, pk=request.GET.get("member"))
    current = json.loads(selected_member.access_modules or "[]") if selected_member else []
    return render(request, "portal/assign_member_permissions.html", {
        "members": Member.objects.order_by("full_name"), "selected_member": selected_member,
        "modules": modules, "current_modules": current,
    })

@login_required
def dashboard(request):
    _ensure_thrift_finance_schema()
    member = Member.objects.filter(user=request.user).first()
    thrift_qs=ThriftMember.objects.filter(portal_user=request.user)
    if member: thrift_qs=ThriftMember.objects.filter(Q(association_member=member)|Q(portal_user=request.user))
    thrift_member=thrift_qs.first()
    # Personal dues figures are strictly scoped to the authenticated member.
    # SUCCESS and MANUAL are the only completed association payment statuses.
    financial_year = timezone.localdate().year
    year_start = timezone.datetime(financial_year, 1, 1).date()
    next_year_start = timezone.datetime(financial_year + 1, 1, 1).date()
    personal_dues_paid = Decimal("0.00")
    personal_dues_opening = Decimal("0.00")
    personal_dues_outstanding = Decimal("0.00")
    if member:
        dues_assessments = FinancialAssessment.objects.filter(member=member, assessment_type="DUES")
        for assessment in dues_assessments:
            paid_for_assessment = Payment.objects.filter(
                member=member, assessment=assessment, status__in=["SUCCESS", "MANUAL"]
            ).aggregate(v=Sum("amount"))["v"] or Decimal("0.00")
            unpaid = max(Decimal("0.00"), (assessment.amount or Decimal("0.00")) - paid_for_assessment)
            if assessment.created_at.date() < year_start:
                personal_dues_opening += unpaid
            elif year_start <= assessment.created_at.date() < next_year_start:
                personal_dues_outstanding += unpaid
        personal_dues_paid = Payment.objects.filter(
            member=member, assessment__assessment_type="DUES", status__in=["SUCCESS", "MANUAL"]
        ).filter(
            Q(payment_date__gte=year_start, payment_date__lt=next_year_start) |
            Q(payment_date__isnull=True, created_at__date__gte=year_start, created_at__date__lt=next_year_start)
        ).aggregate(v=Sum("amount"))["v"] or Decimal("0.00")
    personal_thrift_total = Decimal("0.00")
    if thrift_member:
        personal_thrift_total = ThriftPayment.objects.filter(
            member=thrift_member, status="APPROVED"
        ).aggregate(v=Sum("amount"))["v"] or Decimal("0.00")
    is_member_admin = _content_manager_required(request.user) or request.user.is_superuser
    officer_groups = _normalised_group_names(request.user)
    officer_exco_roles = _executive_role_names(request.user)
    can_delegate_chairman = bool(
        _is_system_admin(request.user)
        or "chairman" in officer_groups
        or "chairman" in officer_exco_roles
    )
    can_delegate_secretary = bool(
        _is_system_admin(request.user)
        or "secretary" in officer_groups
        or "secretary" in officer_exco_roles
    )
    borrower_filter = Q(borrower_user=request.user)
    if thrift_member:
        borrower_filter |= Q(member=thrift_member)
    personal_active_loans = ThriftLoan.objects.filter(borrower_filter, status="ACTIVE").distinct().prefetch_related("repayments", "sureties")
    personal_surety_loans = ThriftLoan.objects.filter(sureties__member=member, status="ACTIVE").distinct().prefetch_related("repayments", "sureties") if member else ThriftLoan.objects.none()
    context = {
        "personal_active_loans": personal_active_loans,
        "personal_surety_loans": personal_surety_loans,
        "member": member,
        "is_member_admin": is_member_admin,
        "can_manage_executive_register": _can_manage_executive_register(request.user),
        "can_publish_announcements": _can_publish_announcements(request.user),
        "can_upload_minutes": _can_upload_minutes(request.user),
        # Active EXCO appointment is sufficient; no separate role assignment
        # is required for the existing Chairman or Secretary.
        "can_delegate_chairman": can_delegate_chairman,
        "can_delegate_secretary": can_delegate_secretary,
        "dashboard_executives": Executive.objects.filter(active=True).order_by("display_order", "name"),
        "can_review_membership": _is_membership_approver(request.user),
        "financial_year": financial_year,
        "personal_dues_paid": personal_dues_paid,
        "personal_dues_opening": personal_dues_opening,
        "personal_dues_outstanding": personal_dues_outstanding,
        "personal_thrift_total": personal_thrift_total,
        # Show each member only their own association payment submissions,
        # including bank transfers awaiting verification.
        "member_recent_payments": Payment.objects.filter(member=member).exclude(
            assessment__assessment_type="THRIFT"
        ).select_related("assessment", "contribution_activity").order_by("-created_at")[:8] if member else Payment.objects.none(),
        "registered_total": Member.objects.count(),
        "active_total": Member.objects.filter(status="ACTIVE").count(),
        "pending_members_total": Member.objects.filter(status="PENDING").count(),
        "pending_membership_applications": Member.objects.filter(status="PENDING").order_by("joined_at", "full_name") if _is_membership_approver(request.user) else Member.objects.none(),
        "graduation_stats": Member.objects.filter(status="ACTIVE").exclude(graduation_year__isnull=True).values("graduation_year").annotate(total=Count("id")).order_by("-graduation_year"),
        "department_stats": Member.objects.filter(status="ACTIVE").exclude(department="").values("department").annotate(total=Count("id")).order_by("department"),
        "thrift_member": thrift_member,
        "thrift_registration_notice": (thrift_member if thrift_member and (thrift_member.status == "PENDING" or thrift_member.amount_change_pending) else None),
        "pending_thrift_registrations": ThriftMember.objects.filter(Q(status="PENDING")|Q(amount_change_pending=True)).select_related("portal_user","association_member").order_by("created_at") if _thrift_committee(request.user) else ThriftMember.objects.none(),
        "can_review_thrift_registrations": _thrift_committee(request.user),
        "members_total": Member.objects.filter(status="ACTIVE").count() if is_member_admin else 0,
        "pending_total": Member.objects.filter(status="PENDING").count() if is_member_admin else 0,
        "dues_total": (Payment.objects.filter(status__in=["SUCCESS", "MANUAL"], assessment__assessment_type="DUES").aggregate(v=Sum("amount"))["v"] or Decimal("0.00")) if is_member_admin else Decimal("0.00"),
        "thrift_total": (ThriftPayment.objects.filter(status="APPROVED").aggregate(v=Sum("amount"))["v"] or Decimal("0.00")) if is_member_admin else Decimal("0.00"),
        "next_meeting": Meeting.objects.filter(completed=False, starts_at__gte=timezone.now()).first(),
        "recent_payments": Payment.objects.exclude(assessment__assessment_type="THRIFT").select_related("member").order_by("-created_at")[:8] if request.user.is_staff else [],
        "pending_association_payments": Payment.objects.filter(payment_method="BANK", status="REVIEW").exclude(assessment__assessment_type="THRIFT").select_related("member", "assessment").order_by("submitted_at", "created_at") if _main_payment_alert_recipient(request.user) else Payment.objects.none(),
    }
    return render(request, "portal/dashboard.html", context)

@login_required
def my_diary(request):
    member = get_object_or_404(Member, user=request.user)
    if request.method == "POST":
        form = MemberDiaryForm(request.POST)
        if form.is_valid():
            note = form.save(commit=False); note.member = member; note.save()
            messages.success(request, "Diary entry saved.")
            return redirect("my_diary")
    else: form = MemberDiaryForm()
    return render(request, "portal/my_diary.html", {"form":form,"notes":member.private_diary.all()})

@login_required
def upload_media(request):
    if not (request.user.is_superuser or
            (request.user.is_staff and request.user.groups.filter(name="Admin").exists())):
        return HttpResponseForbidden()
    if request.method == "POST":
        form = MediaUploadForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save(commit=False); item.uploaded_by = request.user; item.save()
            messages.success(request, "Media uploaded.")
            return redirect("gallery")
    else: form = MediaUploadForm()
    return render(request, "portal/upload_media.html", {"form":form})

def _next_dues_period_start(member):
    """Return the first month not already covered by a confirmed dues payment."""
    from datetime import date
    latest = Payment.objects.filter(member=member, status__in=["SUCCESS", "MANUAL"], coverage_end__isnull=False).filter(
        Q(assessment__assessment_type="DUES") | Q(contribution_activity__contribution_type="DUES")
    ).order_by("-coverage_end").first()
    current = timezone.localdate().replace(day=1)
    if latest and latest.coverage_end >= current:
        index = latest.coverage_end.year * 12 + latest.coverage_end.month
        year, month0 = divmod(index, 12)
        return date(year, month0 + 1, 1)
    return current

@login_required
def member_payment_options(request):
    """Member-facing payment hub. Gateway availability never blocks bank submissions."""
    _ensure_payment_schema()
    member = Member.objects.filter(user=request.user, status="ACTIVE").first()
    if not member:
        messages.error(request, "Your account is not linked to an active member profile.")
        return redirect("dashboard")
    _ensure_thrift_finance_schema()
    thrift_member = ThriftMember.objects.filter(
        Q(association_member=member) | Q(portal_user=request.user), status="ACTIVE"
    ).first()
    loans = ThriftLoan.objects.filter(member=thrift_member, status="ACTIVE") if thrift_member else ThriftLoan.objects.none()
    _ensure_collection_bank_schema()
    account_map = {"DUES": ("ASSOCIATION", "DUES"), "LEVY": ("ASSOCIATION", "LEVY"), "THRIFT": ("THRIFT", "THRIFT_CONTRIBUTION"), "LOAN": ("THRIFT", "LOAN_REPAYMENT")}
    payment_type = request.GET.get("type", "DUES").upper()
    if payment_type not in ("DUES", "LEVY", "THRIFT", "LOAN"):
        payment_type = "DUES"
    return render(request, "portal/member_payment_options.html", {
        "member": member, "thrift_member": thrift_member, "loans": loans,
        "payment_type": payment_type,
        "paystack_configured": bool(getattr(settings, "PAYSTACK_SECRET_KEY", "")),
        "collection_accounts": _visible_collection_accounts(*account_map[payment_type]),
    })


@login_required
def my_finances(request):
    _ensure_payment_schema()
    member = Member.objects.filter(user=request.user).first()
    if not member:
        if request.user.is_superuser or request.user.groups.filter(name="Admin").exists():
            return redirect("finance_reports")
        raise PermissionDenied("This account is not linked to an approved member profile.")
    _ensure_association_finance_schema()
    _ensure_thrift_finance_schema()
    assessments = member.assessments.exclude(assessment_type="THRIFT").order_by("-created_at")
    payments = member.payments.exclude(assessment__assessment_type="THRIFT").order_by("-created_at")
    activities = ContributionActivity.objects.filter(is_active=True).order_by("due_date", "-created_at")
    thrift_member = ThriftMember.objects.filter(Q(association_member=member)|Q(portal_user=request.user)).first()
    thrift_payments = ThriftPayment.objects.filter(member=thrift_member).order_by("-created_at") if thrift_member else ThriftPayment.objects.none()
    member_loans = ThriftLoan.objects.filter(member=thrift_member, status="ACTIVE") if thrift_member else ThriftLoan.objects.none()
    loan_repayments = ThriftLoanRepayment.objects.filter(Q(loan__member=thrift_member) | Q(recorded_by=request.user)).distinct().order_by("-created_at") if thrift_member else ThriftLoanRepayment.objects.filter(recorded_by=request.user).order_by("-created_at")
    return render(request, "portal/my_finances.html", {"member":member, "assessments":assessments, "payments":payments, "activities":activities,
        "thrift_payments":thrift_payments,"member_loans":member_loans,"loan_repayments":loan_repayments,"thrift_member":thrift_member})

@login_required
def start_payment(request, assessment_id):
    _ensure_payment_schema()
    assessment = get_object_or_404(FinancialAssessment, pk=assessment_id, member__user=request.user)
    if not settings.PAYSTACK_SECRET_KEY:
        messages.error(request, "Online payment is not configured. Please contact the Treasurer.")
        return redirect("dashboard")
    months = 1
    if assessment.assessment_type == "DUES":
        try: months = int(request.POST.get("months_covered", request.GET.get("months", "1")))
        except (TypeError, ValueError): months = 1
        if months < 1 or months > 60:
            messages.error(request, "Choose between 1 and 60 months of dues.")
            return redirect("my_finances")
    total_amount = (assessment.amount * months).quantize(Decimal("0.01"))
    from datetime import date
    start_month = _next_dues_period_start(assessment.member) if assessment.assessment_type == "DUES" else timezone.localdate().replace(day=1)
    end_month_index = start_month.year * 12 + start_month.month - 1 + months - 1
    end_year, end_month0 = divmod(end_month_index, 12)
    end_month = end_month0 + 1
    from calendar import monthrange
    coverage_end = date(end_year, end_month, monthrange(end_year, end_month)[1])
    ref = "KWL-" + uuid.uuid4().hex[:18].upper()
    payment = Payment.objects.create(member=assessment.member, assessment=assessment, reference=ref, amount=total_amount, payer_name=assessment.member.full_name, payment_date=timezone.localdate(), months_covered=months, coverage_start=start_month if assessment.assessment_type == "DUES" else None, coverage_end=coverage_end if assessment.assessment_type == "DUES" else None)
    payload = {"email":assessment.member.email,"amount":int(total_amount*100),"reference":ref,
               "callback_url":settings.PAYSTACK_CALLBACK_URL or request.build_absolute_uri("/payments/verify/")}
    response = requests.post("https://api.paystack.co/transaction/initialize", json=payload,
        headers={"Authorization":f"Bearer {settings.PAYSTACK_SECRET_KEY}"}, timeout=30)
    data = response.json()
    if response.ok and data.get("status"):
        return redirect(data["data"]["authorization_url"])
    payment.status = "FAILED"; payment.gateway_response = str(data); payment.save()
    messages.error(request, "Unable to initialise payment. Please try again.")
    return redirect("dashboard")

@login_required
def verify_payment(request):
    _ensure_payment_schema()
    ref = request.GET.get("reference","")
    payment = get_object_or_404(Payment, reference=ref)
    if payment.member.user_id != request.user.pk and not _finance_officer(request.user):
        raise PermissionDenied("You can only verify your own payment.")
    response = requests.get(f"https://api.paystack.co/transaction/verify/{ref}",
        headers={"Authorization":f"Bearer {settings.PAYSTACK_SECRET_KEY}"}, timeout=30)
    data = response.json()
    if response.ok and data.get("status") and data["data"].get("status") == "success":
        payment.status = "SUCCESS"; payment.paid_at = timezone.now(); payment.payment_date = timezone.localdate(); payment.payment_method = "ONLINE"; payment.gateway_response = str(data); payment.save()
        messages.success(request, "Payment confirmed.")
    else:
        payment.status = "FAILED"; payment.gateway_response = str(data); payment.save()
        messages.error(request, "Payment could not be confirmed.")
    return redirect("dashboard")



@login_required
def upload_minutes(request):
    if not _can_upload_minutes(request.user):
        raise PermissionDenied("Only the Secretary, an authorised Assistant Secretary, or an administrator may upload meeting minutes.")
    if request.method == "POST":
        form = MeetingMinutesForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save(commit=False)
            item.uploaded_by = request.user
            item.save()
            AuditTrail.objects.create(actor=request.user, action="UPLOAD", model_name="MeetingMinutes", object_id=str(item.pk), description=f"Uploaded minutes: {item.title}")
            messages.success(request, "Meeting minutes uploaded. They will appear in the public library if published.")
            return redirect("downloads")
    else:
        form = MeetingMinutesForm()
    return render(request, "portal/upload_minutes.html", {"form": form})


def _treasurer_required(user):
    return user.is_superuser or user.has_perm("portal.view_payment") or user.groups.filter(name__in=["Treasurer", "Chairman", "Secretary", "Financial Secretary", "Admin"]).exists()

@login_required
def finance_reports(request):
    _ensure_payment_schema()
    _ensure_association_finance_schema()
    if not _treasurer_required(request.user):
        raise PermissionDenied("You are not authorised to view branch financial reports.")
    from_date = request.GET.get("from", "")
    to_date = request.GET.get("to", "")
    from django.utils.dateparse import parse_date
    if (from_date and not parse_date(from_date)) or (to_date and not parse_date(to_date)) or (from_date and to_date and from_date > to_date):
        messages.error(request, "Enter a valid financial reporting date range.")
        return redirect("finance_reports")
    payments = Payment.objects.filter(status__in=["SUCCESS", "MANUAL"]).exclude(assessment__assessment_type="THRIFT").select_related("member", "assessment", "contribution_activity").order_by("paid_at", "created_at")
    if from_date: payments = payments.filter(Q(paid_at__date__gte=from_date) | Q(paid_at__isnull=True, created_at__date__gte=from_date))
    if to_date: payments = payments.filter(Q(paid_at__date__lte=to_date) | Q(paid_at__isnull=True, created_at__date__lte=to_date))
    totals = {"all": payments.aggregate(v=Sum("amount"))["v"] or Decimal("0.00")}
    for key in ("DUES", "LEVY"):
        totals[key.lower()] = payments.filter(Q(assessment__assessment_type=key) | Q(contribution_activity__contribution_type=key)).aggregate(v=Sum("amount"))["v"] or Decimal("0.00")
    totals["activities"] = payments.filter(contribution_activity__isnull=False).aggregate(v=Sum("amount"))["v"] or Decimal("0.00")
    expenditures = Expenditure.objects.all().order_by("-expenditure_date", "-created_at")
    if from_date: expenditures = expenditures.filter(expenditure_date__gte=from_date)
    if to_date: expenditures = expenditures.filter(expenditure_date__lte=to_date)
    expense_total = expenditures.aggregate(v=Sum("amount"))["v"] or Decimal("0.00")
    context = {"payments": payments, "totals": totals, "expenditures": expenditures, "expense_total": expense_total, "from_date": from_date, "to_date": to_date,
               "unmatched_count": BankStatementLine.objects.filter(status="UNMATCHED", credit__gt=0).count(),
               "statement_count": BankStatementImport.objects.count(),
               "pending_bank_payments": Payment.objects.filter(payment_method="BANK", status="REVIEW").exclude(assessment__assessment_type="THRIFT").select_related("member","assessment").order_by("submitted_at", "created_at") if _main_payment_alert_recipient(request.user) else Payment.objects.none(),
               "can_record_cash": _cash_deposit_entry_allowed(request.user), "can_manage_association_finance": _association_finance_manager(request.user), "can_set_opening": request.user.is_superuser or request.user.groups.filter(name__in=["Financial Secretary", "Treasurer"]).exists(), "can_record_expenditure": _association_finance_manager(request.user) or request.user.groups.filter(name="Treasurer").exists()}
    return render(request, "portal/finance_reports.html", context)

@login_required
def export_financial_statement(request):
    _ensure_finance_ready()
    if not _treasurer_required(request.user):
        raise PermissionDenied("You are not authorised to export branch financial reports.")
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    from_date = request.GET.get("from", "")
    to_date = request.GET.get("to", "")
    from django.utils.dateparse import parse_date
    if (from_date and not parse_date(from_date)) or (to_date and not parse_date(to_date)) or (from_date and to_date and from_date > to_date):
        messages.error(request, "Enter a valid financial reporting date range.")
        return redirect("finance_reports")
    qs = Payment.objects.filter(status__in=["SUCCESS", "MANUAL"]).exclude(assessment__assessment_type="THRIFT").select_related("member", "assessment", "contribution_activity").order_by("paid_at", "created_at")
    if from_date: qs = qs.filter(Q(paid_at__date__gte=from_date) | Q(paid_at__isnull=True, created_at__date__gte=from_date))
    if to_date: qs = qs.filter(Q(paid_at__date__lte=to_date) | Q(paid_at__isnull=True, created_at__date__lte=to_date))
    wb = Workbook(); ws = wb.active; ws.title = "Receipts"
    ws.append(["UNIBEN Alumni Association – Kwale Branch"])
    ws.append(["Financial Statement", f"From: {from_date or 'All dates'}", f"To: {to_date or 'All dates'}"])
    ws.append(["Date", "Member No.", "Member Name", "Category", "Description", "Reference", "Channel", "Amount (NGN)", "Status"])
    total = Decimal("0.00")
    for payment in qs:
        date_value = payment.paid_at or payment.created_at
        category = payment.contribution_activity.get_contribution_type_display() if payment.contribution_activity_id else (payment.assessment.get_assessment_type_display() if payment.assessment_id else "Unclassified")
        description = payment.contribution_activity.title if payment.contribution_activity_id else (payment.assessment.description if payment.assessment_id else "General payment")
        ws.append([date_value.strftime("%d-%m-%Y"), payment.member.membership_no, payment.member.full_name,
                   category, description, payment.reference, payment.channel, float(payment.amount), payment.status])
        total += payment.amount
    ws.append([]); ws.append(["TOTAL RECEIPTS", "", "", "", "", "", "", float(total), ""])
    for cell in ws[1]: cell.font = Font(bold=True, color="FFFFFF", size=14); cell.fill = PatternFill("solid", fgColor="35105F")
    for cell in ws[3]: cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="512080")
    for row in ws.iter_rows():
        for cell in row: cell.alignment = Alignment(vertical="center")
    for col in ws.columns:
        width = min(max(max(len(str(c.value or "")) for c in col) + 2, 14), 38)
        ws.column_dimensions[get_column_letter(col[0].column)].width = width
    ws.freeze_panes = "A4"; ws.auto_filter.ref = f"A3:I{ws.max_row-2}"
    summary = wb.create_sheet("Summary")
    summary.append(["UNIBEN Alumni Association – Kwale Branch"])
    summary.append(["Receipt Summary", f"From: {from_date or 'All dates'}", f"To: {to_date or 'All dates'}"])
    summary.append(["Category", "Number of Receipts", "Total Amount (NGN)"])
    for category, label in (("DUES", "Annual Dues"), ("LEVY", "Special Levy")):
        group_qs = qs.filter(assessment__assessment_type=category)
        summary.append([label, group_qs.count(), float(group_qs.aggregate(v=Sum("amount"))["v"] or Decimal("0.00"))])
    summary.append(["Unclassified / Other", qs.filter(assessment__isnull=True, contribution_activity__isnull=True).count(), float(qs.filter(assessment__isnull=True, contribution_activity__isnull=True).aggregate(v=Sum("amount"))["v"] or Decimal("0.00"))])
    for activity in ContributionActivity.objects.filter(payments__in=qs).distinct():
        activity_qs = qs.filter(contribution_activity=activity)
        summary.append([activity.title, activity_qs.count(), float(activity_qs.aggregate(v=Sum("amount"))["v"] or Decimal("0.00"))])
    for cell in summary[1]: cell.font = Font(bold=True, color="FFFFFF", size=14); cell.fill = PatternFill("solid", fgColor="35105F")
    for cell in summary[3]: cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="512080")
    for col in summary.columns:
        summary.column_dimensions[get_column_letter(col[0].column)].width = min(max(max(len(str(c.value or "")) for c in col) + 2, 18), 38)
    summary.freeze_panes = "A4"
    expense_ws = wb.create_sheet("Expenditure")
    expense_ws.append(["UNIBEN Alumni Association – Kwale Branch"])
    expense_ws.append(["Expenditure Register", f"From: {from_date or 'All dates'}", f"To: {to_date or 'All dates'}"])
    expense_ws.append(["Date", "Category", "Description", "Payee", "Method", "Reference", "Amount (NGN)"])
    expense_qs = Expenditure.objects.all().order_by("expenditure_date", "id")
    if from_date: expense_qs = expense_qs.filter(expenditure_date__gte=from_date)
    if to_date: expense_qs = expense_qs.filter(expenditure_date__lte=to_date)
    expense_total = Decimal("0.00")
    for expense in expense_qs:
        expense_ws.append([expense.expenditure_date.strftime("%d-%m-%Y"), expense.category, expense.description,
            expense.payee, expense.get_payment_method_display(), expense.reference, float(expense.amount)])
        expense_total += expense.amount
    expense_ws.append(["TOTAL EXPENDITURE", "", "", "", "", "", float(expense_total)])
    for cell in expense_ws[1]: cell.font = Font(bold=True, color="FFFFFF", size=14); cell.fill = PatternFill("solid", fgColor="35105F")
    for cell in expense_ws[3]: cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="512080")
    for col in expense_ws.columns:
        expense_ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(max(len(str(c.value or "")) for c in col) + 2, 14), 42)
    expense_ws.freeze_panes = "A4"
    response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = 'attachment; filename="Kwale_Branch_Financial_Statement.xlsx"'
    wb.save(response); return response

@login_required
def bank_reconciliation(request):
    _ensure_bank_alert_schema()
    if not _bank_payment_authorised(request.user):
        raise PermissionDenied("You are not authorised to access bank reconciliation.")
    statements = BankStatementImport.objects.all()[:30]
    statement_id = request.GET.get("statement")
    selected = BankStatementImport.objects.filter(pk=statement_id).first() if statement_id else statements.first()
    lines = selected.lines.select_related("matched_payment", "matched_payment__member") if selected else BankStatementLine.objects.none()
    line_totals = selected.lines.aggregate(
        credit=Sum("credit"), debit=Sum("debit"),
        matched=Sum("credit", filter=Q(status="MATCHED")),
        unmatched=Sum("credit", filter=Q(status="UNMATCHED")),
    ) if selected else {"credit": Decimal("0.00"), "debit": Decimal("0.00"), "matched": Decimal("0.00"), "unmatched": Decimal("0.00")}
    # Only successful/manual receipts are candidates; exact reference and amount are shown first.
    # Include submitted bank transfers: these are the claims that need matching.
    # Successful/manual records remain visible for historical reconciliation.
    candidate_payments = Payment.objects.filter(
        Q(status__in=["SUCCESS", "MANUAL"]) | Q(status="REVIEW", payment_method="BANK")
    ).select_related("member").order_by("-created_at")[:500]
    pending_bank_payments = Payment.objects.filter(
        payment_method="BANK", status="REVIEW"
    ).select_related("member").order_by("submitted_at", "created_at")[:200]
    return render(request, "portal/bank_reconciliation.html", {"statements": statements, "selected": selected,
                   "lines": lines, "candidate_payments": candidate_payments,
                   "pending_bank_payments": pending_bank_payments, "line_totals": line_totals,
                   "recent_bank_alerts": BankAlertVerification.objects.select_related("payment", "payment__member", "verified_by")[:100]})

@login_required
@require_POST
def upload_bank_statement(request):
    if not _bank_payment_authorised(request.user):
        raise PermissionDenied("You are not authorised to upload bank statements.")
    upload = request.FILES.get("statement_file")
    bank_name = request.POST.get("bank_name", "").strip() or "Unspecified Bank"
    period_start = request.POST.get("period_start")
    period_end = request.POST.get("period_end")
    if not upload or not upload.name.lower().endswith(".csv") or not bank_name or not period_start or not period_end:
        messages.error(request, "Provide bank name, statement dates and a CSV bank statement.")
        return redirect("bank_reconciliation")
    try:
        upload.seek(0)
        csv_text = upload.read().decode("utf-8-sig")
        upload.seek(0)
        reader = csv.DictReader(io.StringIO(csv_text))
        if not reader.fieldnames:
            raise ValueError("The CSV has no header row.")
        fields = {x.strip().lower(): x for x in reader.fieldnames}
        date_key = next((fields[k] for k in ("date", "transaction_date", "transaction date", "transaction date/time", "value date") if k in fields), None)
        credit_key = next((fields[k] for k in ("credit", "deposit", "paid in", "money in", "credit amount", "amount credited") if k in fields), None)
        debit_key = next((fields[k] for k in ("debit", "withdrawal", "paid out", "money out", "debit amount", "amount debited") if k in fields), None)
        if not date_key or not credit_key:
            raise ValueError("CSV must contain Date and Credit columns. Debit, Description and Reference are optional.")
        desc_key = next((fields[k] for k in ("description", "narration", "details", "transaction details", "remarks") if k in fields), None)
        ref_key = next((fields[k] for k in ("reference", "transaction reference", "transaction_id", "transaction id", "transaction reference number", "ref") if k in fields), None)
        from datetime import datetime
        from django.utils.dateparse import parse_date
        from django.db import transaction as db_transaction
        with db_transaction.atomic():
            statement = BankStatementImport.objects.create(bank_name=bank_name, account_label=request.POST.get("account_label", "").strip(),
                period_start=period_start, period_end=period_end, statement_file=upload, uploaded_by=request.user)
            count = 0
            for row in reader:
                raw_date = (row.get(date_key) or "").strip()
                parsed = parse_date(raw_date[:10])
                if not parsed:
                    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y"):
                        try: parsed = datetime.strptime(raw_date, fmt).date(); break
                        except ValueError: pass
                if not parsed: raise ValueError(f"Invalid transaction date: {raw_date}")
                def money(key):
                    raw = (row.get(key) or "0").replace(",", "").replace("₦", "").strip() if key else "0"
                    return Decimal(raw or "0")
                credit = money(credit_key); debit = money(debit_key)
                ref = (row.get(ref_key) or "").strip() if ref_key else ""
                desc = (row.get(desc_key) or "").strip() if desc_key else ""
                line = BankStatementLine.objects.create(statement=statement, transaction_date=parsed, description=desc,
                    reference=ref, credit=credit, debit=debit)
                if credit > 0 and ref:
                    # A bank-statement reference can be matched to the reference
                    # supplied by the member. Only exact reference + amount matches
                    # are posted automatically; all other credits remain for review.
                    exact = Payment.objects.filter(
                        Q(gateway_response__iexact=ref) | Q(reference__iexact=ref),
                        amount=credit, payment_method="BANK", status="REVIEW"
                    ).first()
                    if exact and not BankStatementLine.objects.filter(matched_payment=exact).exists():
                        line.matched_payment = exact
                        line.status = "MATCHED"
                        line.reconciled_by = request.user
                        line.reconciled_at = timezone.now()
                        line.save()
                        exact.status = "MANUAL"
                        exact.paid_at = timezone.now()
                        exact.payment_date = parsed
                        exact.save(update_fields=["status", "paid_at", "payment_date"])
                        AuditTrail.objects.create(actor=request.user, action="AUTO_MATCH", model_name="Payment",
                            object_id=str(exact.pk), description=f"{bank_name} statement matched payment {exact.reference} for NGN {exact.amount}")
                count += 1
            statement.imported_rows = count; statement.save(update_fields=["imported_rows"])
        AuditTrail.objects.create(actor=request.user, action="IMPORT", model_name="BankStatementImport", object_id=str(statement.pk), description=f"Imported {count} bank statement rows from {bank_name}")
        messages.success(request, f"Imported {count} bank statement rows. Exact reference-and-amount matches were reconciled automatically.")
    except Exception as exc:
        messages.error(request, f"Statement import failed: {exc}")
    return redirect("bank_reconciliation")

@login_required
@require_POST
def match_bank_statement_line(request, line_id):
    if not _bank_payment_authorised(request.user):
        raise PermissionDenied("Only the Treasurer, Financial Secretary, Admin or Chairman may match statement lines.")
    line = get_object_or_404(BankStatementLine, pk=line_id)
    payment_id = request.POST.get("payment_id")
    payment = get_object_or_404(Payment.objects.filter(Q(status__in=["SUCCESS", "MANUAL"]) | Q(status="REVIEW", payment_method="BANK")), pk=payment_id)
    if line.credit <= 0 or line.credit != payment.amount:
        messages.error(request, "The bank credit and payment amount must match exactly before reconciliation.")
    elif BankStatementLine.objects.filter(matched_payment=payment).exclude(pk=line.pk).exists():
        messages.error(request, "This payment has already been reconciled to another bank statement line.")
    else:
        from django.db import transaction as db_transaction
        with db_transaction.atomic():
            line.matched_payment = payment; line.status = "MATCHED"; line.reconciled_by = request.user
            line.reconciled_at = timezone.now(); line.save()
            if payment.status == "REVIEW":
                payment.status = "MANUAL"
                payment.paid_at = timezone.now()
                payment.payment_date = line.transaction_date
                payment.save(update_fields=["status", "paid_at", "payment_date"])
            AuditTrail.objects.create(actor=request.user, action="RECONCILE", model_name="BankStatementLine", object_id=str(line.pk), description=f"Reconciled bank line to payment {payment.reference}; amount {payment.amount}")
        messages.success(request, "Bank transaction successfully reconciled.")
    return redirect(f"/finance/reconciliation/?statement={line.statement_id}")

@login_required
@require_POST
def unmatch_bank_statement_line(request, line_id):
    if not _bank_payment_authorised(request.user):
        raise PermissionDenied("Only the Treasurer, Financial Secretary, Admin or Chairman may reverse a match.")
    line = get_object_or_404(BankStatementLine, pk=line_id)
    previous_payment = line.matched_payment if line.matched_payment_id else None
    previous_reference = previous_payment.reference if previous_payment else ""
    if line.status == "MATCHED":
        from django.db import transaction as db_transaction
        with db_transaction.atomic():
            line.matched_payment = None; line.status = "UNMATCHED"; line.reconciled_by = request.user
            line.reconciled_at = timezone.now(); line.save()
            # If this match was what confirmed a member bank-transfer claim,
            # restore it to review so a mistaken match cannot leave it paid.
            if previous_payment and previous_payment.payment_method == "BANK" and previous_payment.channel == "BANK_TRANSFER":
                previous_payment.status = "REVIEW"
                previous_payment.paid_at = None
                previous_payment.save(update_fields=["status", "paid_at"])
            AuditTrail.objects.create(actor=request.user, action="UNMATCH", model_name="BankStatementLine", object_id=str(line.pk), description=f"Reversed reconciliation of bank line from payment {previous_reference}")
        messages.success(request, "Reconciliation reversed. The statement line is unmatched again.")
    return redirect(f"/finance/reconciliation/?statement={line.statement_id}")

@login_required
def payment_receipt(request, payment_id):
    _ensure_payment_schema()
    payment = get_object_or_404(Payment, pk=payment_id, status__in=["SUCCESS", "MANUAL"])
    if not _finance_officer(request.user):
        member = get_object_or_404(Member, user=request.user, status="ACTIVE")
        if payment.member_id != member.pk:
            raise PermissionDenied("You can only view your own payment receipt.")
    if request.GET.get("format") == "pdf":
        return _receipt_pdf(request, payment, payment.member.full_name, payment.amount, payment.reference,
            payment.payment_date or (payment.paid_at.date() if payment.paid_at else payment.created_at.date()),
            payment.get_payment_method_display(), payment.contribution_activity.title if payment.contribution_activity_id else (payment.assessment.description if payment.assessment_id else "Association payment"),
            payment.coverage_start, payment.coverage_end)
    return render(request, "portal/payment_receipt.html", {"payment": payment})

def _receipt_pdf(request, obj, member_name, amount, reference, paid_on, method, purpose, coverage_start=None, coverage_end=None):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=22*mm, leftMargin=22*mm, topMargin=24*mm, bottomMargin=22*mm)
    styles = getSampleStyleSheet()
    story = [Paragraph("UNIBEN ALUMNI ASSOCIATION", styles["Title"]), Paragraph("Kwale Branch – Official Payment Receipt", styles["Heading2"]), Spacer(1, 12)]
    rows = [["Receipt Reference", str(reference)], ["Member", str(member_name)], ["Payment Purpose", str(purpose)], ["Payment Date", str(paid_on)], ["Payment Method", str(method)], ["Amount Received", "NGN {:,.2f}".format(amount)]]
    if coverage_start and coverage_end:
        rows.append(["Dues Period Covered", f"{coverage_start:%d %b %Y} to {coverage_end:%d %b %Y}"])
    table = Table(rows, colWidths=[55*mm, 105*mm])
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(0,-1),colors.HexColor("#f1f3f5")),("GRID",(0,0),(-1,-1),0.5,colors.HexColor("#ced4da")),("PADDING",(0,0),(-1,-1),9),("VALIGN",(0,0),(-1,-1),"MIDDLE")]))
    story.extend([table, Spacer(1, 24), Paragraph("Thank you. This electronically generated receipt is valid subject to successful payment verification.", styles["Normal"])])
    doc.build(story); buffer.seek(0)
    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="receipt-{reference}.pdf"'
    return response

def thrift_payment_receipt(request, payment_id):
    _ensure_thrift_finance_schema()
    payment = get_object_or_404(ThriftPayment.objects.select_related("member", "member__association_member"), pk=payment_id, status="APPROVED")
    linked_users = {payment.member.portal_user_id, payment.member.association_member.user_id if payment.member.association_member_id else None}
    if not request.user.is_authenticated or (request.user.pk not in linked_users and not _thrift_committee(request.user) and not request.user.is_superuser):
        raise PermissionDenied("You can only access your own approved thrift receipt.")
    return _receipt_pdf(request, payment, payment.payer_name or payment.member.full_name, payment.amount, payment.reference or f"THRIFT-{payment.pk}", payment.payment_date, payment.get_method_display(), "Thrift contribution")

def loan_repayment_receipt(request, repayment_id):
    _ensure_thrift_finance_schema()
    repayment = get_object_or_404(ThriftLoanRepayment.objects.select_related("loan", "loan__member", "loan__member__association_member"), pk=repayment_id, status="APPROVED")
    linked_users = {repayment.loan.member.association_member.user_id if repayment.loan.member_id and repayment.loan.member.association_member_id else None, repayment.loan.member.portal_user_id if repayment.loan.member_id else None}
    if not request.user.is_authenticated or (request.user.pk not in linked_users and repayment.recorded_by_id != request.user.pk and not _thrift_committee(request.user) and not request.user.is_superuser):
        raise PermissionDenied("You can only access a loan receipt you paid or the receipt for your own loan.")
    return _receipt_pdf(request, repayment, repayment.payer_name or repayment.loan.borrower_name, repayment.principal_paid + repayment.interest_paid, repayment.reference or f"LOAN-{repayment.pk}", repayment.paid_on, repayment.get_payment_method_display(), f"Loan repayment (Principal: NGN {repayment.principal_paid:,.2f}; Interest: NGN {repayment.interest_paid:,.2f})")

def opportunities(request):
    return render(request, "portal/opportunities.html", {"items": EmploymentOpportunity.objects.filter(published=True)})

def awards(request):
    return render(request, "portal/awards.html", {"items": AlumniAward.objects.filter(published=True).select_related("recipient")})

@login_required
def membership_qr(request):
    member = get_object_or_404(Member, user=request.user, status="ACTIVE")
    import qrcode
    from io import BytesIO
    from django.http import HttpResponse
    target = request.build_absolute_uri(f"/members/verify/{member.membership_no}/")
    image = qrcode.make(target)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return HttpResponse(buffer.getvalue(), content_type="image/png")

@login_required
def membership_card(request):
    _ensure_executive_refinement_schema()
    member = get_object_or_404(Member, user=request.user, status="ACTIVE")
    # Priority 1: the executive role explicitly assigned to this user account.
    # General access groups (Admin, Member, Staff, etc.) are not executive positions.
    general_groups = {"admin", "superuser", "super user", "member", "members", "staff", "user"}
    assigned_groups = list(request.user.groups.order_by("name").values_list("name", flat=True))
    assigned_position = next(
        (name.strip() for name in assigned_groups
         if " ".join(name.lower().replace("_", " ").replace("-", " ").split()) not in general_groups),
        "",
    )

    if assigned_position:
        executive_position = assigned_position
    else:
        # Priority 2: use the position entered when this member was added to
        # the serving EXCO register. Executive records store the member's name
        # rather than a foreign key, so compare normalised name components and
        # ignore their order (e.g. "Mike Chime Adoh" / "Adoh Chime Mike").
        import re
        def _name_key(value):
            return tuple(sorted(re.findall(r"[a-z0-9]+", (value or "").casefold())))

        member_name_key = _name_key(member.full_name)
        executive_position = ""
        if member_name_key:
            for executive in Executive.objects.filter(active=True).order_by("display_order", "name"):
                if _name_key(executive.name) == member_name_key and executive.position.strip():
                    executive_position = executive.position.strip()
                    break
        if not executive_position:
            executive_position = "Member"

    # Present custom position labels consistently on the membership card.
    executive_position = executive_position.replace("_", " ").replace("-", " ").strip().title()
    return render(request, "portal/membership_card.html", {
        "member": member,
        "executive_position": executive_position,
        "qr_url": request.build_absolute_uri(f"/members/verify/{member.membership_no}/"),
    })

def verify_membership(request, membership_no):
    member = get_object_or_404(Member, membership_no=membership_no, status="ACTIVE", directory_visible=True)
    return render(request, "portal/verify_membership.html", {"member": member})

@login_required
def submit_welfare_request(request):
    member = get_object_or_404(Member, user=request.user, status="ACTIVE")
    if request.method == "POST":
        subject = request.POST.get("subject", "").strip()
        details = request.POST.get("details", "").strip()
        amount = request.POST.get("requested_amount") or None
        if subject and details:
            WelfareRequest.objects.create(member=member, subject=subject, details=details, requested_amount=amount)
            AuditTrail.objects.create(actor=request.user, action="SUBMIT", model_name="WelfareRequest", description=f"Welfare request submitted by member #{member.pk}")
            messages.success(request, "Your confidential welfare request has been submitted to the Welfare Officer.")
            return redirect("dashboard")
        messages.error(request, "Please provide a subject and details.")
    return render(request, "portal/welfare_request.html")

@login_required
@login_required
def cast_election_vote(request, nomination_id):
    if request.method != "POST": return HttpResponseForbidden()
    member = get_object_or_404(Member, user=request.user, status="ACTIVE")
    nomination = get_object_or_404(ElectionNomination.objects.select_related("election"), pk=nomination_id, approved=True)
    election = nomination.election
    now = timezone.now()
    if election.status != "VOTING" or not election.voting_opens or not election.voting_closes or not (election.voting_opens <= now <= election.voting_closes):
        messages.error(request, "Voting is not currently open.")
        return redirect("election_detail", election_id=election.pk)
    if nomination.election_id != election.pk or not nomination.office.strip():
        messages.error(request, "This nomination is not valid for the selected election office.")
        return redirect("election_detail", election_id=election.pk)
    # Preserve one-vote-per-office when upgrading an election that already has V3
    # identified ballots: legacy rows retain their voter field, new rows leave it NULL.
    if ElectionBallot.objects.filter(election=election, office=nomination.office, voter=member).exists():
        messages.error(request, "A vote for this office has already been recorded on your account.")
        return redirect("election_detail", election_id=election.pk)
    try:
        with transaction.atomic():
            # Eligibility is stored separately from the anonymous ballot. New ballot
            # rows leave legacy voter/cast_at fields NULL and contain no member linkage.
            ElectionParticipation.objects.create(election=election, office=nomination.office, member=member)
            SecretBallot.objects.create(election=election, office=nomination.office, candidate=nomination)
        AuditTrail.objects.create(actor=request.user, action="VOTE", model_name="ElectionParticipation",
            object_id=str(election.pk), description=f"Eligible member cast a secret ballot in election #{election.pk}, office {nomination.office}; candidate choice is not logged.")
        messages.success(request, "Your secret ballot has been recorded. Your identity is recorded separately only to prevent duplicate voting; it is not linked to your selection.")
    except IntegrityError:
        messages.error(request, "A vote for this office has already been recorded on your account.")
    return redirect("election_detail", election_id=election.pk)

def election_list(request):
    """Directory of current and completed branch elections."""
    elections = AlumniElection.objects.filter(
        status__in=["NOMINATIONS", "VOTING", "CLOSED", "ARCHIVED"]
    ).order_by("-created_at")
    return render(request, "portal/elections.html", {"elections": elections})


def election_detail(request, election_id):
    election = get_object_or_404(AlumniElection, pk=election_id)
    nominations = election.nominations.filter(approved=True).select_related("candidate").order_by("office", "candidate__full_name")
    if election.status in ["CLOSED", "ARCHIVED"]:
        for nomination in nominations:
            nomination.vote_count = nomination.votes.count() + nomination.secret_votes.count()
    return render(request, "portal/election_detail.html", {"election":election, "nominations":nominations,
                   "show_results": election.status in ["CLOSED", "ARCHIVED"]})


# Dedicated website content forms. These replace fragile direct links to Django Admin.
def _content_form_view(request, form_class, page_title, success_message, redirect_name, model_label):
    from django.contrib.auth.decorators import login_required
    if not request.user.is_authenticated:
        return redirect("login")
    if not _content_manager_required(request.user):
        raise PermissionDenied("Only Admin and Superuser accounts can upload website content.")
    if request.method == "POST":
        form = form_class(request.POST, request.FILES)
        if form.is_valid():
            obj = form.save()
            AuditTrail.objects.create(actor=request.user, action="UPLOAD", model_name=model_label,
                object_id=str(obj.pk), description=f"{page_title}: {getattr(obj, 'title', getattr(obj, 'award_title', ''))}")
            messages.success(request, success_message)
            return redirect(redirect_name)
    else:
        form = form_class()
    return render(request, "portal/manage_content_form.html", {
        "form": form, "page_title": page_title, "submit_label": "Save and Publish",
        "back_url_name": "content_manager",
    })





@login_required
def add_announcement(request):
    if not _can_publish_announcements(request.user):
        raise PermissionDenied("Only authorised Association or Thrift Committee officers may publish announcements.")
    if request.method == "POST":
        form = AnnouncementForm(request.POST, request.FILES)
        if form.is_valid():
            obj = form.save()
            AuditTrail.objects.create(actor=request.user, action="UPLOAD", model_name="Announcement",
                object_id=str(obj.pk), description=f"Announcement: {obj.title}")
            messages.success(request, "Announcement saved successfully.")
            return redirect("announcements")
    else:
        form = AnnouncementForm()
    return render(request, "portal/manage_content_form.html", {
        "form": form, "page_title": "Upload Announcement", "submit_label": "Save and Publish",
        "back_url_name": "dashboard",
    })


def add_download(request):
    return _content_form_view(request, DownloadItemForm, "Upload Downloadable File",
        "Downloadable file saved successfully.", "downloads", "DownloadItem")


def add_career(request):
    return _content_form_view(request, EmploymentOpportunityForm, "Add Career Opportunity",
        "Career opportunity saved successfully.", "opportunities", "EmploymentOpportunity")


def add_award(request):
    return _content_form_view(request, AlumniAwardForm, "Add Alumni Award",
        "Alumni award saved successfully.", "awards", "AlumniAward")
def _finance_officer(user):
    # Existing finance review/report permission. Kept separate from cash-entry authority.
    return _is_system_admin(user) or user.groups.filter(name__in=["Chairman", "Secretary", "Treasurer", "Financial Secretary"]).exists() or user.has_perm("portal.view_payment")


def _cash_deposit_entry_allowed(user):
    """Chairman, Financial Secretary, Treasurer, Admin and Superuser may enter cash deposits."""
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    allowed_roles = {"chairman", "secretary", "financial secretary", "treasurer", "admin"}
    for group_name in user.groups.values_list("name", flat=True):
        normalized = " ".join(group_name.lower().replace("_", " ").replace("-", " ").split())
        if normalized in allowed_roles or "superuser" in normalized or "super user" in normalized:
            return True
    return False


def _main_payment_alert_recipient(user):
    """Chairman, Secretary, Admin, Superuser and finance officers see pending-payment alerts."""
    return user.is_authenticated and (_is_system_admin(user) or user.groups.filter(name__in=["Chairman", "Secretary", "Financial Secretary", "Treasurer"]).exists())

@login_required
def submit_bank_payment(request):
    _ensure_finance_ready()
    member = get_object_or_404(Member, user=request.user, status="ACTIVE")
    requested_type = request.POST.get("payment_type") or request.GET.get("type")
    if not requested_type and request.GET.get("activity"):
        linked_activity = ContributionActivity.objects.filter(pk=request.GET.get("activity"), is_active=True).first()
        requested_type = linked_activity.contribution_type if linked_activity else "DUES"
    payment_type = (requested_type or "DUES").upper()
    if payment_type not in ("DUES", "LEVY"):
        payment_type = "DUES"
    if request.method == "POST":
        form = BankPaymentSubmissionForm(request.POST, request.FILES, member=member)
        form.fields["assessment"].queryset = member.assessments.exclude(assessment_type="THRIFT").order_by("-created_at")
        if form.is_valid():
            data = form.cleaned_data
            assessment = data.get("assessment")
            activity_id = request.POST.get("contribution_activity")
            activity = get_object_or_404(ContributionActivity, pk=activity_id, is_active=True) if activity_id else None
            if activity and data["amount"] < activity.minimum_amount:
                messages.error(request, f"The minimum contribution for {activity.title} is ₦{activity.minimum_amount}.")
                return redirect(f"/payments/bank/submit/?activity={activity.pk}")
            try:
                collection_account = _collection_account_from_post(request, "ASSOCIATION", payment_type)
            except ValueError as exc:
                messages.error(request, str(exc)); return redirect(request.get_full_path())
            if not collection_account:
                messages.error(request, "No active, complete bank account is selected for this collection. Please contact the Treasurer.")
                return redirect(request.get_full_path())
            ref = "BANK-" + uuid.uuid4().hex[:18].upper()
            months = 1
            coverage_start = coverage_end = None
            amount = data["amount"]
            monthly_rate = assessment.amount if assessment and assessment.assessment_type == "DUES" else (activity.minimum_amount if activity and activity.contribution_type == "DUES" else None)
            if monthly_rate is not None:
                try: months = int(request.POST.get("months_covered", "1"))
                except ValueError: months = 1
                if months < 1 or months > 60:
                    messages.error(request, "Choose between 1 and 60 months."); return redirect("submit_bank_payment")
                amount = (monthly_rate * months).quantize(Decimal("0.01"))
                from calendar import monthrange
                from datetime import date
                coverage_start = _next_dues_period_start(member)
                idx = coverage_start.year * 12 + coverage_start.month - 1 + months - 1
                yy, mm0 = divmod(idx, 12); mm = mm0 + 1
                coverage_end = date(yy, mm, monthrange(yy, mm)[1])
            bank_payment = Payment(member=member, assessment=assessment, contribution_activity=activity, reference=ref,
                amount=amount, payer_name=data["payer_name"].strip(),
                payment_date=data["payment_date"], months_covered=months, coverage_start=coverage_start, coverage_end=coverage_end, status="REVIEW", channel="BANK_TRANSFER",
                payment_method="BANK", evidence=data.get("evidence"),
                transaction_message=data.get("transaction_message","").strip(),
                gateway_response=data.get("reference","").strip(), submitted_at=timezone.now())
            _snapshot_collection_account(bank_payment, collection_account)
            bank_payment.save()
            AuditTrail.objects.create(actor=request.user, action="SUBMIT", model_name="Payment",
                description=f"Bank payment evidence submitted by member #{member.pk}; reference {ref}")
            messages.success(request, "Your bank payment evidence has been submitted for verification. It will appear in financial reports after approval.")
            return redirect("my_finances")
    else:
        form = BankPaymentSubmissionForm(member=member)
        form.fields["assessment"].queryset = member.assessments.exclude(assessment_type="THRIFT").order_by("-created_at")
    # Show the full activity register so members can see what has been created.
    # Inactive activities remain visible but are disabled in the form.
    activities = ContributionActivity.objects.all().order_by("-activity_date", "-created_at")
    assessments = form.fields["assessment"].queryset
    return render(request, "portal/bank_payment_submission.html", {"form":form, "assessments":assessments, "activities":activities, "payment_type":payment_type, "collection_accounts": _visible_collection_accounts("ASSOCIATION", payment_type)})

@login_required
def record_cash_payment(request):
    _ensure_payment_schema()
    if not _cash_deposit_entry_allowed(request.user):
        raise PermissionDenied("Only the Financial Secretary, Treasurer, Chairman or a Superuser can enter cash deposits.")
    members = Member.objects.filter(status="ACTIVE").order_by("surname","first_name")
    if request.method == "POST":
        member = get_object_or_404(Member, pk=request.POST.get("member"), status="ACTIVE")
        amount_text = request.POST.get("amount","").strip()
        try:
            amount = Decimal(amount_text)
            payment_date = timezone.datetime.strptime(request.POST.get("payment_date") or timezone.localdate().isoformat(), "%Y-%m-%d").date()
            if amount <= 0: raise ValueError()
        except Exception:
            messages.error(request, "Enter a valid payment date and amount greater than zero.")
            return redirect("record_cash_payment")
        assessment = None
        activity_id = request.POST.get("contribution_activity")
        activity = get_object_or_404(ContributionActivity, pk=activity_id, is_active=True) if activity_id else None
        if activity and amount < activity.minimum_amount:
            messages.error(request, f"The minimum contribution for {activity.title} is ₦{activity.minimum_amount}.")
            return redirect("record_cash_payment")
        assessment_id = request.POST.get("assessment")
        if assessment_id:
            assessment = get_object_or_404(FinancialAssessment, pk=assessment_id, member=member)
        months=1; coverage_start=coverage_end=None
        monthly_rate=assessment.amount if assessment and assessment.assessment_type=="DUES" else (activity.minimum_amount if activity and activity.contribution_type=="DUES" else None)
        if monthly_rate is not None:
            try: months=int(request.POST.get("months_covered","1"))
            except ValueError: months=1
            if months<1 or months>60:
                messages.error(request,"Choose between 1 and 60 months."); return redirect("record_cash_payment")
            amount=(monthly_rate*months).quantize(Decimal("0.01"))
            from calendar import monthrange
            from datetime import date
            coverage_start=_next_dues_period_start(member)
            idx=coverage_start.year*12+coverage_start.month-1+months-1; yy,mm0=divmod(idx,12); mm=mm0+1
            coverage_end=date(yy,mm,monthrange(yy,mm)[1])
        ref = "CASH-" + uuid.uuid4().hex[:18].upper()
        payment = Payment.objects.create(member=member, assessment=assessment, contribution_activity=activity, reference=ref,
            amount=amount, payer_name=request.POST.get("payer_name", member.full_name).strip() or member.full_name,
            payment_date=payment_date, months_covered=months, coverage_start=coverage_start, coverage_end=coverage_end,
            evidence=request.FILES.get("evidence"), status="MANUAL", channel="CASH_MEETING", payment_method="CASH",
            paid_at=timezone.make_aware(timezone.datetime.combine(payment_date, timezone.datetime.min.time())),
            gateway_response=request.POST.get("notes","").strip())
        AuditTrail.objects.create(actor=request.user, action="CREATE", model_name="Payment",
            object_id=str(payment.pk), description=f"Meeting cash payment of {amount} recorded for member #{member.pk}")
        messages.success(request, "Cash payment recorded and included in financial reports.")
        return redirect("finance_reports")
    return render(request, "portal/record_cash_payment.html", {"members":members,
        "assessments":FinancialAssessment.objects.exclude(assessment_type="THRIFT").select_related("member").order_by("-created_at"),
        "activities":ContributionActivity.objects.filter(is_active=True)})

@login_required
@require_POST
def review_bank_payment(request, payment_id):
    _ensure_payment_schema()
    _ensure_bank_alert_schema()
    if not _bank_payment_authorised(request.user):
        raise PermissionDenied("Only the Treasurer, Financial Secretary, Admin or Chairman may approve or reject Association bank/transfer submissions.")
    payment = get_object_or_404(Payment, pk=payment_id, payment_method="BANK", status="REVIEW")
    decision = request.POST.get("decision")
    if decision == "approve":
        # A pasted bank alert is an alternative evidence source when a statement is unavailable.
        # It is recorded with the officer's identity; it is never treated as self-verifying.
        alert_text = request.POST.get("verified_alert_text", "").strip()
        alert_amount_raw = request.POST.get("verified_alert_amount", "").replace(",", "").replace("₦", "").strip()
        bank_name = request.POST.get("verified_bank_name", "").strip()
        if alert_text:
            try:
                alert_amount = Decimal(alert_amount_raw)
                if alert_amount != payment.amount:
                    raise ValueError("Alert amount must equal the member's submitted payment amount.")
                if not bank_name:
                    raise ValueError("Select or enter the bank that received the transfer.")
                from django.utils.dateparse import parse_date
                alert_date = parse_date(request.POST.get("verified_alert_date", ""))
                with transaction.atomic():
                    BankAlertVerification.objects.update_or_create(payment=payment, defaults={
                        "bank_name": bank_name,
                        "account_label": request.POST.get("verified_account_label", "").strip(),
                        "transaction_date": alert_date,
                        "amount": alert_amount,
                        "sender_name": request.POST.get("verified_sender_name", "").strip(),
                        "transaction_reference": request.POST.get("verified_transaction_reference", "").strip(),
                        "narration": request.POST.get("verified_narration", "").strip(),
                        "pasted_alert": alert_text,
                        "verified_by": request.user,
                        "verified_at": timezone.now(),
                        "notes": request.POST.get("verification_notes", "").strip(),
                    })
                    payment.status = "MANUAL"
                    payment.payment_date = alert_date or payment.payment_date
                    payment.paid_at = timezone.now()
                    payment.save(update_fields=["status", "payment_date", "paid_at"])
                    AuditTrail.objects.create(actor=request.user, action="BANK_ALERT_VERIFY", model_name="Payment", object_id=str(payment.pk), description=f"Verified {bank_name} alert for payment {payment.reference}; amount NGN {payment.amount}.")
            except (ValueError, ArithmeticError) as exc:
                messages.error(request, f"Bank alert was not accepted: {exc}")
                return redirect("bank_reconciliation")
        else:
            payment.status = "MANUAL"
            if payment.payment_date:
                payment.paid_at = timezone.make_aware(timezone.datetime.combine(payment.payment_date, timezone.datetime.min.time()))
            else:
                payment.paid_at = timezone.now()
            payment.save(update_fields=["status", "paid_at"])
            AuditTrail.objects.create(actor=request.user, action="REVIEW", model_name="Payment", object_id=str(payment.pk), description=f"Bank payment manually verified without pasted alert: {payment.reference}")
        messages.success(request, "Bank payment verified and posted to the member's financial records.")
    elif decision == "reject":
        payment.status = "FAILED"
        payment.save(update_fields=["status"])
        AuditTrail.objects.create(actor=request.user, action="REVIEW", model_name="Payment", object_id=str(payment.pk), description=f"Bank payment rejected: {payment.reference}")
        messages.warning(request, "Bank payment submission rejected; it is excluded from financial reports.")
    else:
        messages.error(request, "Invalid review decision.")
    return redirect("bank_reconciliation")




# ======================= ASSOCIATION CONTRIBUTIONS & ACCOUNTS =======================
def _association_finance_manager(user):
    return user.is_authenticated and (_is_system_admin(user) or user.groups.filter(name__in=["Admin", "Chairman", "Secretary", "Financial Secretary"]).exists())

def _financial_dashboard_access(user):
    return user.is_authenticated and (_is_system_admin(user) or user.groups.filter(name__in=["Chairman", "Secretary", "Financial Secretary"]).exists())

def _ensure_finance_ready():
    _ensure_payment_schema()
    _ensure_association_finance_schema()

@login_required
def contribution_activity_create(request):
    _ensure_finance_ready()
    if not _association_finance_manager(request.user): raise PermissionDenied("Only authorised Association officers can create contributions.")
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        kind = request.POST.get("contribution_type", "OTHER")
        other = request.POST.get("other_description", "").strip()
        description = request.POST.get("description", "").strip()
        try:
            minimum = Decimal(request.POST.get("minimum_amount", "0"))
            if minimum < 0: raise ValueError
            activity_date = timezone.datetime.strptime(request.POST.get("activity_date"), "%Y-%m-%d").date()
            due_raw = request.POST.get("due_date", "").strip()
            due_date = timezone.datetime.strptime(due_raw, "%Y-%m-%d").date() if due_raw else None
            year = int(request.POST.get("financial_year") or activity_date.year)
            if kind not in dict(ContributionActivity.TYPES): raise ValueError
            if kind == "OTHER" and not other: raise ValueError
            if not title: raise ValueError
        except Exception:
            messages.error(request, "Check the title, contribution type, dates, financial year and minimum amount.")
            return redirect("contribution_activity_create")
        activity = ContributionActivity.objects.create(title=title, contribution_type=kind,
            other_description=other if kind == "OTHER" else "", description=description,
            minimum_amount=minimum, due_date=due_date, activity_date=activity_date,
            financial_year=year, created_by=request.user)
        AuditTrail.objects.create(actor=request.user, action="CREATE", model_name="ContributionActivity",
            object_id=str(activity.pk), description=f"Created contribution: {activity.title}; minimum ₦{minimum}")
        messages.success(request, "Contribution activity created. All active members are included in its register.")
        return redirect("contribution_register", activity_id=activity.pk)
    return render(request, "portal/contribution_activity_form.html", {"today":timezone.localdate(), "year":timezone.localdate().year, "types":ContributionActivity.TYPES})

@login_required
def contribution_register(request, activity_id):
    _ensure_finance_ready()
    if not _association_finance_manager(request.user): raise PermissionDenied
    activity = get_object_or_404(ContributionActivity, pk=activity_id)
    members = Member.objects.filter(status="ACTIVE").order_by("surname", "first_name", "full_name")
    paid = {}
    for payment in Payment.objects.filter(contribution_activity=activity, status__in=["SUCCESS", "MANUAL"]).order_by("paid_at", "created_at"):
        entry=paid.setdefault(payment.member_id, {"amount":Decimal("0.00"),"date":payment.paid_at or payment.created_at,"count":0})
        entry["amount"] += payment.amount; entry["count"] += 1; entry["date"] = payment.paid_at or payment.created_at
    rows=[]; total=Decimal("0.00"); count=0
    for member in members:
        payment=paid.get(member.pk)
        if payment:
            total += payment["amount"]; count += 1
        rows.append({"member":member, "payment":payment, "mark":"" if payment else "X"})
    return render(request, "portal/contribution_register.html", {"activity":activity,"rows":rows,"total":total,"paid_count":count,"default_count":len(rows)-count,"members_count":len(rows)})

@login_required
def contribution_register_export(request, activity_id):
    _ensure_finance_ready()
    if not _association_finance_manager(request.user): raise PermissionDenied
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    activity=get_object_or_404(ContributionActivity,pk=activity_id)
    wb=Workbook(); ws=wb.active; ws.title="Contribution Register"
    ws.append(["UNIBEN ALUMNI ASSOCIATION – KWALE BRANCH"])
    ws.append([f"{activity.title} | Financial year {activity.financial_year}"])
    ws.append(["Membership No.","Member Name","Amount Contributed (NGN)","Status"])
    total=Decimal("0.00"); paid_count=0
    payments={}
    for pay in Payment.objects.filter(contribution_activity=activity,status__in=["SUCCESS","MANUAL"]):
        payments.setdefault(pay.member_id,Decimal("0.00")); payments[pay.member_id]+=pay.amount
    for m in Member.objects.filter(status="ACTIVE").order_by("surname","first_name","full_name"):
        amount=payments.get(m.pk)
        if amount is not None: total+=amount; paid_count+=1
        ws.append([m.membership_no,m.full_name,float(amount) if amount is not None else 0,"PAID" if amount is not None else "X"])
    ws.append([]); ws.append(["TOTAL", "", float(total), f"Paid: {paid_count}; Defaulted: {Member.objects.filter(status='ACTIVE').count()-paid_count}"])
    for cell in ws[1]: cell.font=Font(bold=True,color="FFFFFF",size=14); cell.fill=PatternFill("solid",fgColor="35105F")
    for cell in ws[3]: cell.font=Font(bold=True,color="FFFFFF"); cell.fill=PatternFill("solid",fgColor="512080")
    for col in ws.columns: ws.column_dimensions[get_column_letter(col[0].column)].width=min(max(max(len(str(c.value or "")) for c in col)+2,14),42)
    ws.freeze_panes="A4"; ws.auto_filter.ref=f"A3:D{ws.max_row-2}"
    response=HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"]=f'attachment; filename="contribution_register_{activity.financial_year}_{activity.pk}.xlsx"'
    wb.save(response); return response

@login_required
def start_contribution_payment(request, activity_id):
    _ensure_finance_ready()
    member=get_object_or_404(Member,user=request.user,status="ACTIVE")
    activity=get_object_or_404(ContributionActivity,pk=activity_id,is_active=True)
    if not settings.PAYSTACK_SECRET_KEY:
        messages.error(request,"Online payment is not configured. You may use bank transfer or contact the Treasurer.")
        return redirect("my_finances")
    ref="KWL-"+uuid.uuid4().hex[:18].upper()
    amount=activity.minimum_amount
    months=1
    if request.method == "POST":
        try:
            months=int(request.POST.get("months_covered","1")) if activity.contribution_type=="DUES" else 1
            amount=Decimal(request.POST.get("amount", str(activity.minimum_amount * months)))
        except Exception: amount=Decimal("0")
    minimum_total=activity.minimum_amount * months
    if months<1 or months>60 or not amount.is_finite() or amount <= 0 or amount < minimum_total:
        messages.error(request,f"Enter a valid amount of at least ₦{minimum_total} for this contribution.")
        return redirect("my_finances")
    amount=amount.quantize(Decimal("0.01"))
    coverage_start=coverage_end=None
    if activity.contribution_type=="DUES":
        from calendar import monthrange
        from datetime import date
        coverage_start=_next_dues_period_start(member)
        idx=coverage_start.year*12+coverage_start.month-1+months-1; yy,mm0=divmod(idx,12); mm=mm0+1
        coverage_end=date(yy,mm,monthrange(yy,mm)[1])
    payment=Payment.objects.create(member=member,contribution_activity=activity,reference=ref,amount=amount,
        payer_name=member.full_name,payment_date=timezone.localdate(),payment_method="ONLINE",channel="PAYSTACK",
        months_covered=months,coverage_start=coverage_start,coverage_end=coverage_end)
    payload={"email":member.email or "payments@unibenalumni.example","amount":int(amount*100),"reference":ref,
        "callback_url":settings.PAYSTACK_CALLBACK_URL or request.build_absolute_uri("/payments/verify/")}
    try:
        response=requests.post("https://api.paystack.co/transaction/initialize",json=payload,
            headers={"Authorization":f"Bearer {settings.PAYSTACK_SECRET_KEY}"},timeout=30)
        data=response.json()
    except Exception as exc:
        payment.status="FAILED"; payment.gateway_response=str(exc); payment.save(update_fields=["status","gateway_response"])
        messages.error(request,"Unable to initialise online payment. Please try again or use bank transfer.")
        return redirect("my_finances")
    if response.ok and data.get("status"): return redirect(data["data"]["authorization_url"])
    payment.status="FAILED"; payment.gateway_response=str(data); payment.save(update_fields=["status","gateway_response"])
    messages.error(request,"Unable to initialise online payment."); return redirect("my_finances")

@login_required
def expenditure_record(request):
    _ensure_finance_ready()
    if not (_association_finance_manager(request.user) or request.user.groups.filter(name="Treasurer").exists()): raise PermissionDenied("Only authorised officers can record expenditure.")
    if request.method=="POST":
        try:
            amount=Decimal(request.POST.get("amount","")); exp_date=timezone.datetime.strptime(request.POST.get("expenditure_date"),"%Y-%m-%d").date()
            category=request.POST.get("category","").strip(); description=request.POST.get("description","").strip()
            year=int(request.POST.get("financial_year") or exp_date.year)
            method=request.POST.get("payment_method","BANK")
            if amount<=0 or not category or not description or method not in dict(Expenditure.PAYMENT_METHODS): raise ValueError
        except Exception:
            messages.error(request,"Enter a valid date, category, description and amount greater than zero."); return redirect("expenditure_record")
        Expenditure.objects.create(expenditure_date=exp_date,category=category,description=description,
            payee=request.POST.get("payee","").strip(),amount=amount,payment_method=method,
            reference=request.POST.get("reference","").strip(),evidence=request.FILES.get("evidence"),financial_year=year,recorded_by=request.user)
        AuditTrail.objects.create(actor=request.user,action="CREATE",model_name="Expenditure",description=f"Recorded {category} expenditure ₦{amount}")
        messages.success(request,"Expenditure recorded successfully."); return redirect("financial_update_dashboard" if _financial_dashboard_access(request.user) else "finance_reports")
    return render(request,"portal/expenditure_form.html",{"today":timezone.localdate(),"year":timezone.localdate().year})

@login_required
def financial_update_dashboard(request):
    _ensure_finance_ready()
    if not _financial_dashboard_access(request.user): raise PermissionDenied("The Financial Update Dashboard is restricted to the Chairman, Secretary and Financial Secretary.")
    from django.db.models import Sum as AggregateSum
    from_date=request.GET.get("from",""); to_date=request.GET.get("to","")
    year=int(request.GET.get("year") or timezone.localdate().year)
    opening=FinancialYearOpening.objects.filter(financial_year=year).first()
    income_qs=Payment.objects.filter(status__in=["SUCCESS","MANUAL"],paid_at__year=year).exclude(assessment__assessment_type="THRIFT")
    # Payments approved/recorded with no paid_at use their transaction creation date.
    income_fallback=Payment.objects.filter(status__in=["SUCCESS","MANUAL"],paid_at__isnull=True,created_at__year=year).exclude(assessment__assessment_type="THRIFT")
    income=(income_qs.aggregate(v=AggregateSum("amount"))["v"] or Decimal("0"))+(income_fallback.aggregate(v=AggregateSum("amount"))["v"] or Decimal("0"))
    expenses=Expenditure.objects.filter(financial_year=year)
    expense_total=expenses.aggregate(v=AggregateSum("amount"))["v"] or Decimal("0")
    opening_bank=opening.opening_bank_balance if opening else Decimal("0")
    opening_cash=opening.opening_cash_balance if opening else Decimal("0")
    # Receipts and expenditure are cash-basis entries; opening balances are shown separately.
    closing=opening_bank+opening_cash+income-expense_total
    if request.method=="POST" and request.POST.get("action")=="opening":
        if not (request.user.is_superuser or request.user.groups.filter(name="Financial Secretary").exists()):
            raise PermissionDenied("Only the Financial Secretary can update opening balances from this dashboard. The Treasurer may use Opening Balance Setup.")
        try:
            bank=Decimal(request.POST.get("opening_bank_balance","0")); cash=Decimal(request.POST.get("opening_cash_balance","0"))
            start=timezone.datetime.strptime(request.POST.get("opening_date"),"%Y-%m-%d").date()
            if bank<0 or cash<0: raise ValueError
            obj,_=FinancialYearOpening.objects.update_or_create(financial_year=year,defaults={"opening_bank_balance":bank,"opening_cash_balance":cash,"opening_date":start,"notes":request.POST.get("notes",""),"entered_by":request.user})
            AuditTrail.objects.create(actor=request.user,action="UPDATE",model_name="FinancialYearOpening",object_id=str(obj.pk),description=f"Opening balance set for {year}")
            messages.success(request,f"Opening balances for {year} saved."); return redirect(f"{request.path}?year={year}")
        except Exception:
            messages.error(request,"Enter valid non-negative opening balances and date.")
    context={"year":year,"opening":opening,"opening_bank":opening_bank,"opening_cash":opening_cash,"income":income,
        "expense_total":expense_total,"net_movement":income-expense_total,"closing":closing,"previous_year":year-1,"payments":Payment.objects.filter(Q(status__in=["SUCCESS","MANUAL"]) & (Q(paid_at__year=year) | Q(paid_at__isnull=True,created_at__year=year))).exclude(assessment__assessment_type="THRIFT").select_related("member","assessment","contribution_activity").order_by("-created_at")[:100],
        "expenses":expenses[:100],"can_enter_opening":request.user.is_superuser or request.user.groups.filter(name__in=["Financial Secretary","Treasurer"]).exists(),
        "activities":ContributionActivity.objects.filter(financial_year=year)}
    return render(request,"portal/financial_update_dashboard.html",context)

@login_required
def opening_balance_setup(request):
    _ensure_finance_ready()
    if not (request.user.is_superuser or request.user.groups.filter(name__in=["Financial Secretary", "Treasurer"]).exists()):
        raise PermissionDenied("Only the Financial Secretary or Treasurer can enter opening balances.")
    year=int(request.POST.get("financial_year") or request.GET.get("year") or timezone.localdate().year)
    opening=FinancialYearOpening.objects.filter(financial_year=year).first()
    if request.method=="POST":
        try:
            bank=Decimal(request.POST.get("opening_bank_balance","0")); cash=Decimal(request.POST.get("opening_cash_balance","0"))
            start=timezone.datetime.strptime(request.POST.get("opening_date"),"%Y-%m-%d").date()
            if bank<0 or cash<0: raise ValueError
            obj,_=FinancialYearOpening.objects.update_or_create(financial_year=year,defaults={"opening_bank_balance":bank,"opening_cash_balance":cash,"opening_date":start,"notes":request.POST.get("notes",""),"entered_by":request.user})
            AuditTrail.objects.create(actor=request.user,action="UPDATE",model_name="FinancialYearOpening",object_id=str(obj.pk),description=f"Opening balances set for {year}")
            messages.success(request,f"Opening balances for {year} saved."); return redirect(f"{request.path}?year={year}")
        except Exception:
            messages.error(request,"Enter valid non-negative opening balances and date.")
    return render(request,"portal/opening_balance_setup.html",{"year":year,"opening":opening})

@login_required
def annual_contribution_report(request):
    _ensure_finance_ready()
    if not _association_finance_manager(request.user): raise PermissionDenied
    year=int(request.GET.get("year") or timezone.localdate().year-1)
    activities=list(ContributionActivity.objects.filter(financial_year=year).order_by("activity_date","id"))
    members=list(Member.objects.filter(status="ACTIVE").order_by("surname","first_name","full_name"))
    paid={}
    for p in Payment.objects.filter(contribution_activity__in=activities,status__in=["SUCCESS","MANUAL"]):
        paid.setdefault((p.member_id,p.contribution_activity_id),Decimal("0.00"))
        paid[(p.member_id,p.contribution_activity_id)] += p.amount
    matrix=[]
    for member in members:
        cells=[]; member_total=Decimal("0.00"); contributed=0
        for activity in activities:
            amount=paid.get((member.pk,activity.pk)); cells.append(amount)
            if amount is not None: member_total+=amount; contributed+=1
        matrix.append({"member":member,"cells":cells,"total":member_total,"contributed":contributed,"defaulted":len(activities)-contributed})
    totals={"amount":sum((r["total"] for r in matrix),Decimal("0.00")),"contributed":sum(r["contributed"] for r in matrix),"defaulted":sum(r["defaulted"] for r in matrix)}
    return render(request,"portal/annual_contribution_report.html",{"year":year,"activities":activities,"matrix":matrix,"totals":totals,"generated_on":timezone.localdate()})

@login_required
def annual_contribution_report_export(request):
    _ensure_finance_ready()
    if not _association_finance_manager(request.user): raise PermissionDenied
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    year=int(request.GET.get("year") or timezone.localdate().year-1)
    activities=list(ContributionActivity.objects.filter(financial_year=year).order_by("activity_date","id"))
    payments={}
    for p in Payment.objects.filter(contribution_activity__in=activities,status__in=["SUCCESS","MANUAL"]):
        payments.setdefault((p.member_id,p.contribution_activity_id),Decimal("0.00"))
        payments[(p.member_id,p.contribution_activity_id)] += p.amount
    wb=Workbook(); ws=wb.active; ws.title="Annual Register"
    ws.append(["UNIBEN ALUMNI ASSOCIATION – KWALE BRANCH"]); ws.append([f"Annual Contribution Register – {year}"])
    ws.append(["Membership No.","Member Name"]+[a.title for a in activities]+["Total Contributed (NGN)","No. Contributed","No. Defaulted"])
    for member in Member.objects.filter(status="ACTIVE").order_by("surname","first_name","full_name"):
        row=[member.membership_no,member.full_name]; total=Decimal("0"); count=0
        for activity in activities:
            amount=payments.get((member.pk,activity.pk))
            row.append(float(amount) if amount is not None else "X")
            if amount is not None: total+=amount; count+=1
        row += [float(total),count,len(activities)-count]; ws.append(row)
    total_amount=Decimal("0.00"); total_contributed=0; total_defaulted=0
    for member in Member.objects.filter(status="ACTIVE"):
        member_paid=[payments.get((member.pk,a.pk)) for a in activities]
        total_amount += sum((v for v in member_paid if v is not None), Decimal("0.00"))
        total_contributed += sum(1 for v in member_paid if v is not None)
        total_defaulted += sum(1 for v in member_paid if v is None)
    ws.append([]); ws.append(["TOTALS", "", *([""] * len(activities)), float(total_amount), total_contributed, total_defaulted])
    for cell in ws[1]: cell.font=Font(bold=True,color="FFFFFF",size=14); cell.fill=PatternFill("solid",fgColor="35105F")
    for cell in ws[3]: cell.font=Font(bold=True,color="FFFFFF"); cell.fill=PatternFill("solid",fgColor="512080")
    for col in ws.columns: ws.column_dimensions[get_column_letter(col[0].column)].width=min(max(max(len(str(c.value or "")) for c in col)+2,14),36)
    ws.freeze_panes="C4"; ws.auto_filter.ref=f"A3:{get_column_letter(ws.max_column)}{ws.max_row}"
    response=HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"]=f'attachment; filename="annual_contribution_register_{year}.xlsx"'; wb.save(response); return response


# ============================ THRIFT MANAGEMENT ============================
from datetime import date
from calendar import monthrange
from django.db.models import Sum as DbSum
from django.contrib.auth.models import Group

def _thrift_committee(user):
    # System administrators do not need a separate committee appointment.
    return bool(user.is_authenticated and (
        _is_system_admin(user) or
        ThriftCommitteeMember.objects.filter(user=user, active=True).exists()
    ))

def _thrift_role(user, role):
    # Admin/Superuser can perform every committee action, including approvals.
    return _is_system_admin(user) or (
        _thrift_committee(user) and
        ThriftCommitteeMember.objects.filter(user=user, active=True, role=role).exists()
    )

def _thrift_association_admin(user):
    return bool(user.is_authenticated and (
        _is_system_admin(user) or
        user.groups.filter(name__in=["Chairman","Secretary"]).exists()
    ))

def _thrift_access(user):
    return _thrift_committee(user)

def _thrift_require_team(user):
    if not _thrift_access(user):
        raise PermissionDenied("This area is restricted to active Thrift Management Team members.")

def _thrift_settings():
    obj = ThriftSettings.objects.order_by("-updated_at").first()
    if not obj: obj = ThriftSettings.objects.create()
    return obj

def _next_month(year, month):
    return (year + 1, 1) if month == 12 else (year, month + 1)

def _thrift_monthly_required(member, year, month):
    effective=date(year,month,1)
    rate=member.contribution_rates.filter(effective_from__lte=effective).order_by("-effective_from").first()
    return rate.monthly_amount if rate else (member.monthly_amount or member.proposed_monthly_amount)

def _allocate_thrift_payment(payment):
    """Allocate to the earliest unpaid or part-paid month from membership start, then forward."""
    member=payment.member
    if (member.monthly_amount or member.proposed_monthly_amount)<=0: return
    cursor=date(member.joined_on.year,member.joined_on.month,1)
    remaining=payment.amount
    for _ in range(1200):
        if remaining<=0: break
        monthly=_thrift_monthly_required(member,cursor.year,cursor.month)
        already=member.month_allocations.filter(year=cursor.year,month=cursor.month).aggregate(v=Sum("amount"))["v"] or Decimal("0")
        balance=max(Decimal("0"),monthly-already)
        if balance:
            part=min(balance,remaining)
            ThriftMonthAllocation.objects.create(member=member,payment=payment,year=cursor.year,month=cursor.month,amount=part)
            remaining-=part
        yy,mm=_next_month(cursor.year,cursor.month); cursor=date(yy,mm,1)

@login_required
def thrift_join(request):
    _ensure_thrift_finance_schema()
    if request.method == "POST":
        linked=Member.objects.filter(user=request.user,status="ACTIVE").first()
        existing=ThriftMember.objects.filter(Q(association_member=linked)|Q(portal_user=request.user)).first() if linked else ThriftMember.objects.filter(portal_user=request.user).first()
        if request.POST.get("action") == "update_details":
            if not existing or existing.status != "ACTIVE":
                messages.error(request, "Only an approved thrift member can update registered details.")
                return redirect("thrift_join")
            old = {"phone": existing.phone, "bank_name": existing.bank_name, "account_name": existing.account_name, "account_number": existing.account_number}
            phone=request.POST.get("phone", "").strip(); bank=request.POST.get("bank_name", "").strip()
            account_name=request.POST.get("account_name", "").strip(); account_number=request.POST.get("account_number", "").strip()
            if not all((phone, bank, account_name, account_number)):
                messages.error(request, "Complete the phone number and all bank account details.")
                return redirect("thrift_join")
            existing.phone=phone; existing.bank_name=bank; existing.account_name=account_name; existing.account_number=account_number
            existing.save(update_fields=["phone", "bank_name", "account_name", "account_number"])
            AuditTrail.objects.create(actor=request.user, action="UPDATE", model_name="ThriftMember", object_id=str(existing.pk), description=f"Updated thrift registration/bank details for {existing.full_name}; previous details: {old}; new details: {{'phone': phone, 'bank_name': bank, 'account_name': account_name, 'account_number': account_number}}.")
            messages.success(request, "Your thrift registration and bank details have been updated. Previous payment records remain unchanged.")
            return redirect("thrift_join")
        active_fy=ThriftFinancialYear.objects.filter(status="OPEN").order_by("-year").first()
        if active_fy is None and existing and existing.status == "ACTIVE":
            messages.error(request, "The thrift financial year is closed. The Committee must open the next financial year before contribution changes can be submitted.")
            return redirect("thrift_join")
        try:
            amount=Decimal(request.POST.get("proposed_monthly_amount","0"))
            if amount <= 0 or amount % _thrift_settings().fixed_share_amount != 0: raise ValueError()
        except Exception:
            messages.error(request,"Enter a positive contribution that is an exact multiple of the fixed share amount.")
            return redirect("thrift_join")
        linked=Member.objects.filter(user=request.user,status="ACTIVE").first()
        existing=ThriftMember.objects.filter(Q(association_member=linked)|Q(portal_user=request.user)).first() if linked else ThriftMember.objects.filter(portal_user=request.user).first()
        if existing:
            if existing.status != "ACTIVE":
                messages.error(request,"Your thrift registration is still awaiting approval. You cannot submit a contribution change until it is approved.")
                return redirect("dashboard")
            settings_obj = _thrift_settings()
            today = timezone.localdate()
            if today.month > settings_obj.contribution_change_cutoff_month:
                cutoff_name = date(today.year, settings_obj.contribution_change_cutoff_month, 1).strftime("%B")
                messages.error(request, f"The deadline for changing your proposed contribution ({cutoff_name}) has passed. You may submit a change again during the next contribution-change window.")
                return redirect("dashboard")
            if amount == (existing.monthly_amount or existing.proposed_monthly_amount):
                messages.info(request,"The amount entered is already your current approved monthly contribution.")
                return redirect("dashboard")
            if not existing.portal_user_id: existing.portal_user=request.user
            existing.proposed_monthly_amount=amount; existing.amount_change_pending=True; existing.save()
            messages.success(request,"Your proposed contribution change has been submitted for approval. Your existing approved contribution remains in force until approval.")
            return redirect("dashboard")
        ThriftMember.objects.create(association_member=linked,portal_user=request.user,
            full_name=request.POST.get("full_name","").strip() or (linked.full_name if linked else request.user.get_full_name()),
            phone=request.POST.get("phone","").strip() or (linked.phone if linked else ""),
            bank_name=request.POST.get("bank_name","").strip(),
            account_name=request.POST.get("account_name","").strip() or (linked.full_name if linked else request.user.get_full_name() or request.user.get_username()),
            account_number=request.POST.get("account_number","").strip(),
            proposed_monthly_amount=amount,status="PENDING")
        messages.success(request,"Thrift registration submitted successfully. It is awaiting approval by an authorised Thrift Committee member or Admin. The approval notice and status will appear on your dashboard.")
        return redirect("dashboard")
    linked=Member.objects.filter(user=request.user,status="ACTIVE").first()
    thrift_member=ThriftMember.objects.filter(Q(association_member=linked)|Q(portal_user=request.user)).first() if linked else ThriftMember.objects.filter(portal_user=request.user).first()
    account_name = (
        (getattr(thrift_member, "account_name", "") or "").strip()
        or (getattr(linked, "full_name", "") or "").strip()
        or request.user.get_full_name().strip()
        or request.user.get_username()
    )
    settings_obj = _thrift_settings()
    cutoff_name = date(timezone.localdate().year, settings_obj.contribution_change_cutoff_month, 1).strftime("%B")
    return render(request,"portal/thrift_join.html",{
        "member": linked,
        "thrift_member": thrift_member,
        "account_name": account_name,
        "contribution_cutoff_name": cutoff_name,
    })

def _second_sunday(year, month):
    first=date(year,month,1)
    first_sunday=1+((6-first.weekday())%7)
    return date(year,month,first_sunday+7)

def _process_thrift_monthly_snapshots():
    today=timezone.localdate()
    for loan in ThriftLoan.objects.filter(status="ACTIVE"):
        cursor=loan.last_interest_date
        # Accrue once at each month's second Sunday, never twice for the same date.
        for _ in range(240):
            due=_second_sunday(cursor.year,cursor.month)
            if due<=cursor:
                yy,mm=_next_month(cursor.year,cursor.month); due=_second_sunday(yy,mm)
            if due>today: break
            if loan.interest_due>0:
                loan.principal_balance+=loan.interest_due
                loan.interest_due=Decimal("0")
            loan.interest_due=(loan.principal_balance*loan.interest_rate_monthly/Decimal("100")).quantize(Decimal("0.01"))
            loan.last_interest_date=due
            loan.save(update_fields=["principal_balance","interest_due","last_interest_date"])
            ThriftLoanSnapshot.objects.update_or_create(loan=loan,snapshot_date=due,defaults={
                "principal_balance":loan.principal_balance,"interest_due":loan.interest_due,
                "total_outstanding":loan.total_outstanding})
            cursor=due

@login_required
def thrift_dashboard(request):
    _ensure_thrift_finance_schema()
    _ensure_collection_bank_schema()
    _thrift_require_team(request.user)
    _process_thrift_monthly_snapshots()
    settings_obj=_thrift_settings()
    current_year=timezone.localdate().year
    financial_year=ThriftFinancialYear.objects.filter(status="OPEN").order_by("-year").first()
    if financial_year is None:
        financial_year, _ = ThriftFinancialYear.objects.get_or_create(year=current_year, defaults={"opened_by": request.user})
    if request.method=="POST":
        action=request.POST.get("action")
        if action == "close_financial_year":
            if not (_thrift_role(request.user, "CHAIRMAN") or _thrift_role(request.user, "SECRETARY")):
                raise PermissionDenied("Only the Thrift Committee Chairman or Secretary can confirm financial-year closure.")
            year_obj=get_object_or_404(ThriftFinancialYear, pk=request.POST.get("financial_year_id"), status="OPEN")
            if not ThriftDividendRun.objects.filter(year=year_obj.year).exists():
                messages.error(request, "Compute and generate the year's dividend schedule before closing the financial year.")
                return redirect("thrift_dashboard")
            if _thrift_role(request.user, "CHAIRMAN"):
                year_obj.chairman_closed_by=request.user
            elif _thrift_role(request.user, "SECRETARY"):
                year_obj.secretary_closed_by=request.user
            if year_obj.chairman_closed_by_id and year_obj.secretary_closed_by_id:
                if year_obj.chairman_closed_by_id == year_obj.secretary_closed_by_id and not _is_system_admin(request.user):
                    messages.error(request, "The Chairman and Secretary confirmations must be made by two different accounts.")
                    return redirect("thrift_dashboard")
                year_obj.status="CLOSED"; year_obj.closed_at=timezone.now()
                AuditTrail.objects.create(actor=request.user, action="CLOSE", model_name="ThriftFinancialYear", object_id=str(year_obj.pk), description=f"Thrift financial year {year_obj.year} closed after Chairman and Secretary confirmations. Historical transactions retained; outstanding loans remain open for repayment.")
                messages.success(request, f"Financial year {year_obj.year} is now CLOSED. Historical transactions and outstanding loans have been retained.")
            else:
                messages.success(request, "Your closure confirmation has been recorded. The other officer must also confirm before the year is closed.")
            year_obj.save()
            return redirect("thrift_dashboard")
        elif action == "open_financial_year":
            if not (_thrift_role(request.user, "CHAIRMAN") or _thrift_role(request.user, "SECRETARY")):
                raise PermissionDenied("Only the Thrift Committee Chairman or Secretary can open a financial year.")
            previous=ThriftFinancialYear.objects.order_by("-year").first()
            if previous and previous.status != "CLOSED":
                messages.error(request, "Close the current financial year before opening another one.")
                return redirect("thrift_dashboard")
            next_year=(previous.year + 1) if previous else current_year
            opened, created=ThriftFinancialYear.objects.get_or_create(year=next_year, defaults={"status":"OPEN", "opened_by":request.user})
            if not created and opened.status != "OPEN":
                messages.error(request, "That financial year is already closed and cannot be reopened. Contact the system administrator for a formal correction.")
            else:
                opened.opened_by=request.user; opened.opened_at=timezone.now(); opened.save()
                AuditTrail.objects.create(actor=request.user, action="OPEN", model_name="ThriftFinancialYear", object_id=str(opened.pk), description=f"Opened thrift financial year {opened.year}. Existing outstanding loans remain available for repayment.")
                messages.success(request, f"Financial year {opened.year} is now OPEN. Outstanding loans have been carried forward automatically.")
            return redirect("thrift_dashboard")
        if financial_year.status == "CLOSED" and action not in ("close_financial_year", "open_financial_year"):
            messages.error(request, f"Financial year {financial_year.year} is closed. Open the next financial year before recording or approving transactions. Outstanding loans are retained and can be repaid once the new year is open.")
            return redirect("thrift_dashboard")
        if action=="settings":
            try:
                unit=Decimal(request.POST.get("fixed_share_amount","0"))
                cutoff=int(request.POST.get("cutoff_month","0"))
                contribution_cutoff=int(request.POST.get("contribution_change_cutoff_month","0"))
                pct=Decimal(request.POST.get("dividend_admin_commission_percent","0"))
                ma=Decimal(request.POST.get("member_admin_fee_percent","0")); na=Decimal(request.POST.get("nonmember_admin_fee_percent","0"))
                mi=Decimal(request.POST.get("member_interest_percent","0")); ni=Decimal(request.POST.get("nonmember_interest_percent","0"))
                if unit<=0 or not 1<=cutoff<=12 or not 1<=contribution_cutoff<=12 or any(x<0 or x>100 for x in (pct,ma,na,mi,ni)): raise ValueError()
                for thrift_member in ThriftMember.objects.filter(status="ACTIVE"):
                    if (thrift_member.monthly_amount or Decimal("0")) % unit != 0: raise ValueError()
                settings_obj.fixed_share_amount=unit; settings_obj.cutoff_month=cutoff
                settings_obj.contribution_change_cutoff_month=contribution_cutoff
                settings_obj.dividend_admin_commission_percent=pct
                settings_obj.member_admin_fee_percent=ma; settings_obj.nonmember_admin_fee_percent=na
                settings_obj.member_interest_percent=mi; settings_obj.nonmember_interest_percent=ni
                settings_obj.updated_by=request.user
                settings_obj.save()
                AuditTrail.objects.create(actor=request.user,action="UPDATE",model_name="ThriftSettings",object_id=str(settings_obj.pk),description="Updated thrift share, dividend cutoff, contribution-change cutoff, commission and loan rates.")
                messages.success(request,"Thrift settings updated.")
            except Exception: messages.error(request,"Enter a positive share value, both cutoff months 1–12 and commission percentage 0–100.")
        elif action=="approve_member":
            if not _thrift_committee(request.user):
                raise PermissionDenied("Only an authorised Thrift Committee member or Admin can approve a thrift registration or contribution change.")
            obj=get_object_or_404(ThriftMember,pk=request.POST.get("member_id"))
            is_change=obj.amount_change_pending
            obj.monthly_amount=obj.proposed_monthly_amount; obj.status="ACTIVE"; obj.amount_change_pending=False; obj.approved_by=request.user
            obj.approved_at=timezone.now(); obj.save()
            effective_month=timezone.localdate().replace(day=1) if is_change else obj.joined_on.replace(day=1)
            ThriftContributionRate.objects.update_or_create(member=obj,effective_from=effective_month,
                defaults={"monthly_amount":obj.monthly_amount,"approved_by":request.user})
            AuditTrail.objects.create(actor=request.user,action="APPROVE",model_name="ThriftMember",object_id=str(obj.pk),description=f"Approved thrift membership/contribution for {obj.full_name}.")
            messages.success(request,f"{obj.full_name}'s thrift membership/contribution has been approved.")
        elif action=="reject_member":
            if not _thrift_committee(request.user): raise PermissionDenied
            obj=get_object_or_404(ThriftMember,pk=request.POST.get("member_id")); obj.status="INACTIVE"; obj.save()
            messages.warning(request,"Thrift registration declined.")
        elif action=="record_payment":
            member=get_object_or_404(ThriftMember,pk=request.POST.get("member_id"),status="ACTIVE")
            try:
                amount=Decimal(request.POST.get("amount","0")); paid_on=date.fromisoformat(request.POST.get("payment_date"))
                if amount<=0: raise ValueError()
            except Exception:
                messages.error(request,"Enter a valid payment amount and date."); return redirect("thrift_dashboard")
            method=request.POST.get("method","CASH")
            if method not in ("ONLINE","BANK","CASH"): raise PermissionDenied
            ref_text=request.POST.get("reference","").strip()
            message_text=request.POST.get("transaction_message","").strip()
            evidence_file=request.FILES.get("evidence")
            if method in ("ONLINE","BANK") and not (ref_text or message_text or evidence_file):
                messages.error(request,"For online or bank/transfer entries, provide a transaction reference, alert message or receipt evidence.")
                return redirect("thrift_dashboard")
            payment=ThriftPayment.objects.create(member=member,amount=amount,payment_date=paid_on,method=method,
                reference=ref_text,transaction_message=message_text,
                evidence=evidence_file,created_by=request.user,
                status="APPROVED" if method=="CASH" else "PENDING")
            if method=="CASH": _allocate_thrift_payment(payment)
            AuditTrail.objects.create(actor=request.user,action="CREATE",model_name="ThriftPayment",object_id=str(payment.pk),description=f"Recorded thrift {method} payment of {amount} for {member.full_name}.")
            messages.success(request,"Cash payment recorded." if method=="CASH" else "Payment evidence submitted. Both the Thrift Committee Chairman and Secretary must approve it.")
        elif action=="approve_payment":
            payment=get_object_or_404(ThriftPayment,pk=request.POST.get("payment_id"),status="PENDING")
            if _is_system_admin(request.user):
                payment.chairman_approved = True; payment.chairman_approved_by = request.user
                payment.secretary_approved = True; payment.secretary_approved_by = request.user
            elif _thrift_role(request.user,"CHAIRMAN"):
                payment.chairman_approved=True; payment.chairman_approved_by=request.user
            elif _thrift_role(request.user,"SECRETARY"):
                payment.secretary_approved=True; payment.secretary_approved_by=request.user
            else: raise PermissionDenied("Only the committee Chairman, Secretary, Admin or Superuser can approve bank/online payment evidence.")
            if payment.chairman_approved and payment.secretary_approved:
                payment.status="APPROVED"; payment.paid_at=timezone.now(); _allocate_thrift_payment(payment)
            payment.save()
            committee_actor = ThriftCommitteeMember.objects.filter(user=request.user, active=True).first()
            approver_label = committee_actor.get_role_display() if committee_actor else ("Admin" if _is_system_admin(request.user) else "Superuser")
            AuditTrail.objects.create(actor=request.user,action="APPROVE",model_name="ThriftPayment",object_id=str(payment.pk),description=f"Recorded {approver_label} approval for thrift payment {payment.pk}.")
            messages.success(request,"Your approval has been recorded.")
        elif action=="approve_loan_repayment":
            repayment=get_object_or_404(ThriftLoanRepayment,pk=request.POST.get("repayment_id"),status="PENDING")
            if _is_system_admin(request.user):
                repayment.chairman_approved = True
                repayment.secretary_approved = True
            elif _thrift_role(request.user,"CHAIRMAN"):
                repayment.chairman_approved=True
            elif _thrift_role(request.user,"SECRETARY"):
                repayment.secretary_approved=True
            else:
                raise PermissionDenied("Only the Thrift Committee Chairman, Secretary, Admin or Superuser can approve loan repayments.")
            if repayment.chairman_approved and repayment.secretary_approved:
                repayment.status="APPROVED"; repayment.paid_at=timezone.now()
                loan=repayment.loan
                loan.principal_balance=max(Decimal("0"), loan.principal_balance-repayment.principal_paid)
                loan.interest_due=max(Decimal("0"), loan.interest_due-repayment.interest_paid)
                if loan.principal_balance==0 and loan.interest_due==0: loan.status="PAID"
                loan.save()
            repayment.save()
            messages.success(request,"Loan repayment approval recorded. The receipt is available after both approvals.")
        elif action=="record_loan":
            is_member=request.POST.get("is_member")=="yes"
            try:
                principal=Decimal(request.POST.get("principal","0"))
                rate=Decimal(request.POST.get("interest_rate","0"))
                fee_rate=Decimal(request.POST.get("admin_fee_rate","0"))
                if principal<=0: raise ValueError()
            except Exception:
                messages.error(request,"Enter valid loan, interest and admin fee values."); return redirect("thrift_dashboard")
            linked=get_object_or_404(ThriftMember,pk=request.POST.get("thrift_member_id"),status="ACTIVE") if is_member else None
            name=linked.full_name if linked else request.POST.get("borrower_name","").strip()
            if not name: messages.error(request,"Enter the non-member borrower name."); return redirect("thrift_dashboard")
            surety_required=request.POST.get("surety_required") == "yes"
            surety_count_raw=request.POST.get("surety_count","0")
            try: surety_count=int(surety_count_raw)
            except (TypeError, ValueError): surety_count=0
            surety_ids=[value for value in request.POST.getlist("surety_member_ids") if value]
            if surety_required and surety_count not in (1,2):
                messages.error(request,"Select whether one or two registered members must stand as surety."); return redirect("thrift_dashboard")
            if surety_required and len(set(surety_ids)) != surety_count:
                messages.error(request,f"Select exactly {surety_count} different registered member(s) as surety."); return redirect("thrift_dashboard")
            sureties=list(Member.objects.filter(pk__in=surety_ids,status="ACTIVE"))
            if surety_required and len(sureties) != surety_count:
                messages.error(request,"One or more selected sureties are not active registered members."); return redirect("thrift_dashboard")
            if linked and any(x.pk == linked.association_member_id for x in sureties):
                messages.error(request,"The borrower cannot stand as their own surety."); return redirect("thrift_dashboard")
            rate=settings_obj.member_interest_percent if is_member else settings_obj.nonmember_interest_percent
            fee_rate=settings_obj.member_admin_fee_percent if is_member else settings_obj.nonmember_admin_fee_percent
            fee=principal*fee_rate/Decimal("100")
            borrower_user = None
            if not is_member and request.POST.get("borrower_user_id"):
                borrower_user = User.objects.filter(pk=request.POST.get("borrower_user_id"), is_active=True).first()
                if not borrower_user:
                    messages.error(request,"Select a valid active portal account for the non-member borrower.")
                    return redirect("thrift_dashboard")
            new_loan=ThriftLoan.objects.create(borrower_name=name,member=linked,is_member=is_member,borrower_user=borrower_user,principal_original=principal,
                principal_balance=principal,interest_rate_monthly=rate,admin_fee_rate=fee_rate,admin_fee_amount=fee,
                created_by=request.user)
            for surety_member in sureties:
                ThriftLoanSurety.objects.create(loan=new_loan,member=surety_member)
            AuditTrail.objects.create(actor=request.user,action="CREATE",model_name="ThriftLoan",object_id=str(new_loan.pk),description=f"Recorded loan for {name}; admin fee {fee}.")
            messages.success(request,f"Loan recorded. Administrative fee: ₦{fee:,.2f}.")
        elif action=="repayment":
            loan=get_object_or_404(ThriftLoan,pk=request.POST.get("loan_id"),status="ACTIVE")
            try:
                pp=Decimal(request.POST.get("principal_paid","0")); ip=Decimal(request.POST.get("interest_paid","0"))
                paid_on=date.fromisoformat(request.POST.get("paid_on"))
                if pp<0 or ip<0 or pp>loan.principal_balance or ip>loan.interest_due or (pp+ip)<=0: raise ValueError()
            except Exception:
                messages.error(request,"Principal and interest payments must be valid and cannot exceed their balances."); return redirect("thrift_dashboard")
            repayment=ThriftLoanRepayment.objects.create(loan=loan,paid_on=paid_on,
                principal_paid=pp,interest_paid=ip,reference=request.POST.get("reference","") or None,recorded_by=request.user,
                payment_method="CASH",status="APPROVED",payer_name=loan.borrower_name,paid_at=timezone.now())
            loan.principal_balance-=pp; loan.interest_due-=ip
            if loan.principal_balance==0 and loan.interest_due==0: loan.status="PAID"
            loan.save()
            AuditTrail.objects.create(actor=request.user,action="CREATE",model_name="ThriftLoanRepayment",object_id=str(repayment.pk),description=f"Loan repayment for {loan.borrower_name}: principal {pp}, interest {ip}.")
            messages.success(request,"Loan repayment recorded.")
        elif action=="record_income":
            try:
                income_date=date.fromisoformat(request.POST.get("income_date"))
                amount=Decimal(request.POST.get("income_amount","0"))
                source=request.POST.get("income_source","").strip()
                if amount<=0 or not source: raise ValueError()
            except Exception:
                messages.error(request,"Enter a valid income date, source and amount."); return redirect("thrift_dashboard")
            income_item=ThriftOtherIncome.objects.create(income_date=income_date,source=source,amount=amount,
                reference=request.POST.get("income_reference","").strip(),notes=request.POST.get("income_notes","").strip(),recorded_by=request.user)
            AuditTrail.objects.create(actor=request.user,action="CREATE",model_name="ThriftOtherIncome",object_id=str(income_item.pk),description=f"Recorded thrift other income: {source}, {amount}.")
            messages.success(request,"Other thrift income recorded and included in the relevant year's dividend computation.")
        elif action=="dividend":
            try:
                year=int(request.POST.get("year"))
                expenditure=Decimal(request.POST.get("total_expenditure","0")); additional=Decimal(request.POST.get("additional_income","0"))
                requested_commission=Decimal(request.POST.get("admin_commission_amount","0"))
                if min(expenditure,additional,requested_commission)<0: raise ValueError()
            except Exception:
                messages.error(request,"Enter a valid year and non-negative expenditure, additional income and commission."); return redirect("thrift_dashboard")
            income=ThriftOtherIncome.objects.filter(income_date__year=year).aggregate(v=Sum("amount"))["v"] or Decimal("0")
            admin_fees=ThriftLoan.objects.filter(disbursed_on__year=year).aggregate(v=Sum("admin_fee_amount"))["v"] or Decimal("0")
            interest=ThriftLoanRepayment.objects.filter(paid_on__year=year).aggregate(v=Sum("interest_paid"))["v"] or Decimal("0")
            gross=income+admin_fees+interest+additional
            cap=gross*settings_obj.dividend_admin_commission_percent/Decimal("100")
            if requested_commission>cap:
                messages.error(request,f"Admin commission cannot exceed ₦{cap:,.2f} ({settings_obj.dividend_admin_commission_percent}% of income)."); return redirect("thrift_dashboard")
            distributable=gross-expenditure-requested_commission
            if distributable<0: messages.error(request,"Expenditure and commission exceed total income."); return redirect("thrift_dashboard")
            cutoff=settings_obj.cutoff_month
            eligible=[]
            all_members=list(ThriftMember.objects.filter(status="ACTIVE"))
            for tm in all_members:
                month_totals={row["month"]:row["total"] for row in tm.month_allocations.filter(year=year,month__lte=cutoff).values("month").annotate(total=Sum("amount"))}
                paid_months={month for month in range(1,cutoff+1)
                    if month_totals.get(month,Decimal("0")) >= _thrift_monthly_required(tm,year,month)}
                qualifies=len(paid_months)>=cutoff
                shares=Decimal(tm.number_of_shares) if qualifies else Decimal("0")
                if qualifies: eligible.append((tm,shares))
            total_shares=sum((shares for _,shares in eligible),Decimal("0"))
            if total_shares<=0:
                messages.error(request,"No members meet the dividend cut-off requirements for this year. No dividend schedule was created.")
                return redirect("thrift_dashboard")
            per_share=distributable/total_shares
            run=ThriftDividendRun.objects.create(year=year,total_income=income,total_admin_fees=admin_fees,total_interest=interest,
                total_expenditure=expenditure,admin_commission_percent=settings_obj.dividend_admin_commission_percent,
                admin_commission_cap=cap,admin_commission_taken=requested_commission,additional_income=additional,
                distributable_income=distributable,total_shares=total_shares,dividend_per_share=per_share,created_by=request.user)
            eligible_map={tm.pk:shares for tm,shares in eligible}
            for tm in all_members:
                shares=eligible_map.get(tm.pk,Decimal("0"))
                ThriftDividendLine.objects.create(run=run,member=tm,shares=shares,
                    amount=(per_share*shares).quantize(Decimal("0.01")),eligible=bool(shares))
            AuditTrail.objects.create(actor=request.user,action="CREATE",model_name="ThriftDividendRun",object_id=str(run.pk),description=f"Dividend run {year}; distributable {distributable}; eligible shares {total_shares}.")
            messages.success(request,f"Dividend schedule generated. Eligible shares: {total_shares}; dividend per share: ₦{per_share:,.4f}.")
        return redirect("thrift_dashboard")
    members=ThriftMember.objects.all().prefetch_related("month_allocations")
    pending_members=members.filter(Q(status="PENDING")|Q(amount_change_pending=True))
    pending_payments=ThriftPayment.objects.filter(status="PENDING").select_related("member").order_by("payment_date","id")
    loans=ThriftLoan.objects.all().select_related("member")
    active_loans=loans.filter(status="ACTIVE")
    dividend_year=int(request.GET.get("year") or financial_year.year)
    computed_income=ThriftOtherIncome.objects.filter(income_date__year=dividend_year).aggregate(v=Sum("amount"))["v"] or Decimal("0")
    computed_admin_fees=ThriftLoan.objects.filter(disbursed_on__year=dividend_year).aggregate(v=Sum("admin_fee_amount"))["v"] or Decimal("0")
    computed_interest=ThriftLoanRepayment.objects.filter(paid_on__year=dividend_year,status="APPROVED").aggregate(v=Sum("interest_paid"))["v"] or Decimal("0")
    return render(request,"portal/thrift_dashboard.html",{
        "settings_obj":settings_obj,"members":members,"pending_members":pending_members,
        "can_review_thrift_registrations": True,
        "registered_members":Member.objects.filter(status="ACTIVE").order_by("full_name"),
        "borrower_portal_users":User.objects.filter(is_active=True, is_superuser=False).order_by("first_name","last_name","username"),
        "pending_payments":pending_payments,"payments":ThriftPayment.objects.filter(payment_date__year=financial_year.year).select_related("member")[:100],
        "pending_loan_repayments":ThriftLoanRepayment.objects.filter(status="PENDING").select_related("loan")[:100],
        "loans":loans,"active_loans":active_loans,"thrift_members":members.filter(status="ACTIVE"),
        "dividend_runs":ThriftDividendRun.objects.order_by("-created_at")[:20],
        "income_items":ThriftOtherIncome.objects.filter(income_date__year=financial_year.year).order_by("-income_date","-id")[:100],
        "loan_admin_fee_accounts": _visible_collection_accounts("THRIFT", "LOAN_ADMIN_FEE"),
        "dividend_year":dividend_year,"computed_income":computed_income,
        "computed_admin_fees":computed_admin_fees,"computed_interest":computed_interest,
        "is_thrift_chairman":_thrift_role(request.user,"CHAIRMAN"),
        "is_thrift_secretary":_thrift_role(request.user,"SECRETARY"),
        "can_publish_thrift_announcement": bool(
            _thrift_role(request.user, "CHAIRMAN") or _thrift_role(request.user, "SECRETARY")
        ),
        "can_manage_committee":_thrift_association_admin(request.user),
        "is_thrift_committee_member":ThriftCommitteeMember.objects.filter(user=request.user, active=True).exists(),
        "today":timezone.localdate(),
        "financial_year": financial_year,
        "financial_years": ThriftFinancialYear.objects.order_by("-year"),
        "can_manage_financial_year": (_thrift_role(request.user, "CHAIRMAN") or _thrift_role(request.user, "SECRETARY")),
    })

@login_required
def thrift_committee_manage(request):
    # Only active Thrift Committee members and Association administrators can
    # create committee logins; only Association Admin/Chairman/Secretary appoint.
    is_team_member = _thrift_committee(request.user)
    is_association_admin = _thrift_association_admin(request.user)
    if not (is_team_member or is_association_admin):
        raise PermissionDenied("Only active Thrift Management Committee members can create committee logins.")

    if request.method == "POST":
        action = request.POST.get("action", "appoint")

        if action == "create_committee_login":
            from django.contrib.auth.models import User
            from django.contrib.auth.password_validation import validate_password
            from django.core.exceptions import ValidationError

            appointment_id = request.POST.get("appointment_id", "").strip()
            appointment = ThriftCommitteeMember.objects.select_related(
                "thrift_member", "thrift_member__association_member"
            ).filter(
                pk=appointment_id,
                thrift_member__isnull=False,
                thrift_member__status="ACTIVE",
                active=True,
            ).first()
            thrift_person = appointment.thrift_member if appointment else None
            assoc_member = thrift_person.association_member if thrift_person else None
            full_name = (thrift_person.full_name if thrift_person else "").strip()
            name_parts = full_name.split()
            first_name = (assoc_member.first_name if assoc_member and assoc_member.first_name else (name_parts[0] if name_parts else ""))
            last_name = (assoc_member.surname if assoc_member and assoc_member.surname else (name_parts[-1] if len(name_parts) > 1 else ""))
            email = getattr(assoc_member, "email", "") if assoc_member else ""
            # Committee usernames are determined by the appointment role.
            # Chairman and Secretary have fixed usernames; ordinary members
            # receive the next sequential memberN username in account-creation order.
            username = ""
            if appointment:
                if appointment.role == "CHAIRMAN":
                    username = "chairman"
                elif appointment.role == "SECRETARY":
                    username = "secretary"
                else:
                    import re
                    used_numbers = []
                    for existing in ThriftCommitteeMember.objects.filter(
                        role="MEMBER", user__isnull=False
                    ).select_related("user"):
                        match = re.fullmatch(r"member(\d+)", existing.user.username, re.IGNORECASE)
                        if match:
                            used_numbers.append(int(match.group(1)))
                    member_account_count = 0
                    for existing in ThriftCommitteeMember.objects.filter(
                        role="MEMBER", user__isnull=False
                    ).select_related("user"):
                        if existing.user.username.casefold() not in {"chairman", "secretary"}:
                            member_account_count += 1
                    next_number = max(max(used_numbers, default=0), member_account_count) + 1
                    username = f"member{next_number}"
                    while User.objects.filter(username__iexact=username).exists():
                        next_number += 1
                        username = f"member{next_number}"
            # Older appointments may already point to the member's ordinary
            # Association login. That account is not necessarily the dedicated
            # committee login. Replace only the appointment link when creating
            # the generated committee credential; never delete the old account.
            if appointment and appointment.user_id:
                current_username = (appointment.user.username or "").casefold()
                has_generated_committee_login = (
                    (appointment.role == "CHAIRMAN" and current_username == "chairman")
                    or (appointment.role == "SECRETARY" and current_username == "secretary")
                    or (appointment.role == "MEMBER" and re.fullmatch(r"member\d+", current_username))
                )
                if has_generated_committee_login:
                    messages.error(request, f"This appointment already has its committee login ({appointment.user.username}).")
                    return redirect("thrift_committee_manage")

            password1 = request.POST.get("password1", "")
            password2 = request.POST.get("password2", "")
            errors = []

            if username and User.objects.filter(username__iexact=username).exists():
                errors.append(
                    f"The required committee username '{username}' is already in use. "
                    "Resolve the existing account before creating this committee login."
                )
            if not username and appointment:
                errors.append("A committee username could not be generated. Please contact the administrator.")
            if not thrift_person:
                errors.append("Select an active, approved Thrift member who has already been appointed to the committee.")
            if password1 != password2:
                errors.append("The passwords do not match.")
            if not password1:
                errors.append("Enter a password.")
            else:
                try:
                    validate_password(password1)
                except ValidationError as exc:
                    errors.extend(exc.messages)

            if errors:
                for error in errors:
                    messages.error(request, error)
            else:
                with transaction.atomic():
                    appointment = ThriftCommitteeMember.objects.select_for_update().select_related(
                        "thrift_member", "thrift_member__association_member"
                    ).filter(
                        pk=appointment.pk,
                        thrift_member__isnull=False,
                        thrift_member__status="ACTIVE",
                        active=True,
                    ).first()
                    if not appointment:
                        messages.error(request, "This appointment is no longer active or a committee login has already been created.")
                        return redirect("thrift_committee_manage")

                    new_user = User.objects.create_user(
                        username=username, email=email, first_name=first_name,
                        last_name=last_name, password=password1,
                    )
                    # A separate committee credential is created. The Thrift
                    # member's existing Association login is not overwritten.
                    appointment.user = new_user
                    appointment.save(update_fields=["user"])
                    AuditTrail.objects.create(
                        actor=request.user, action="CREATE_THRIFT_LOGIN",
                        model_name="ThriftCommitteeMember", object_id=str(appointment.pk),
                        description=f"Created committee login {username} for Thrift member {full_name}.",
                    )
                messages.success(request, f"Committee login created for {username}. The existing Association/Thrift member account has not been changed.")
            return redirect("thrift_committee_manage")

        if not is_association_admin:
            raise PermissionDenied("Only the Association Admin, Chairman or Secretary can appoint or change committee roles.")

        thrift_member_id = request.POST.get("thrift_member_id", "").strip()
        selected_thrift_member = get_object_or_404(
            ThriftMember.objects.select_related("association_member"),
            pk=thrift_member_id,
            status="ACTIVE",
        )
        role = request.POST.get("role", "MEMBER")
        if role not in ("CHAIRMAN", "SECRETARY", "MEMBER"):
            raise PermissionDenied("Invalid Thrift Committee role.")

        if role in ("CHAIRMAN", "SECRETARY"):
            # Retain the previous office-holder as an active committee member.
            # Their appointment and any existing login remain intact.
            ThriftCommitteeMember.objects.filter(role=role, active=True).exclude(
                thrift_member=selected_thrift_member
            ).update(role="MEMBER")

        # Upgrade an older appointment attached to the Association Member
        # where possible, rather than creating a duplicate appointment.
        legacy_appointment = None
        if selected_thrift_member.association_member_id:
            legacy_appointment = ThriftCommitteeMember.objects.filter(
                member_id=selected_thrift_member.association_member_id,
                thrift_member__isnull=True,
            ).first()

        if legacy_appointment:
            obj = legacy_appointment
            obj.thrift_member = selected_thrift_member
            obj.role = role
            obj.active = True
            obj.save(update_fields=["thrift_member", "role", "active"])
            created = False
        else:
            obj, created = ThriftCommitteeMember.objects.update_or_create(
                thrift_member=selected_thrift_member,
                defaults={"role": role, "active": True},
            )

        appointed_name = selected_thrift_member.full_name
        AuditTrail.objects.create(
            actor=request.user, action="APPOINT",
            model_name="ThriftCommitteeMember", object_id=str(obj.pk),
            description=f"Appointed Thrift member {appointed_name} as {obj.get_role_display()}.",
        )
        messages.success(
            request,
            f"{appointed_name} (Thrift member) appointed as {obj.get_role_display()}. "
            "This appointee will now appear in Create Thrift Committee Login.",
        )
        return redirect("thrift_committee_manage")

    import re
    from django.contrib.auth import get_user_model
    User = get_user_model()
    member_numbers = []
    for existing in ThriftCommitteeMember.objects.filter(role="MEMBER", user__isnull=False).select_related("user"):
        match = re.fullmatch(r"member(\d+)", existing.user.username, re.IGNORECASE)
        if match:
            member_numbers.append(int(match.group(1)))
    member_account_count = sum(
        1 for existing in ThriftCommitteeMember.objects.filter(
            role="MEMBER", user__isnull=False
        ).select_related("user")
        if re.fullmatch(r"member\d+", existing.user.username or "", re.IGNORECASE)
    )
    next_member_number = max(max(member_numbers, default=0), member_account_count) + 1
    while User.objects.filter(username__iexact=f"member{next_member_number}").exists():
        next_member_number += 1

    return render(request, "portal/thrift_committee_manage.html", {
        "team": ThriftCommitteeMember.objects.select_related(
            "user", "member", "thrift_member", "thrift_member__association_member"
        ).order_by("-active", "role"),
        # Login creation is driven only by active appointments of approved
        # Thrift registrations; Association-only members are never included.
        "appointed_members": [
            appointment for appointment in ThriftCommitteeMember.objects.filter(
                active=True,
                thrift_member__isnull=False,
                thrift_member__status="ACTIVE",
            ).select_related("user", "thrift_member", "thrift_member__association_member").order_by("thrift_member__full_name")
            if not (
                appointment.user_id and (
                    (appointment.role == "CHAIRMAN" and appointment.user.username.casefold() == "chairman")
                    or (appointment.role == "SECRETARY" and appointment.user.username.casefold() == "secretary")
                    or (appointment.role == "MEMBER" and re.fullmatch(r"member\d+", appointment.user.username or "", re.IGNORECASE))
                )
            )
        ],
        "next_member_username": f"member{next_member_number}",
        # Appointment selection is the approved Thrift register, not Member.
        "thrift_members_for_appointment": ThriftMember.objects.filter(
            status="ACTIVE"
        ).select_related("association_member").order_by("full_name"),
        "can_appoint": is_association_admin,
        "can_create_committee_login": (is_team_member or is_association_admin),
    })


@login_required
def thrift_account_settings(request):
    """Allow only an active Thrift Committee appointee to manage their own login."""
    if not ThriftCommitteeMember.objects.filter(user=request.user, active=True).exists():
        raise PermissionDenied("Only active Thrift Committee members can manage these account settings.")

    if request.method == "POST":
        action = request.POST.get("action", "").strip()
        if action == "change_username":
            username = request.POST.get("new_username", "").strip()
            from django.contrib.auth import get_user_model
            UserModel = get_user_model()
            from django.core.exceptions import ValidationError
            username_error = None
            if not username:
                username_error = "Enter a username."
            elif len(username) > UserModel._meta.get_field("username").max_length:
                username_error = "The username is too long."
            else:
                try:
                    UserModel._meta.get_field("username").run_validators(username)
                except ValidationError as exc:
                    username_error = " ".join(exc.messages)
            if username_error:
                messages.error(request, username_error)
            elif UserModel.objects.filter(username__iexact=username).exclude(pk=request.user.pk).exists():
                messages.error(request, "That username is already in use. Choose another username.")
            else:
                request.user.username = username
                request.user.save(update_fields=["username"])
                AuditTrail.objects.create(actor=request.user, action="CHANGE_THRIFT_USERNAME",
                    model_name="User", object_id=str(request.user.pk),
                    description="Changed own Thrift Committee login username.")
                messages.success(request, "Your username has been updated.")
        elif action == "change_password":
            from django.contrib.auth.password_validation import validate_password
            from django.core.exceptions import ValidationError
            old_password = request.POST.get("old_password", "")
            new_password1 = request.POST.get("new_password1", "")
            new_password2 = request.POST.get("new_password2", "")
            errors = []
            if not request.user.check_password(old_password):
                errors.append("Your current password is incorrect.")
            if new_password1 != new_password2:
                errors.append("The new passwords do not match.")
            if not new_password1:
                errors.append("Enter a new password.")
            else:
                try:
                    validate_password(new_password1, user=request.user)
                except ValidationError as exc:
                    errors.extend(exc.messages)
            if errors:
                for error in errors:
                    messages.error(request, error)
            else:
                request.user.set_password(new_password1)
                request.user.save(update_fields=["password"])
                update_session_auth_hash(request, request.user)
                AuditTrail.objects.create(actor=request.user, action="CHANGE_THRIFT_PASSWORD",
                    model_name="User", object_id=str(request.user.pk),
                    description="Changed own Thrift Committee login password.")
                messages.success(request, "Your password has been changed successfully.")
        else:
            messages.error(request, "Select a valid account settings action.")
        return redirect("thrift_account_settings")

    return render(request, "portal/thrift_account_settings.html", {})

@login_required
@require_POST
def thrift_team_remove(request, pk):
    if not _thrift_association_admin(request.user): raise PermissionDenied
    obj=get_object_or_404(ThriftCommitteeMember,pk=pk); obj.active=False; obj.save()
    AuditTrail.objects.create(actor=request.user,action="DEACTIVATE",model_name="ThriftCommitteeMember",object_id=str(obj.pk),description=f"Deactivated thrift team appointment for {(obj.member.full_name if obj.member_id else (obj.user.username if obj.user_id else str(obj.pk)))}.")
    messages.success(request,"Team appointment deactivated. Historical records are retained.")
    return redirect("thrift_committee_manage")

@login_required
def thrift_dividend_schedule(request, run_id):
    _thrift_require_team(request.user)
    run=get_object_or_404(ThriftDividendRun,pk=run_id)
    return render(request,"portal/thrift_dividend_schedule.html",{"run":run,"lines":run.lines.select_related("member").order_by("member__full_name")})

@login_required
def thrift_report_download(request, report_type):
    _thrift_require_team(request.user)
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment
    wb=Workbook(); ws=wb.active
    if report_type=="members":
        ws.title="Thrift Members"; ws.append(["Name","Phone Number","Bank","Account Number","Monthly Payment","Number of Shares","Total Amount Paid"])
        for x in ThriftMember.objects.filter(status="ACTIVE"):
            ws.append([x.full_name,x.phone,x.bank_name,x.account_number,float(x.monthly_amount or 0),x.number_of_shares,float(x.total_amount_paid)])
    elif report_type=="payments":
        ws.title="Payment Register"; ws.append(["Name","Date of Payment","Amount Paid","Method","Status","Reference"])
        for x in ThriftPayment.objects.select_related("member"):
            ws.append([x.member.full_name,x.payment_date.strftime("%d-%m-%Y"),float(x.amount),x.get_method_display(),x.status,x.reference])
    elif report_type=="loans":
        ws.title="Loan Register"; ws.append(["Borrower","Member/Non-member","Principal Balance","Interest Due","Total Outstanding","Interest %","Admin Fee %","Admin Fee Amount","Last Interest Run","Status"])
        for x in ThriftLoan.objects.all():
            ws.append([x.borrower_name,"Member" if x.is_member else "Non-member",float(x.principal_balance),float(x.interest_due),float(x.total_outstanding),float(x.interest_rate_monthly),float(x.admin_fee_rate),float(x.admin_fee_amount),x.last_interest_date.strftime("%d-%m-%Y"),x.status])
    else: raise PermissionDenied
    for cell in ws[1]: cell.font=Font(bold=True)
    for col in ws.columns:
        letter=col[0].column_letter; ws.column_dimensions[letter].width=min(max(max(len(str(c.value or "")) for c in col)+2,14),36)
    response=HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"]=f'attachment; filename="thrift_{report_type}_register.xlsx"'
    wb.save(response); return response


@login_required
def thrift_payment_submit(request):
    _ensure_thrift_finance_schema()
    if not ThriftFinancialYear.objects.filter(status="OPEN").exists():
        messages.error(request, "The thrift financial year is closed. Please wait until the Chairman or Secretary opens the new financial year before making contributions.")
        return redirect("dashboard")
    member=ThriftMember.objects.filter(Q(association_member__user=request.user)|Q(portal_user=request.user),status="ACTIVE").first()
    if not member:
        messages.error(request,"You must first register for and receive approval for Thrift membership before making a thrift contribution.")
        return redirect("thrift_join")
    if request.method=="POST":
        try:
            amount=Decimal(request.POST.get("amount","0"))
            paid_on=date.fromisoformat(request.POST.get("payment_date"))
            if amount<=0: raise ValueError()
        except Exception:
            messages.error(request,"Enter a valid amount and payment date."); return redirect("thrift_payment_submit")
        method=request.POST.get("method","BANK")
        if method not in ("ONLINE","BANK","CASH"): raise PermissionDenied
        bank_reference=request.POST.get("reference","").strip()
        transaction_message=request.POST.get("transaction_message","").strip()
        evidence=request.FILES.get("evidence")
        if method=="BANK" and not (bank_reference or transaction_message or evidence):
            messages.error(request,"For bank/transfer, provide a bank reference, pasted alert message or uploaded receipt.")
            return redirect("thrift_payment_submit")
        try:
            collection_account = _collection_account_from_post(request, "THRIFT", "THRIFT_CONTRIBUTION") if method == "BANK" else None
        except ValueError as exc:
            messages.error(request, str(exc)); return redirect("thrift_payment_submit")
        if method == "BANK" and not collection_account:
            messages.error(request, "No active, complete Thrift contribution bank account is available. Please contact the Thrift Team.")
            return redirect("thrift_payment_submit")
        ref="THRIFT-"+uuid.uuid4().hex[:18].upper()
        payment=ThriftPayment.objects.create(member=member,amount=amount,payment_date=paid_on,method=method,
            reference=(ref if method=="ONLINE" else (bank_reference or ref)),transaction_message=transaction_message,
            evidence=evidence,created_by=request.user,payer_name=request.POST.get("payer_name", member.full_name).strip(),status="PENDING")
        _snapshot_collection_account(payment, collection_account)
        payment.save()
        if method=="ONLINE":
            if not settings.PAYSTACK_SECRET_KEY:
                payment.delete()
                messages.error(request,"Online payment is not configured. Please use bank/transfer or contact the Thrift Team.")
                return redirect("thrift_payment_submit")
            email=request.user.email or (member.association_member.email if member.association_member_id else "")
            if not email:
                payment.delete(); messages.error(request,"Add an email address to your login account before online payment.")
                return redirect("thrift_payment_submit")
            payload={"email":email,"amount":int(amount*100),"reference":ref,
                "callback_url":request.build_absolute_uri("/thrift/online/verify/")}
            response=requests.post("https://api.paystack.co/transaction/initialize",json=payload,
                headers={"Authorization":f"Bearer {settings.PAYSTACK_SECRET_KEY}"},timeout=30)
            data=response.json()
            if response.ok and data.get("status"):
                return redirect(data["data"]["authorization_url"])
            payment.delete(); messages.error(request,"Unable to initialise online payment. Please try again.")
            return redirect("thrift_payment_submit")
        if not payment.evidence and not payment.transaction_message and not payment.reference:
            messages.error(request,"Provide a receipt, transaction message or bank reference.")
            payment.delete(); return redirect("thrift_payment_submit")
        messages.success(request,"Thrift payment submitted. The Thrift Committee Chairman and Secretary must approve it before it is credited and a receipt becomes available.")
        return redirect("dashboard")
    return render(request,"portal/thrift_payment_submit.html",{"member":member,"today":timezone.localdate(),
        "collection_accounts": _visible_collection_accounts("THRIFT", "THRIFT_CONTRIBUTION")})

@login_required
def thrift_loan_repay(request, loan_id):
    _ensure_thrift_finance_schema()
    if not ThriftFinancialYear.objects.filter(status="OPEN").exists():
        messages.error(request, "The thrift financial year is closed. The Chairman or Secretary must open the new financial year before loan repayments can be recorded.")
        return redirect("dashboard")
    loan=get_object_or_404(ThriftLoan.objects.select_related("member","member__association_member"),pk=loan_id,status="ACTIVE")
    member=Member.objects.filter(user=request.user,status="ACTIVE").first()
    if not member:
        raise PermissionDenied("An active Association member account is required to make a loan repayment.")
    if request.method=="POST":
        try:
            principal=Decimal(request.POST.get("principal_paid","0")); interest=Decimal(request.POST.get("interest_paid","0"))
            paid_on=date.fromisoformat(request.POST.get("paid_on") or timezone.localdate().isoformat())
            if principal<0 or interest<0 or principal>loan.principal_balance or interest>loan.interest_due or principal+interest<=0: raise ValueError()
        except Exception:
            messages.error(request,"Enter valid principal and interest amounts within the outstanding balances."); return redirect("thrift_loan_repay",loan_id=loan.pk)
        method=request.POST.get("method","BANK")
        if method not in ("ONLINE","BANK","CASH"): raise PermissionDenied
        evidence=request.FILES.get("evidence"); txn=request.POST.get("transaction_message","").strip(); ref="LOAN-"+uuid.uuid4().hex[:18].upper()
        if method=="BANK" and not (evidence or txn or request.POST.get("reference","" ).strip()):
            messages.error(request,"For bank/transfer, upload a receipt or provide a transaction reference/message."); return redirect("thrift_loan_repay",loan_id=loan.pk)
        try:
            collection_account = _collection_account_from_post(request, "THRIFT", "LOAN_REPAYMENT") if method == "BANK" else None
        except ValueError as exc:
            messages.error(request, str(exc)); return redirect("thrift_loan_repay", loan_id=loan.pk)
        if method == "BANK" and not collection_account:
            messages.error(request, "No active, complete Thrift loan repayment bank account is available. Please contact the Thrift Team.")
            return redirect("thrift_loan_repay", loan_id=loan.pk)
        repayment=ThriftLoanRepayment.objects.create(loan=loan,paid_on=paid_on,principal_paid=principal,interest_paid=interest,
            reference=ref,payer_name=request.POST.get("payer_name",member.full_name).strip() or member.full_name,payment_method=method,status="PENDING",evidence=evidence,
            transaction_message=txn,notes=request.POST.get("reference","").strip(),recorded_by=request.user)
        _snapshot_collection_account(repayment, collection_account)
        repayment.save()
        if method=="ONLINE":
            if not settings.PAYSTACK_SECRET_KEY:
                repayment.delete(); messages.error(request,"Online payment is not configured. Use bank/transfer or cash recording."); return redirect("thrift_loan_repay",loan_id=loan.pk)
            email=member.email or request.user.email
            if not email:
                repayment.delete(); messages.error(request,"Add an email address to your member profile for online payment."); return redirect("thrift_loan_repay",loan_id=loan.pk)
            amount=principal+interest
            payload={"email":email,"amount":int(amount*100),"reference":ref,"callback_url":request.build_absolute_uri("/thrift/loan/verify/")}
            response=requests.post("https://api.paystack.co/transaction/initialize",json=payload,headers={"Authorization":f"Bearer {settings.PAYSTACK_SECRET_KEY}"},timeout=30)
            data=response.json()
            if response.ok and data.get("status"): return redirect(data["data"]["authorization_url"])
            repayment.delete(); messages.error(request,"Unable to initialise online payment. Please try again."); return redirect("thrift_loan_repay",loan_id=loan.pk)
        messages.success(request,"Repayment submitted for approval by the Thrift Committee Chairman/Secretary or an authorised Admin/Superuser before the loan balance is updated.")
        return redirect("my_finances")
    return render(request,"portal/thrift_loan_repay.html",{"loan":loan,"member":member,"today":timezone.localdate(),
        "collection_accounts": _visible_collection_accounts("THRIFT", "LOAN_REPAYMENT")})

@login_required
def thrift_loan_online_verify(request):
    _ensure_thrift_finance_schema()
    ref=request.GET.get("reference","")
    repayment=get_object_or_404(ThriftLoanRepayment.objects.select_related("loan","loan__member","loan__member__association_member"),reference=ref,payment_method="ONLINE")
    if repayment.recorded_by_id != request.user.pk: raise PermissionDenied
    response=requests.get(f"https://api.paystack.co/transaction/verify/{ref}",headers={"Authorization":f"Bearer {settings.PAYSTACK_SECRET_KEY}"},timeout=30)
    data=response.json(); amount=(repayment.principal_paid+repayment.interest_paid)*100
    if response.ok and data.get("status") and data.get("data",{}).get("status")=="success" and int(data["data"].get("amount",0))==int(amount):
        loan=repayment.loan
        if repayment.status!="APPROVED":
            loan.principal_balance=max(Decimal("0"),loan.principal_balance-repayment.principal_paid); loan.interest_due=max(Decimal("0"),loan.interest_due-repayment.interest_paid)
            if loan.principal_balance==0 and loan.interest_due==0: loan.status="PAID"
            loan.save(); repayment.status="APPROVED"; repayment.paid_at=timezone.now(); repayment.save()
        messages.success(request,"Loan repayment confirmed. Your receipt is ready.")
        return redirect("loan_repayment_receipt",repayment_id=repayment.pk)
    repayment.status="REJECTED"; repayment.save(update_fields=["status"]); messages.error(request,"Loan repayment could not be verified."); return redirect("my_finances")

@login_required
def thrift_online_verify(request):
    ref=request.GET.get("reference","")
    payment=get_object_or_404(ThriftPayment.objects.select_related("member","member__association_member"),reference=ref,method="ONLINE")
    if not (payment.member.portal_user_id==request.user.pk or (payment.member.association_member_id and payment.member.association_member.user_id==request.user.pk)):
        raise PermissionDenied
    if payment.status=="APPROVED":
        messages.success(request,"This online thrift payment has already been confirmed.")
        return redirect("dashboard")
    if payment.status!="PENDING": raise PermissionDenied
    if not settings.PAYSTACK_SECRET_KEY: raise PermissionDenied
    response=requests.get(f"https://api.paystack.co/transaction/verify/{ref}",
        headers={"Authorization":f"Bearer {settings.PAYSTACK_SECRET_KEY}"},timeout=30)
    data=response.json()
    gateway_amount=data.get("data",{}).get("amount",0)
    if response.ok and data.get("status") and data.get("data",{}).get("status")=="success" and int(gateway_amount or 0)==int(payment.amount*100):
        payment.status="APPROVED"; payment.paid_at=timezone.now(); payment.save(update_fields=["status","paid_at"]); _allocate_thrift_payment(payment)
        AuditTrail.objects.create(actor=request.user,action="VERIFY",model_name="ThriftPayment",object_id=str(payment.pk),description=f"Verified Paystack thrift payment {payment.reference}.")
        messages.success(request,"Your online thrift payment has been confirmed and allocated.")
    else:
        payment.status="REJECTED"; payment.save(update_fields=["status"])
        messages.error(request,"Online payment could not be verified.")
    return redirect("dashboard")


def download_library_item(request, item_id):
    item=get_object_or_404(DownloadItem,pk=item_id,published=True)
    if item.thrift_report and _thrift_committee(request.user):
        raise PermissionDenied("Thrift schedules and reports in the general Downloads library are reserved for users outside the Thrift Management Team.")
    from django.http import FileResponse
    return FileResponse(item.file.open("rb"),as_attachment=True,filename=os.path.basename(item.file.name))
