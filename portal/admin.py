from django.contrib import admin, messages
from django.db import transaction
from django.utils import timezone
from .models import *

admin.site.site_header = "UNIBEN Alumni Kwale Branch Administration"
admin.site.site_title = "Kwale Branch Portal"
admin.site.index_title = "Branch Management"

class AuditAdminMixin:
    class Media:
        js = ("portal/js/image_camera_upload.js",)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        AuditTrail.objects.create(actor=request.user, action="UPDATE" if change else "CREATE", model_name=obj.__class__.__name__, object_id=str(obj.pk), description=f"{obj}")
    def delete_model(self, request, obj):
        AuditTrail.objects.create(actor=request.user, action="DELETE", model_name=obj.__class__.__name__, object_id=str(obj.pk), description=f"{obj}")
        super().delete_model(request, obj)
    def delete_queryset(self, request, queryset):
        for obj in queryset:
            AuditTrail.objects.create(actor=request.user, action="DELETE", model_name=obj.__class__.__name__, object_id=str(obj.pk), description=f"{obj}")
        super().delete_queryset(request, queryset)

@admin.register(Member)
class MemberAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("membership_no", "full_name", "phone", "email", "status",
                    "secretary_approved", "chairman_approved", "graduation_year")
    list_filter = ("status", "secretary_approved", "chairman_approved",
                   "state_of_origin", "certificate_obtained", "graduation_year")
    search_fields = ("membership_no", "full_name", "surname", "first_name",
                     "other_name", "email", "phone", "course_of_study")
    readonly_fields = ("membership_no", "full_name", "status", "joined_at",
                       "secretary_approved", "secretary_approved_by", "secretary_approved_at",
                       "chairman_approved", "chairman_approved_by", "chairman_approved_at")
    actions = ["admin_approve_selected", "secretary_approve_selected", "chairman_approve_selected"]

    fieldsets = (
        ("Personal Details", {"fields": ("surname", "other_name", "first_name", "full_name",
            "phone", "email", "address", "date_of_birth", "photograph")}),
        ("UNIBEN Education", {"fields": ("graduation_year", "course_of_study",
            "certificate_obtained", "certificate_other", "matric_number", "faculty", "department")}),
        ("Origin", {"fields": ("state_of_origin", "lga_of_origin")}),
        ("Membership", {"fields": ("user", "membership_no", "status", "directory_visible",
            "consent_to_contact", "notes", "joined_at")}),
        ("Secretary Approval", {"fields": ("secretary_approved", "secretary_approved_by", "secretary_approved_at")}),
        ("Chairman Approval", {"fields": ("chairman_approved", "chairman_approved_by", "chairman_approved_at")}),
    )

    @staticmethod
    def _normalised_groups(user):
        return {
            " ".join(name.lower().replace("_", " ").replace("-", " ").split())
            for name in user.groups.values_list("name", flat=True)
        }

    @classmethod
    def _is_admin_or_superuser(cls, user):
        if user.is_superuser:
            return True
        return any(
            "admin" in name or "superuser" in name or "super user" in name
            for name in cls._normalised_groups(user)
        )

    @classmethod
    def _is_secretary(cls, user):
        return cls._is_admin_or_superuser(user) or "secretary" in cls._normalised_groups(user)

    @classmethod
    def _is_chairman(cls, user):
        return cls._is_admin_or_superuser(user) or "chairman" in cls._normalised_groups(user)

    @staticmethod
    def _approve_member(member, actor):
        """A single authorised officer approval activates the membership."""
        now = timezone.now()
        # Record the single decision against both legacy approval columns so
        # older reports and compatibility checks also recognise it as complete.
        member.chairman_approved = True
        member.chairman_approved_by = actor
        member.chairman_approved_at = now
        member.secretary_approved = True
        member.secretary_approved_by = actor
        member.secretary_approved_at = now
        if not member.membership_no:
            member.membership_no = f"UBAAKW{member.pk:03d}"
        member.status = "ACTIVE"
        member.save(update_fields=[
            "chairman_approved", "chairman_approved_by", "chairman_approved_at",
            "secretary_approved", "secretary_approved_by", "secretary_approved_at",
            "membership_no", "status",
        ])

    @admin.action(description="Admin/Superuser: approve and activate selected membership applications")
    def admin_approve_selected(self, request, queryset):
        if not self._is_admin_or_superuser(request.user):
            self.message_user(request, "Only Admin or Superuser can use this approval action.", level=messages.ERROR)
            return
        approved = 0
        with transaction.atomic():
            for member in queryset.filter(status__in=["PENDING", "ACTIVE"]):
                self._approve_member(member, request.user)
                AuditTrail.objects.create(actor=request.user, action="ADMIN_FULL_APPROVE",
                    model_name="Member", object_id=str(member.pk),
                    description=f"Membership for {member.full_name} approved and activated by Admin/Superuser.")
                approved += 1
        self.message_user(request, f"{approved} membership application(s) approved and activated.", level=messages.SUCCESS)

    @admin.action(description="Secretary: approve and activate selected membership applications")
    def secretary_approve_selected(self, request, queryset):
        if not self._is_secretary(request.user):
            self.message_user(request, "Only Secretary, Admin or Superuser can use this approval action.", level=messages.ERROR)
            return
        approved = 0
        with transaction.atomic():
            for member in queryset.filter(status__in=["PENDING", "ACTIVE"]):
                self._approve_member(member, request.user)
                AuditTrail.objects.create(actor=request.user, action="SECRETARY_APPROVE",
                    model_name="Member", object_id=str(member.pk),
                    description=f"Membership for {member.full_name} approved and activated by Secretary/authorised administrator.")
                approved += 1
        self.message_user(request, f"{approved} membership application(s) approved and activated.", level=messages.SUCCESS)

    @admin.action(description="Chairman: approve and activate selected membership applications")
    def chairman_approve_selected(self, request, queryset):
        if not self._is_chairman(request.user):
            self.message_user(request, "Only Chairman, Admin or Superuser can use this approval action.", level=messages.ERROR)
            return
        approved = 0
        with transaction.atomic():
            for member in queryset.filter(status__in=["PENDING", "ACTIVE"]):
                self._approve_member(member, request.user)
                AuditTrail.objects.create(actor=request.user, action="CHAIRMAN_APPROVE",
                    model_name="Member", object_id=str(member.pk),
                    description=f"Membership for {member.full_name} approved and activated by Chairman/authorised administrator.")
                approved += 1
        self.message_user(request, f"{approved} membership application(s) approved and activated.", level=messages.SUCCESS)

    def save_model(self, request, obj, form, change):
        # Approval flags cannot be altered through the ordinary edit form.
        # Preserve ACTIVE status for previously approved legacy records.
        if change:
            previous = Member.objects.get(pk=obj.pk)
            obj.secretary_approved = previous.secretary_approved
            obj.secretary_approved_by = previous.secretary_approved_by
            obj.secretary_approved_at = previous.secretary_approved_at
            obj.chairman_approved = previous.chairman_approved
            obj.chairman_approved_by = previous.chairman_approved_by
            obj.chairman_approved_at = previous.chairman_approved_at
            previously_approved = (
                previous.status == "ACTIVE"
                or previous.secretary_approved
                or previous.chairman_approved
                or previous.secretary_approved_by_id is not None
                or previous.chairman_approved_by_id is not None
            )
            if previously_approved:
                # Never let an ordinary profile edit undo a recorded approval.
                obj.status = "ACTIVE"
            elif previous.status in ("PENDING", "SUSPENDED", "DECLINED"):
                obj.status = previous.status
        super().save_model(request, obj, form, change)

