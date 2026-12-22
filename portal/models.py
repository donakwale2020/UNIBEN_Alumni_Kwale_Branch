from django.db import models
from django.db.models import Sum
from django.contrib.auth.models import User
from django.utils import timezone
from decimal import Decimal
import uuid

def current_financial_year():
    return timezone.localdate().year

class SiteSettings(models.Model):
    branch_name = models.CharField(max_length=160, default="UNIBEN Alumni Association, Kwale Branch")
    tagline = models.CharField(max_length=255, default="Connecting generations. Building opportunities.")
    chairman_message = models.TextField(blank=True)
    about_title = models.CharField(max_length=220, default="About the Kwale Branch")
    about_text = models.TextField(blank=True)
    mission = models.TextField(blank=True)
    vision = models.TextField(blank=True)
    logo = models.ImageField(upload_to="branding/", blank=True, null=True)
    whatsapp_url = models.URLField(blank=True)
    facebook_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)
    x_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    youtube_url = models.URLField(blank=True)
    tiktok_url = models.URLField(blank=True)
    worldwide_url = models.URLField(default="https://ubaaworldwide.org/")
    anthem_audio_url = models.URLField(blank=True)
    anthem_video_url = models.URLField(blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=40, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    def __str__(self): return self.branch_name

class Executive(models.Model):
    member = models.ForeignKey("Member", on_delete=models.SET_NULL, null=True, blank=True, related_name="executive_profiles", db_constraint=False)
    name = models.CharField(max_length=140)
    position = models.CharField(max_length=120)
    biography = models.TextField(blank=True)
    show_biography = models.BooleanField(default=False, help_text="Publish this biography on the public leadership pages.")
    photograph = models.ImageField(upload_to="executives/", blank=True, null=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)
    term_start_year = models.PositiveIntegerField(null=True, blank=True, help_text="Year this executive began the current tenure.")
    term_end_year = models.PositiveIntegerField(null=True, blank=True, help_text="Expected/actual end year; used when archiving this EXCO.")
    class Meta: ordering = ["display_order", "name"]
    def __str__(self): return f"{self.position} – {self.name}"

class PastExecutive(models.Model):
    ROLE_CHOICES = [
        ("CHAIRMAN", "Past Chairman"),
        ("VICE_CHAIRMAN", "Past Vice Chairman"),
        ("SECRETARY", "Past Secretary"),
    ]
    name = models.CharField(max_length=140)
    position = models.CharField(max_length=120, choices=ROLE_CHOICES, default="OTHER")
    other_position = models.CharField(max_length=120, blank=True, help_text="Use when position is Other.")
    year_started = models.PositiveIntegerField(null=True, blank=True)
    year_ended = models.PositiveIntegerField(null=True, blank=True)
    biography = models.TextField(blank=True)
    photograph = models.ImageField(upload_to="past_executives/", blank=True, null=True)
    display_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-year_ended", "display_order", "name"]
        verbose_name = "Past Executive"
        verbose_name_plural = "Past Executives"
    def __str__(self):
        role = self.other_position if self.position == "OTHER" and self.other_position else self.get_position_display()
        years = f"{self.year_started or '?'}–{self.year_ended or 'Present'}"
        return f"{role}: {self.name} ({years})"


class Member(models.Model):
    STATUS = [("PENDING","Pending"),("ACTIVE","Active"),("SUSPENDED","Suspended"),("DECLINED","Declined")]
    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True)
    membership_no = models.CharField(max_length=30, unique=True, blank=True)
    # JSON list of portal modules explicitly granted by an administrator.
    # Empty means the safe default member access profile.
    access_modules = models.TextField(default="[]", blank=True)
    # Structured names support accurate membership records while full_name is
    # retained for compatibility with existing reports and historical records.
    surname = models.CharField(max_length=50, blank=True)
    first_name = models.CharField(max_length=50, blank=True)
    other_name = models.CharField(max_length=60, blank=True)
    full_name = models.CharField(max_length=260, blank=True)
    former_name = models.CharField(max_length=160, blank=True)
    matric_number = models.CharField(max_length=60, blank=True)
    faculty = models.CharField(max_length=120, blank=True)
    department = models.CharField(max_length=120, blank=True)
    course_of_study = models.CharField(max_length=180, blank=True)
    CERTIFICATE_CHOICES = [
        ("PHD", "PhD"), ("MPHIL", "M.Phil"), ("MSC", "M.Sc"), ("MA", "M.A"),
        ("MENG", "M.Eng"), ("MTECH", "M.Tech"), ("BSC", "B.Sc"),
        ("BA", "B.A"), ("BENG", "B.Eng"), ("OTHER", "Others"),
    ]
    certificate_obtained = models.CharField(max_length=12, choices=CERTIFICATE_CHOICES, blank=True)
    certificate_other = models.CharField(max_length=120, blank=True)
    graduation_year = models.PositiveIntegerField(null=True, blank=True)
    occupation = models.CharField(max_length=160, blank=True)
    employer = models.CharField(max_length=160, blank=True)
    phone = models.CharField(max_length=40)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    state_of_origin = models.CharField(max_length=60, blank=True)
    lga_of_origin = models.CharField(max_length=100, blank=True)
    photograph = models.ImageField(upload_to="members/", blank=True, null=True)
    date_of_birth = models.DateField(null=True, blank=True, help_text="The full date is stored privately. Public birthday reminders must show day and month only.")
    birthday_reminder_visible = models.BooleanField(default=False, help_text="Member explicitly opts in to show a day/month birthday reminder to other members.")
    joined_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=12, choices=STATUS, default="PENDING")
    secretary_approved = models.BooleanField(default=False)
    secretary_approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="secretary_approved_members")
    secretary_approved_at = models.DateTimeField(null=True, blank=True)
    chairman_approved = models.BooleanField(default=False)
    chairman_approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="chairman_approved_members")
    chairman_approved_at = models.DateTimeField(null=True, blank=True)
    directory_visible = models.BooleanField(default=True)
    consent_to_contact = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    def save(self, *args, **kwargs):
        # Prevent pasted/imported line-break escape artefacts from leaking into names.
        import re
        for attr in ("surname", "other_name", "first_name"):
            value = getattr(self, attr, "") or ""
            value = value.replace("\\n", " ").replace("\\r", " ")
            value = re.sub(r"[\r\n\t]+", " ", value)
            value = re.sub(r"\s+", " ", value).strip()
            setattr(self, attr, value)
        if not self.membership_no:
            self.membership_no = f"UBAAKW{type(self).objects.count() + 1:03d}"

        # full_name is always stored in the canonical order:
        # First Name + Other Name + Surname (omitting blank components).
        parts = [
            (self.first_name or "").strip(),
            (self.other_name or "").strip(),
            (self.surname or "").strip(),
        ]
        structured = " ".join(part for part in parts if part)
        if structured:
            self.full_name = structured

        # Keep full_name in sync when callers use save(update_fields=...)
        # to update any of the structured name fields.
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and set(update_fields).intersection(
            {"first_name", "other_name", "surname"}
        ):
            kwargs["update_fields"] = set(update_fields) | {"full_name"}

        super().save(*args, **kwargs)
    @property
    def birthday_day_month(self):
        return self.date_of_birth.strftime("%d %B") if self.date_of_birth else ""
    def __str__(self): return f"{self.full_name} ({self.membership_no or 'Pending'})"

