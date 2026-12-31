import json
from django.http import HttpResponseForbidden

_MEMBER_ACCESS_SCHEMA_READY = False
_MEMBERSHIP_NUMBERS_READY = False

class MemberModuleAccessMiddleware:
    """Enforce member-specific module grants on protected portal URL families."""
    PATH_MODULES = {
        "finance": ("finance",),
        "elections": ("elections",),
        "welfare": ("welfare",),
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def _ensure_schema(self):
        global _MEMBER_ACCESS_SCHEMA_READY, _MEMBERSHIP_NUMBERS_READY
        if _MEMBER_ACCESS_SCHEMA_READY:
            return
        from django.db import connection
        from .models import Member
        table = Member._meta.db_table
        with connection.cursor() as cursor:
            tables = set(connection.introspection.table_names(cursor))
        if table in tables:
            with connection.cursor() as cursor:
                columns = {c.name for c in connection.introspection.get_table_description(cursor, table)}
            field = Member._meta.get_field("access_modules")
            if field.column not in columns:
                with connection.schema_editor() as editor:
                    editor.add_field(Member, field)
            if not _MEMBERSHIP_NUMBERS_READY:
                from django.db import transaction
                with transaction.atomic():
                    members = list(Member.objects.select_for_update().order_by("joined_at", "pk"))
                    if not all(person.membership_no == f"UBAAKW{index:03d}" for index, person in enumerate(members, start=1)):
                        for person in members:
                            Member.objects.filter(pk=person.pk).update(membership_no=f"LEGACY-TMP-{person.pk}")
                        for index, person in enumerate(members, start=1):
                            Member.objects.filter(pk=person.pk).update(membership_no=f"UBAAKW{index:03d}")
                _MEMBERSHIP_NUMBERS_READY = True
        _MEMBER_ACCESS_SCHEMA_READY = table in tables

    def __call__(self, request):
        # This middleware only protects member modules. Do not perform database
        # schema inspection or membership-number maintenance for anonymous
        # requests (especially login and password-reset POSTs).
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return self.get_response(request)

        path = request.path_info.strip("/").split("/")[0].lower()
        if path not in self.PATH_MODULES and path != "thrift":
            return self.get_response(request)

        self._ensure_schema()
        if not user.is_superuser:
            is_admin = user.groups.filter(name__iregex=r"admin|superuser|super user").exists()
            if not is_admin:
                from .models import Member
                member = Member.objects.filter(user=user).only("access_modules").first()
                if member:
                    required = self.PATH_MODULES.get(path)
                    if path == "thrift":
                        parts = request.path_info.strip("/").split("/")
                        protected_thrift = len(parts) > 1 and parts[1] in {"manage", "committee", "dividend", "export"}
                        if protected_thrift:
                            from .models import ThriftCommitteeMember
                            committee_access = ThriftCommitteeMember.objects.filter(user=user, active=True).exists() or user.groups.filter(name__in=["Chairman", "Secretary"]).exists()
                            if not committee_access:
                                required = ("thrift",)
                    if required:
                        try:
                            allowed = json.loads(member.access_modules or "[]")
                        except (TypeError, ValueError):
                            allowed = []
                        if not any(code in allowed for code in required):
                            return HttpResponseForbidden(
                                "You do not have permission to access this module. Contact the Branch Administrator."
                            )
        return self.get_response(request)