@admin.register(Executive)
class ExecutiveAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("name", "position", "term_start_year", "term_end_year", "active", "display_order")
    list_filter = ("active", "position")
    search_fields = ("name", "position", "email")
    list_editable = ("active", "display_order")
    actions = ["archive_selected_executives"]

    @admin.action(description="Archive selected outgoing EXCO members as past executives")
    def archive_selected_executives(self, request, queryset):
        archived = 0
        with transaction.atomic():
            for executive in queryset.filter(active=True):
                # Preserve all available details in the permanent historical table.
                role = self._normalise_role(executive.position)
                if role in ("CHAIRMAN", "VICE_CHAIRMAN", "SECRETARY"):
                    PastExecutive.objects.create(
                        name=executive.name,
                        position=role,
                        year_started=executive.term_start_year,
                        year_ended=executive.term_end_year or timezone.localdate().year,
                        biography=executive.biography,
                        photograph=executive.photograph,
                        display_order=executive.display_order,
                    )
                # Other outgoing EXCO roles are deactivated but are not added
                # to the public past-leadership archive, per branch requirement.
                executive.active = False
                executive.save(update_fields=["active"])
                AuditTrail.objects.create(actor=request.user, action="ARCHIVE", model_name="Executive", object_id=str(executive.pk), description=f"Archived {executive.name} ({executive.position}) to Past Executives")
                archived += 1
        self.message_user(
            request,
            f"{archived} executive profile(s) archived. They are now retained in Past Executives. "
            "Review the recorded service years and correct them if necessary.",
            level=messages.SUCCESS,
        )

    @staticmethod
    def _normalise_role(position):
        value = (position or "").strip().lower()
        mapping = {
            "chairman": "CHAIRMAN",
            "vice chairman": "VICE_CHAIRMAN",
            "vice-chairman": "VICE_CHAIRMAN",
            "secretary": "SECRETARY",
            "treasurer": "TREASURER",
            "financial secretary": "FINANCIAL_SECRETARY",
            "public relations officer": "PRO",
            "pro": "PRO",
            "welfare officer": "WELFARE",
        }
        return mapping.get(value, "OTHER")