class Announcement(models.Model):
    title = models.CharField(max_length=220)
    body = models.TextField()
    publish_from = models.DateTimeField(default=timezone.now)
    publish_until = models.DateTimeField(null=True, blank=True)
    attachment = models.FileField(upload_to="announcements/", blank=True, null=True)
    pinned = models.BooleanField(default=False)
    published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-pinned", "-publish_from"]
    def __str__(self): return self.title

class Meeting(models.Model):
    title = models.CharField(max_length=180, default="General Meeting")
    starts_at = models.DateTimeField()
    host_name = models.CharField(max_length=160, blank=True)
    venue = models.CharField(max_length=180)
    address = models.TextField()
    contact_phone = models.CharField(max_length=40, blank=True)
    map_url = models.URLField(blank=True)
    notes = models.TextField(blank=True)
    completed = models.BooleanField(default=False)
    class Meta: ordering = ["starts_at"]
    def __str__(self): return f"{self.title} – {self.starts_at:%d %b %Y}"

class MediaItem(models.Model):
    TYPES = [("PHOTO","Photograph"),("VIDEO","Video")]
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    media_type = models.CharField(max_length=8, choices=TYPES)
    image = models.ImageField(upload_to="gallery/photos/", blank=True, null=True)
    video = models.FileField(upload_to="gallery/videos/", blank=True, null=True)
    external_video_url = models.URLField(blank=True)
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    published = models.BooleanField(default=True)
    def __str__(self): return self.title