@admin.register(PastExecutive)
class PastExecutiveAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("name", "position", "year_started", "year_ended")
    list_filter = ("position", "year_ended")
    search_fields = ("name", "biography")
    list_editable = ("year_started", "year_ended")
    ordering = ("-year_ended", "position", "name")

class MeetingMinutesAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("title", "meeting_date", "dedication", "published", "uploaded_at")
    list_filter = ("published", "meeting_date")
    search_fields = ("title", "summary", "dedication")
    readonly_fields = ("uploaded_at", "uploaded_by")
    def save_model(self, request, obj, form, change):
        if not obj.uploaded_by_id: obj.uploaded_by = request.user
        super().save_model(request, obj, form, change)
admin.site.register(MeetingMinutes, MeetingMinutesAdmin)

@admin.register(MeetingAttendance)
class MeetingAttendanceAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("meeting", "member", "attended", "recorded_at")
    list_filter = ("meeting", "attended")
    search_fields = ("member__full_name", "member__membership_no")

@admin.register(WelfareRequest)
class WelfareRequestAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("member", "subject", "status", "confidential", "submitted_at")
    list_filter = ("status", "confidential")
    search_fields = ("member__full_name", "subject")
    readonly_fields = ("submitted_at",)

@admin.register(EmploymentOpportunity)
class EmploymentOpportunityAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("title", "organisation", "location", "closing_date", "published")
    list_filter = ("published",)
    search_fields = ("title", "organisation", "description")

@admin.register(AlumniAward)
class AlumniAwardAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("award_title", "recipient", "recipient_name", "award_year", "published")
    list_filter = ("award_year", "published")
    search_fields = ("award_title", "recipient__full_name", "recipient_name")

class ElectionNominationInline(admin.TabularInline):
    model = ElectionNomination
    extra = 0

@admin.register(AlumniElection)
class AlumniElectionAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("title", "status", "nomination_opens", "voting_opens", "voting_closes")
    list_filter = ("status",)
    inlines = [ElectionNominationInline]

@admin.register(ElectionParticipation)
class ElectionParticipationAdmin(admin.ModelAdmin):
    """Shows turnout eligibility only; it never exposes the anonymous ballot choice."""
    list_display = ("election", "office", "member", "recorded_at")
    list_filter = ("election", "office")
    search_fields = ("member__full_name", "member__membership_no")
    readonly_fields = ("election", "office", "member", "recorded_at")
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False

@admin.register(ElectionBallot)
class ElectionBallotAdmin(admin.ModelAdmin):
    """Read-only legacy V3 ballot viewer. Voter and timestamp fields are hidden."""
    list_display = ("election", "office", "candidate")
    list_filter = ("election", "office")
    readonly_fields = ("election", "office", "candidate")
    exclude = ("voter", "cast_at")
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return request.user.is_superuser

@admin.register(SecretBallot)
class SecretBallotAdmin(admin.ModelAdmin):
    """Anonymous ballot records contain no member identifier."""
    list_display = ("election", "office", "candidate", "id")
    list_filter = ("election", "office")
    readonly_fields = ("id", "election", "office", "candidate")
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return request.user.is_superuser

@admin.register(BankStatementImport)
class BankStatementImportAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("bank_name", "account_label", "period_start", "period_end", "imported_rows", "uploaded_at")
    list_filter = ("bank_name", "period_start", "period_end")
    search_fields = ("bank_name", "account_label")
    readonly_fields = ("uploaded_by", "uploaded_at", "imported_rows")
    def save_model(self, request, obj, form, change):
        if not obj.uploaded_by_id:
            obj.uploaded_by = request.user
        super().save_model(request, obj, form, change)

@admin.register(BankStatementLine)
class BankStatementLineAdmin(admin.ModelAdmin):
    list_display = ("transaction_date", "statement", "reference", "credit", "debit", "status", "matched_payment")
    list_filter = ("status", "transaction_date", "statement__bank_name")
    search_fields = ("reference", "description", "matched_payment__reference", "matched_payment__member__full_name")
    readonly_fields = ("statement", "transaction_date", "description", "reference", "credit", "debit", "matched_payment", "status", "reconciled_by", "reconciled_at")
    def has_add_permission(self, request): return False
    def has_delete_permission(self, request, obj=None): return request.user.is_superuser

@admin.register(AuditTrail)
class AuditTrailAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "action", "model_name", "object_id")
    list_filter = ("action", "model_name", "created_at")
    search_fields = ("description", "object_id", "actor__username")
    readonly_fields = ("actor", "action", "model_name", "object_id", "description", "created_at")
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return request.user.is_superuser

class FinanceAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("__str__",)

admin.site.register(SiteSettings, AuditAdminMixin and type("SiteSettingsAdmin", (AuditAdminMixin, admin.ModelAdmin), {}))
admin.site.register(Announcement, type("AnnouncementAdmin", (AuditAdminMixin, admin.ModelAdmin), {}))
admin.site.register(Meeting, type("MeetingAdmin", (AuditAdminMixin, admin.ModelAdmin), {}))
admin.site.register(MediaItem, type("MediaItemAdmin", (AuditAdminMixin, admin.ModelAdmin), {}))
admin.site.register(DownloadItem, type("DownloadItemAdmin", (AuditAdminMixin, admin.ModelAdmin), {}))
admin.site.register(DiaryEntry, type("DiaryEntryAdmin", (AuditAdminMixin, admin.ModelAdmin), {}))
admin.site.register(FinancialAssessment, type("FinancialAssessmentAdmin", (AuditAdminMixin, admin.ModelAdmin), {}))
admin.site.register(Payment, type("PaymentAdmin", (AuditAdminMixin, admin.ModelAdmin), {}))
admin.site.register(MemberDiaryNote, type("MemberDiaryNoteAdmin", (AuditAdminMixin, admin.ModelAdmin), {}))


@admin.register(ContributionActivity)
class ContributionActivityAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("title", "contribution_type", "minimum_amount", "activity_date", "financial_year", "is_active")
    list_filter = ("contribution_type", "financial_year", "is_active")
    search_fields = ("title", "description", "other_description")
    list_editable = ("is_active",)

@admin.register(FinancialYearOpening)
class FinancialYearOpeningAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("financial_year", "opening_date", "opening_bank_balance", "opening_cash_balance", "entered_by")
    list_filter = ("financial_year",)
    readonly_fields = ("updated_at",)

@admin.register(Expenditure)
class ExpenditureAdmin(AuditAdminMixin, admin.ModelAdmin):
    list_display = ("expenditure_date", "category", "payee", "amount", "payment_method", "financial_year")
    list_filter = ("financial_year", "category", "payment_method")
    search_fields = ("category", "description", "payee", "reference")
    readonly_fields = ("recorded_by", "created_at")
    def save_model(self, request, obj, form, change):
        if not obj.recorded_by_id: obj.recorded_by = request.user
        super().save_model(request, obj, form, change)