class DownloadItem(models.Model):
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    file = models.FileField(upload_to="downloads/")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    published = models.BooleanField(default=True)
    thrift_report = models.BooleanField(default=False, help_text="Thrift schedule/report: show in general Downloads to non-Thrift-Committee users only.")
    def __str__(self): return self.title

class DiaryEntry(models.Model):
    TYPES = [("BIRTHDAY","Birthday"),("ANNIVERSARY","Anniversary"),("ACHIEVEMENT","Achievement"),("CONDOLENCE","Condolence"),("OTHER","Other")]
    member = models.ForeignKey(Member, on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=180)
    entry_type = models.CharField(max_length=14, choices=TYPES, default="OTHER")
    event_date = models.DateField()
    details = models.TextField(blank=True)
    visible_to_members = models.BooleanField(default=True)
    published = models.BooleanField(default=False)
    def __str__(self): return self.title

class FinancialAssessment(models.Model):
    TYPES = [("DUES","Membership Dues (Monthly)"),("LEVY","Special Levy")]
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="assessments")
    assessment_type = models.CharField(max_length=8, choices=TYPES)
    description = models.CharField(max_length=180)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    session = models.CharField(max_length=20, blank=True)
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return f"{self.member} – {self.description}"

class ContributionActivity(models.Model):
    """Association-wide contribution assessment; separate from the Thrift scheme."""
    TYPES = [("DUES", "Annual Dues"), ("LEVY", "Special Levy"), ("OCCASION", "Occasion Support"),
             ("WELFARE", "Member Welfare"), ("VISIT", "Member Visit"), ("DONATION", "Donation"),
             ("OTHER", "Other")]
    title = models.CharField(max_length=180)
    contribution_type = models.CharField(max_length=12, choices=TYPES, default="OTHER")
    other_description = models.CharField(max_length=180, blank=True)
    description = models.TextField(blank=True)
    minimum_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    due_date = models.DateField(null=True, blank=True)
    activity_date = models.DateField(default=timezone.localdate)
    financial_year = models.PositiveIntegerField(default=current_financial_year)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_contribution_activities")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-activity_date", "-created_at"]
    def __str__(self): return self.title

class Payment(models.Model):
    STATUS = [("PENDING","Pending"),("REVIEW","Awaiting bank verification"),("SUCCESS","Successful"),("FAILED","Failed"),("MANUAL","Manual")]
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="payments")
    assessment = models.ForeignKey(FinancialAssessment, on_delete=models.SET_NULL, null=True, blank=True)
    contribution_activity = models.ForeignKey(ContributionActivity, on_delete=models.PROTECT, null=True, blank=True, related_name="payments")
    reference = models.CharField(max_length=100, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payer_name = models.CharField(max_length=180, blank=True)
    payment_date = models.DateField(null=True, blank=True)
    months_covered = models.PositiveSmallIntegerField(default=1, help_text="Number of monthly dues periods covered by this payment.")
    coverage_start = models.DateField(null=True, blank=True)
    coverage_end = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="PENDING")
    channel = models.CharField(max_length=30, default="PAYSTACK")
    payment_method = models.CharField(max_length=12, choices=[("ONLINE","Online"),("BANK","Bank/Transfer"),("CASH","Cash")], default="ONLINE")
    evidence = models.FileField(upload_to="payment_evidence/%Y/%m/", blank=True)
    transaction_message = models.TextField(blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    gateway_response = models.TextField(blank=True)
    collection_account_id_snapshot = models.PositiveIntegerField(null=True, blank=True)
    bank_name_snapshot = models.CharField(max_length=120, blank=True)
    account_name_snapshot = models.CharField(max_length=180, blank=True)
    account_number_snapshot = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return f"{self.reference} – {self.status}"

class FinancialYearOpening(models.Model):
    financial_year = models.PositiveIntegerField(unique=True)
    opening_bank_balance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    opening_cash_balance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    opening_date = models.DateField(default=timezone.localdate)
    notes = models.TextField(blank=True)
    entered_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: ordering = ["-financial_year"]
    def __str__(self): return f"{self.financial_year} opening balances"

class Expenditure(models.Model):
    PAYMENT_METHODS = [("BANK", "Bank/Transfer"), ("CASH", "Cash"), ("OTHER", "Other")]
    expenditure_date = models.DateField(default=timezone.localdate)
    category = models.CharField(max_length=120)
    description = models.TextField()
    payee = models.CharField(max_length=180, blank=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    payment_method = models.CharField(max_length=10, choices=PAYMENT_METHODS, default="BANK")
    reference = models.CharField(max_length=120, blank=True)
    evidence = models.FileField(upload_to="expenditure_evidence/%Y/%m/", blank=True)
    financial_year = models.PositiveIntegerField()
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-expenditure_date", "-created_at"]
    def __str__(self): return f"{self.category} – {self.amount}"

class BankStatementImport(models.Model):
    """Uploaded bank statement file and the transaction lines imported from it."""
    bank_name = models.CharField(max_length=140)
    account_label = models.CharField(max_length=140, blank=True, help_text="Use a masked account label; never store full card/PIN details.")
    period_start = models.DateField()
    period_end = models.DateField()
    statement_file = models.FileField(upload_to="bank_statements/%Y/")
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    imported_rows = models.PositiveIntegerField(default=0)
    notes = models.TextField(blank=True)
    class Meta:
        ordering = ["-period_end", "-uploaded_at"]
    def __str__(self): return f"{self.bank_name}: {self.period_start} to {self.period_end}"

class BankStatementLine(models.Model):
    STATUS = [("UNMATCHED", "Unmatched"), ("MATCHED", "Matched"), ("IGNORED", "Ignored")]
    statement = models.ForeignKey(BankStatementImport, on_delete=models.CASCADE, related_name="lines")
    transaction_date = models.DateField()
    description = models.CharField(max_length=255, blank=True)
    reference = models.CharField(max_length=120, blank=True)
    credit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    debit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    matched_payment = models.OneToOneField(Payment, on_delete=models.SET_NULL, null=True, blank=True, related_name="bank_statement_match")
    status = models.CharField(max_length=12, choices=STATUS, default="UNMATCHED")
    reconciled_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    reconciled_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    class Meta:
        ordering = ["transaction_date", "id"]
    def __str__(self): return f"{self.transaction_date} | {self.reference or self.description} | {self.credit}"

class BankAlertVerification(models.Model):
    """Officer-recorded bank alert used when a statement is not yet available."""
    payment = models.OneToOneField(Payment, on_delete=models.PROTECT, related_name="bank_alert_verification")
    bank_name = models.CharField(max_length=140)
    account_label = models.CharField(max_length=180, blank=True)
    transaction_date = models.DateField(null=True, blank=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    sender_name = models.CharField(max_length=180, blank=True)
    transaction_reference = models.CharField(max_length=140, blank=True)
    narration = models.TextField(blank=True)
    pasted_alert = models.TextField()
    verified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    verified_at = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)
    class Meta:
        ordering = ["-verified_at"]
    def __str__(self):
        return f"{self.bank_name} alert for {self.payment.reference}"


class MemberDiaryNote(models.Model):
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="private_diary")
    entry_date = models.DateField(default=timezone.localdate)
    title = models.CharField(max_length=180)
    notes = models.TextField(blank=True)
    reminder_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-entry_date"]
    def __str__(self): return self.title


class MeetingMinutes(models.Model):
    """Approved meeting minutes available for members and visitors to download."""
    meeting = models.ForeignKey(Meeting, on_delete=models.SET_NULL, null=True, blank=True, related_name="minutes")
    title = models.CharField(max_length=220)
    meeting_date = models.DateField()
    dedication = models.CharField(max_length=220, blank=True, help_text="Optional dedication or acknowledgement to appear with the minutes record.")
    summary = models.TextField(blank=True)
    document = models.FileField(upload_to="meeting_minutes/%Y/")
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    published = models.BooleanField(default=False)
    class Meta:
        ordering = ["-meeting_date", "title"]
        verbose_name = "Meeting Minutes"
        verbose_name_plural = "Meeting Minutes"
    def __str__(self): return f"{self.title} ({self.meeting_date:%d %b %Y})"

class MeetingAttendance(models.Model):
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="attendance")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="meeting_attendance")
    attended = models.BooleanField(default=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    notes = models.CharField(max_length=255, blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["meeting", "member"], name="unique_member_meeting_attendance")]
        ordering = ["member__full_name"]
    def __str__(self): return f"{self.member} – {self.meeting}"

class WelfareRequest(models.Model):
    STATUS = [("NEW","New"),("REVIEW","Under review"),("APPROVED","Approved"),("DECLINED","Declined"),("CLOSED","Closed")]
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="welfare_requests")
    subject = models.CharField(max_length=180)
    details = models.TextField()
    requested_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="NEW")
    confidential = models.BooleanField(default=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_welfare_requests")
    decision_notes = models.TextField(blank=True)
    class Meta: ordering = ["-submitted_at"]
    def __str__(self): return f"{self.member.full_name} – {self.subject}"

class EmploymentOpportunity(models.Model):
    title = models.CharField(max_length=220)
    organisation = models.CharField(max_length=180, blank=True)
    location = models.CharField(max_length=160, blank=True)
    description = models.TextField()
    application_url = models.URLField(blank=True)
    closing_date = models.DateField(null=True, blank=True)
    contact_email = models.EmailField(blank=True)
    published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-created_at"]
    def __str__(self): return self.title

class AlumniAward(models.Model):
    recipient = models.ForeignKey(Member, on_delete=models.SET_NULL, null=True, blank=True)
    recipient_name = models.CharField(max_length=160, blank=True, help_text="Use when the recipient is not in the member register.")
    award_title = models.CharField(max_length=180)
    award_year = models.PositiveIntegerField()
    citation = models.TextField(blank=True)
    photograph = models.ImageField(upload_to="awards/", blank=True, null=True)
    published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return f"{self.award_title} – {self.recipient or self.recipient_name}"

class AlumniElection(models.Model):
    STATUS = [("DRAFT","Draft"),("NOMINATIONS","Nominations open"),("VOTING","Voting open"),("CLOSED","Closed"),("ARCHIVED","Archived")]
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    nomination_opens = models.DateTimeField(null=True, blank=True)
    nomination_closes = models.DateTimeField(null=True, blank=True)
    voting_opens = models.DateTimeField(null=True, blank=True)
    voting_closes = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default="DRAFT")
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.title

class ElectionNomination(models.Model):
    election = models.ForeignKey(AlumniElection, on_delete=models.CASCADE, related_name="nominations")
    office = models.CharField(max_length=120)
    candidate = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="election_nominations")
    manifesto = models.TextField(blank=True)
    approved = models.BooleanField(default=False)
    nominated_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["election", "office", "candidate"], name="unique_election_candidate_office")]
    def __str__(self): return f"{self.candidate.full_name} – {self.office}"

class ElectionParticipation(models.Model):
    """Eligibility ledger: records that a member voted, without recording their choice."""
    election = models.ForeignKey(AlumniElection, on_delete=models.CASCADE, related_name="participation_records")
    office = models.CharField(max_length=120)
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="election_participation")
    recorded_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["election", "office", "member"], name="one_participation_per_office")]
        ordering = ["-recorded_at"]
    def __str__(self): return f"Participation: {self.election} / {self.office}"

class ElectionBallot(models.Model):
    """Legacy Version 3 identified ballot table. Kept intact for historical records only."""
    election = models.ForeignKey(AlumniElection, on_delete=models.CASCADE, related_name="ballots")
    office = models.CharField(max_length=120)
    voter = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="legacy_election_ballots")
    candidate = models.ForeignKey(ElectionNomination, on_delete=models.PROTECT, related_name="votes")
    cast_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["election", "office", "voter"], name="one_vote_per_office_per_election")]
    def __str__(self): return f"Legacy identified ballot: {self.election} / {self.office}"

class SecretBallot(models.Model):
    """New anonymous ballot with random UUID key and no voter identity or timestamp."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    election = models.ForeignKey(AlumniElection, on_delete=models.CASCADE, related_name="secret_ballots")
    office = models.CharField(max_length=120)
    candidate = models.ForeignKey(ElectionNomination, on_delete=models.PROTECT, related_name="secret_votes")
    class Meta:
        ordering = ["election_id", "office"]
    def __str__(self): return f"Anonymous ballot: {self.election} / {self.office}"

class AuditTrail(models.Model):
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=80)
    model_name = models.CharField(max_length=120)
    object_id = models.CharField(max_length=80, blank=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-created_at"]
    def __str__(self): return f"{self.action} {self.model_name} #{self.object_id}"


# ---------------------------------------------------------------------------
# Dedicated Thrift Management (kept separate from general Association finance)
# ---------------------------------------------------------------------------
class ThriftCommitteeMember(models.Model):
    ROLE_CHOICES = [("CHAIRMAN","Thrift Committee Chairman"),("SECRETARY","Thrift Committee Secretary"),("MEMBER","Committee Member")]
    # New appointments are made from approved ThriftMember records, not the
    # wider Association Member register. Keep member nullable for legacy rows.
    thrift_member = models.OneToOneField(
        "ThriftMember", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="committee_appointment",
    )
    member = models.OneToOneField(Member, on_delete=models.SET_NULL, null=True, blank=True, related_name="thrift_committee_appointment")
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True, related_name="thrift_committee_role")
    role = models.CharField(max_length=12, choices=ROLE_CHOICES, default="MEMBER")
    active = models.BooleanField(default=True)
    appointed_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        person = (self.thrift_member.full_name if self.thrift_member_id else "") or (
            (self.member.full_name if self.member_id else "") or
            ((self.user.get_full_name() or self.user.username) if self.user_id else "Unlinked committee appointment")
        )
        return f"{person} – {self.get_role_display()}"

class ThriftSettings(models.Model):
    fixed_share_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("1000.00"))
    cutoff_month = models.PositiveSmallIntegerField(default=12, help_text="Last contribution month (1=January ... 12=December) for dividend eligibility.")
    contribution_change_cutoff_month = models.PositiveSmallIntegerField(default=12, help_text="Last calendar month in which members may change their proposed monthly contribution (inclusive).")
    dividend_admin_commission_percent = models.DecimalField(max_digits=6, decimal_places=3, default=Decimal("10.000"))
    member_admin_fee_percent = models.DecimalField(max_digits=7, decimal_places=3, default=Decimal("2.000"))
    nonmember_admin_fee_percent = models.DecimalField(max_digits=7, decimal_places=3, default=Decimal("5.000"))
    member_interest_percent = models.DecimalField(max_digits=7, decimal_places=3, default=Decimal("5.000"))
    nonmember_interest_percent = models.DecimalField(max_digits=7, decimal_places=3, default=Decimal("10.000"))
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    def __str__(self): return "Thrift Scheme Settings"

class ThriftFinancialYear(models.Model):
    STATUS_CHOICES = [("OPEN", "Open"), ("CLOSED", "Closed")]
    year = models.PositiveSmallIntegerField(unique=True)
    status = models.CharField(max_length=8, choices=STATUS_CHOICES, default="OPEN")
    chairman_closed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="thrift_years_closed_as_chairman")
    secretary_closed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="thrift_years_closed_as_secretary")
    closed_at = models.DateTimeField(null=True, blank=True)
    opened_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="thrift_years_opened")
    opened_at = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-year"]

    def __str__(self):
        return f"Thrift Financial Year {self.year} ({self.status})"

class ThriftMember(models.Model):
    STATUS = [("PENDING","Pending approval"),("ACTIVE","Active"),("INACTIVE","Inactive")]
    association_member = models.ForeignKey(Member, on_delete=models.SET_NULL, null=True, blank=True, related_name="thrift_memberships")
    portal_user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="thrift_membership")
    full_name = models.CharField(max_length=180)
    phone = models.CharField(max_length=40)
    bank_name = models.CharField(max_length=100)
    account_name = models.CharField(max_length=180, blank=True)
    account_number = models.CharField(max_length=30)
    proposed_monthly_amount = models.DecimalField(max_digits=12, decimal_places=2)
    joined_on = models.DateField(default=timezone.localdate)
    monthly_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    amount_change_pending = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=STATUS, default="PENDING")
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="approved_thrift_members")
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["full_name"]
    @property
    def number_of_shares(self):
        settings_obj = ThriftSettings.objects.order_by("-updated_at").first()
        unit = settings_obj.fixed_share_amount if settings_obj else Decimal("1000")
        return int((self.monthly_amount or self.proposed_monthly_amount) / unit) if unit else 0
    @property
    def total_amount_paid(self):
        return self.month_allocations.aggregate(v=Sum("amount"))["v"] or Decimal("0")
    def __str__(self): return self.full_name

class ThriftContributionRate(models.Model):
    member = models.ForeignKey(ThriftMember, on_delete=models.CASCADE, related_name="contribution_rates")
    effective_from = models.DateField(help_text="First day of the month from which this approved monthly amount applies.")
    monthly_amount = models.DecimalField(max_digits=12, decimal_places=2)
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    approved_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["member","effective_from"]
        constraints = [models.UniqueConstraint(fields=["member","effective_from"], name="unique_thrift_rate_effective_month")]
    def __str__(self): return f"{self.member.full_name}: ₦{self.monthly_amount} from {self.effective_from:%b %Y}"

class ThriftPayment(models.Model):
    METHOD = [("ONLINE","Online payment"),("BANK","Bank/Transfer"),("CASH","Cash")]
    STATUS = [("PENDING","Awaiting review"),("APPROVED","Approved"),("REJECTED","Rejected")]
    member = models.ForeignKey(ThriftMember, on_delete=models.PROTECT, related_name="payments")
    payment_date = models.DateField(default=timezone.localdate)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(max_length=10, choices=METHOD)
    reference = models.CharField(max_length=100, blank=True)
    transaction_message = models.TextField(blank=True)
    evidence = models.FileField(upload_to="thrift/evidence/%Y/%m/", blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="PENDING")
    chairman_approved = models.BooleanField(default=False)
    chairman_approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="thrift_chairman_approvals")
    secretary_approved = models.BooleanField(default=False)
    secretary_approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="thrift_secretary_approvals")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="thrift_payments_created")
    payer_name = models.CharField(max_length=180, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    collection_account_id_snapshot = models.PositiveIntegerField(null=True, blank=True)
    bank_name_snapshot = models.CharField(max_length=120, blank=True)
    account_name_snapshot = models.CharField(max_length=180, blank=True)
    account_number_snapshot = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-payment_date","-id"]
    def __str__(self): return f"{self.member.full_name} – {self.amount} ({self.status})"

class ThriftMonthAllocation(models.Model):
    member = models.ForeignKey(ThriftMember, on_delete=models.PROTECT, related_name="month_allocations")
    payment = models.ForeignKey(ThriftPayment, on_delete=models.PROTECT, related_name="allocations")
    year = models.PositiveSmallIntegerField()
    month = models.PositiveSmallIntegerField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    class Meta:
        ordering = ["year","month","id"]
    def __str__(self): return f"{self.member.full_name} – {self.year}/{self.month:02d}"

class ThriftLoan(models.Model):
    STATUS = [("ACTIVE","Active"),("PAID","Paid")]
    borrower_name = models.CharField(max_length=180)
    member = models.ForeignKey(ThriftMember, on_delete=models.SET_NULL, null=True, blank=True, related_name="loans")
    is_member = models.BooleanField(default=True)
    principal_original = models.DecimalField(max_digits=14, decimal_places=2)
    principal_balance = models.DecimalField(max_digits=14, decimal_places=2)
    interest_rate_monthly = models.DecimalField(max_digits=7, decimal_places=3)
    admin_fee_rate = models.DecimalField(max_digits=7, decimal_places=3)
    admin_fee_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    interest_due = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    disbursed_on = models.DateField(default=timezone.localdate)
    last_interest_date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=8, choices=STATUS, default="ACTIVE")
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    borrower_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="thrift_borrower_loans")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["status","borrower_name"]
    @property
    def total_outstanding(self): return self.principal_balance + self.interest_due
    def __str__(self): return f"{self.borrower_name} – {self.principal_balance}"

class ThriftLoanSurety(models.Model):
    """A registered association member guaranteeing an active thrift loan."""
    loan = models.ForeignKey(ThriftLoan, on_delete=models.CASCADE, related_name="sureties")
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="thrift_surety_obligations")
    signed_at = models.DateTimeField(auto_now_add=True)
    notes = models.CharField(max_length=255, blank=True)
    class Meta:
        ordering = ["member__full_name"]
        constraints = [models.UniqueConstraint(fields=["loan", "member"], name="unique_thrift_loan_surety")]
    def __str__(self):
        return f"{self.member.full_name} – surety for {self.loan.borrower_name}"


class ThriftLoanRepayment(models.Model):
    loan = models.ForeignKey(ThriftLoan, on_delete=models.PROTECT, related_name="repayments")
    paid_on = models.DateField(default=timezone.localdate)
    principal_paid = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    interest_paid = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    reference = models.CharField(max_length=100, blank=True, unique=True, null=True)
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    payment_method = models.CharField(max_length=10, choices=[("ONLINE","Online"),("BANK","Bank/Transfer"),("CASH","Cash")], default="CASH")
    status = models.CharField(max_length=12, choices=[("PENDING","Pending approval"),("APPROVED","Approved"),("REJECTED","Rejected")], default="APPROVED")
    payer_name = models.CharField(max_length=180, blank=True)
    evidence = models.FileField(upload_to="thrift/loan_repayments/%Y/%m/", blank=True)
    transaction_message = models.TextField(blank=True)
    chairman_approved = models.BooleanField(default=False)
    secretary_approved = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)
    collection_account_id_snapshot = models.PositiveIntegerField(null=True, blank=True)
    bank_name_snapshot = models.CharField(max_length=120, blank=True)
    account_name_snapshot = models.CharField(max_length=180, blank=True)
    account_number_snapshot = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return f"{self.loan.borrower_name} repayment {self.paid_on}"

class ThriftLoanSnapshot(models.Model):
    loan = models.ForeignKey(ThriftLoan, on_delete=models.CASCADE, related_name="snapshots")
    snapshot_date = models.DateField()
    principal_balance = models.DecimalField(max_digits=14, decimal_places=2)
    interest_due = models.DecimalField(max_digits=14, decimal_places=2)
    total_outstanding = models.DecimalField(max_digits=14, decimal_places=2)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["loan","snapshot_date"], name="unique_thrift_loan_snapshot")]
        ordering = ["-snapshot_date"]

class ThriftOtherIncome(models.Model):
    income_date = models.DateField(default=timezone.localdate)
    source = models.CharField(max_length=180)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-income_date","-id"]
    def __str__(self): return f"{self.source} – ₦{self.amount}"

class ThriftDividendRun(models.Model):
    year = models.PositiveSmallIntegerField()
    total_income = models.DecimalField(max_digits=16, decimal_places=2)
    total_admin_fees = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    total_interest = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    total_expenditure = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    admin_commission_percent = models.DecimalField(max_digits=7, decimal_places=3)
    admin_commission_cap = models.DecimalField(max_digits=16, decimal_places=2)
    admin_commission_taken = models.DecimalField(max_digits=16, decimal_places=2)
    additional_income = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    distributable_income = models.DecimalField(max_digits=16, decimal_places=2)
    total_shares = models.DecimalField(max_digits=16, decimal_places=3)
    dividend_per_share = models.DecimalField(max_digits=16, decimal_places=4)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)
    def __str__(self): return f"Thrift dividend {self.year}"

class ThriftDividendLine(models.Model):
    run = models.ForeignKey(ThriftDividendRun, on_delete=models.CASCADE, related_name="lines")
    member = models.ForeignKey(ThriftMember, on_delete=models.PROTECT, related_name="dividend_lines")
    shares = models.DecimalField(max_digits=12, decimal_places=3)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    eligible = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["run","member"], name="unique_thrift_dividend_member")]




class CollectionBankAccount(models.Model):
    SCOPE_CHOICES = [("ASSOCIATION", "Association"), ("THRIFT", "Thrift")]
    CATEGORY_CHOICES = [
        ("DUES", "Membership dues"), ("LEVY", "Special levy"), ("ASSOCIATION_OTHER", "Other Association collections"),
        ("THRIFT_CONTRIBUTION", "Thrift contributions"), ("LOAN_REPAYMENT", "Thrift loan repayments"),
        ("LOAN_ADMIN_FEE", "Thrift loan administration fees"),
    ]
    scope = models.CharField(max_length=12, choices=SCOPE_CHOICES)
    category = models.CharField(max_length=24, choices=CATEGORY_CHOICES)
    bank_name = models.CharField(max_length=120, blank=True)
    account_name = models.CharField(max_length=180, blank=True)
    account_number = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True)
    notes = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_collection_accounts")
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="updated_collection_accounts")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["scope", "category", "bank_name", "account_name"]
    @property
    def is_complete(self):
        return bool(self.bank_name.strip() and self.account_name.strip() and self.account_number.strip())
    def __str__(self):
        return f"{self.bank_name} – {self.account_name} ({self.account_number})"


class MemberProfileChangeRequest(models.Model):
    STATUS = [("PENDING", "Pending"), ("APPROVED", "Approved"), ("REJECTED", "Rejected")]
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="profile_change_requests")
    proposed_phone = models.CharField(max_length=40, blank=True)
    proposed_email = models.EmailField(blank=True)
    proposed_address = models.TextField(blank=True)
    proposed_birthday_reminder_visible = models.BooleanField(default=False)
    proposed_photograph = models.ImageField(upload_to="member_profile_pending/%Y/%m/", blank=True, null=True)
    status = models.CharField(max_length=10, choices=STATUS, default="PENDING")
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_member_profile_changes")
    review_note = models.TextField(blank=True)
    class Meta:
        ordering = ["-submitted_at"]
    def __str__(self): return f"Profile update: {self.member.full_name} ({self.status})"
