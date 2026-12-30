from django import forms
from decimal import Decimal
from .models import (Member, FinancialAssessment, MediaItem, MemberDiaryNote, MeetingMinutes, Executive, PastExecutive,
                     SiteSettings, Announcement, DownloadItem, EmploymentOpportunity, AlumniAward)
from .nigeria_locations import NIGERIAN_STATES, STATE_LGAS, get_lgas

class MemberRegistrationForm(forms.ModelForm):
    state_of_origin = forms.ChoiceField(
        choices=[("", "Select State of Origin")] + [(s, s) for s in NIGERIAN_STATES],
        required=False,
        widget=forms.Select(attrs={"class": "form-select", "id": "id_state_of_origin"}),
    )
    lga_of_origin = forms.ChoiceField(
        choices=[("", "Select Local Government Area")],
        required=False,
        widget=forms.Select(attrs={"class": "form-select", "id": "id_lga_of_origin"}),
    )

    class Meta:
        model = Member
        fields = [
            "surname", "other_name", "first_name", "phone", "email", "address",
            "date_of_birth", "graduation_year", "course_of_study",
            "certificate_obtained", "certificate_other", "state_of_origin",
            "lga_of_origin", "photograph", "birthday_reminder_visible", "consent_to_contact",
        ]
        labels = {
            "surname": "Surname",
            "other_name": "Other Name",
            "first_name": "First Name",
            "phone": "Phone Number (Compulsory)",
            "email": "Email Address (Important, but not compulsory)",
            "date_of_birth": "Date of Birth",
            "graduation_year": "Year of Graduation",
            "course_of_study": "Course of Study",
            "certificate_obtained": "Certificate Obtained",
            "certificate_other": "Specify Certificate",
            "photograph": "Passport Photograph",
            "birthday_reminder_visible": "Show birthday reminder (day and month only)",
            "consent_to_contact": "Consent to be contacted",
        }
        widgets = {
            "date_of_birth": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "graduation_year": forms.NumberInput(attrs={"class": "form-control", "min": "1950", "max": "2100", "placeholder": "e.g. 2005"}),
            "photograph": forms.ClearableFileInput(attrs={"accept": "image/*", "id": "id_photograph"}),
            "address": forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
            "course_of_study": forms.TextInput(attrs={"class": "form-control"}),
            "certificate_other": forms.TextInput(attrs={"class": "form-control", "placeholder": "Specify other certificate"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name not in ("state_of_origin", "lga_of_origin"):
                css_class = "form-check-input" if isinstance(field.widget, forms.CheckboxInput) else "form-control"
                field.widget.attrs.setdefault("class", css_class)
        self.fields["phone"].required = True
        self.fields["email"].required = False
        self.fields["surname"].required = True
        self.fields["first_name"].required = True
        selected_state = self.data.get("state_of_origin") or getattr(self.instance, "state_of_origin", "")
        if selected_state in STATE_LGAS:
            self.fields["lga_of_origin"].choices = [("", "Select Local Government Area")] + [(x, x) for x in get_lgas(selected_state)]

    def clean_photograph(self):
        image = self.cleaned_data.get("photograph")
        if image and image.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Passport photograph must not exceed 5 MB.")
        return image

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("certificate_obtained") == "OTHER" and not cleaned.get("certificate_other", "").strip():
            self.add_error("certificate_other", "Please specify the certificate obtained.")
        if cleaned.get("certificate_obtained") != "OTHER":
            cleaned["certificate_other"] = ""
        state = cleaned.get("state_of_origin")
        lga = cleaned.get("lga_of_origin")
        if lga and state and lga not in get_lgas(state):
            self.add_error("lga_of_origin", "Select a valid LGA for the selected state.")
        if lga and not state:
            self.add_error("state_of_origin", "Select the state before selecting an LGA.")
        return cleaned

class MediaUploadForm(forms.ModelForm):
    class Meta:
        model = MediaItem
        fields = ["title","description","media_type","image","video","external_video_url","published"]
        widgets = {
            "image": forms.ClearableFileInput(attrs={"accept": "image/*", "class": "form-control"}),
            "video": forms.ClearableFileInput(attrs={"accept": "video/*", "class": "form-control"}),
        }

class MemberDiaryForm(forms.ModelForm):
    class Meta:
        model = MemberDiaryNote
        fields = ["entry_date","title","notes","reminder_date"]
        widgets = {"entry_date": forms.DateInput(attrs={"type":"date"}),"reminder_date": forms.DateInput(attrs={"type":"date"})}

class MeetingMinutesForm(forms.ModelForm):
    class Meta:
        model = MeetingMinutes
        fields = ["meeting", "title", "meeting_date", "dedication", "summary", "document", "published"]
        widgets = {"meeting_date": forms.DateInput(attrs={"type": "date"})}
    def clean_document(self):
        uploaded = self.cleaned_data["document"]
        allowed = (".pdf", ".doc", ".docx", ".odt")
        if uploaded and not uploaded.name.lower().endswith(allowed):
            raise forms.ValidationError("Upload minutes as PDF, DOC, DOCX or ODT.")
        return uploaded


EXCO_POSITIONS = [
    ("Chairman", "Chairman"),
    ("Vice Chairmen", "Vice Chairmen"),
    ("Vice Chairman", "Vice Chairman (legacy entry)"),
    ("Secretary", "Secretary"),
    ("Assistant Secretary", "Assistant Secretary"),
    ("Financial Secretary", "Financial Secretary"),
    ("PRO", "PRO (Public Relations Officer)"),
    ("Ex-Officio", "Ex-Officio"),
    ("Treasurer", "Treasurer"),
    # Retain the former long-form value so existing entries remain compatible.
    ("Public Relations Officer", "Public Relations Officer (legacy entry)"),
    ("Welfare Officer", "Welfare Officer"),
    ("Social Secretary", "Social Secretary"),
    ("Provost", "Provost"),
    ("Other", "Other"),
]
class ExecutiveForm(forms.ModelForm):
    member = forms.ModelChoiceField(
        queryset=Member.objects.none(),
        required=True,
        label="Select Registered Member",
        widget=forms.Select(attrs={"class": "form-select", "id": "id_member"}),
    )
    photo_source = forms.ChoiceField(
        choices=[("PROFILE", "Use photograph in member profile"), ("FILE", "Choose photograph from device"), ("CAMERA", "Capture photograph with camera")],
        required=False,
        initial="PROFILE",
        label="Photograph source",
        widget=forms.Select(attrs={"class": "form-select", "id": "id_photo_source"}),
    )
    position = forms.ChoiceField(choices=EXCO_POSITIONS, widget=forms.Select(attrs={"class":"form-select"}))
    class Meta:
        model = Executive
        fields = ["member", "name", "position", "biography", "show_biography", "photograph", "email", "phone",
                  "term_start_year", "term_end_year", "display_order", "active"]
        widgets = {
            "name": forms.TextInput(attrs={"class":"form-control", "readonly": "readonly", "id":"id_name"}),
            "biography": forms.Textarea(attrs={"class":"form-control", "rows":5, "placeholder":"Paste or type the biography here."}),
            "show_biography": forms.CheckboxInput(attrs={"class":"form-check-input"}),
            "photograph": forms.ClearableFileInput(attrs={"accept":"image/*", "class":"form-control", "id":"id_exco_photograph"}),
            "email": forms.EmailInput(attrs={"class":"form-control", "readonly":"readonly", "id":"id_email"}),
            "phone": forms.TextInput(attrs={"class":"form-control", "readonly":"readonly", "id":"id_phone"}),
            "term_start_year": forms.NumberInput(attrs={"class":"form-control", "min":1950, "max":2100}),
            "term_end_year": forms.NumberInput(attrs={"class":"form-control", "min":1950, "max":2100}),
            "display_order": forms.NumberInput(attrs={"class":"form-control"}),
            "active": forms.CheckboxInput(attrs={"class":"form-check-input"}),
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["member"].queryset = Member.objects.filter(status="ACTIVE").order_by("full_name")
        if self.instance and self.instance.pk and self.instance.member_id:
            self.initial["member"] = self.instance.member_id
        if self.instance and self.instance.pk:
            self.initial["photo_source"] = "PROFILE" if self.instance.member_id else "FILE"
        self.fields["biography"].required = False
        self.fields["photograph"].required = False

class PastLeadershipForm(forms.ModelForm):
    # Select an existing, approved alumni member. The selected member's
    # registered name and passport photograph are used by default.
    member = forms.ModelChoiceField(
        queryset=Member.objects.none(),
        required=True,
        label="Registered member",
        empty_label="Search/select a registered member",
        widget=forms.Select(attrs={"class": "form-select", "id": "id_member"}),
    )

    class Meta:
        model = PastExecutive
        fields = ["position", "year_started", "year_ended", "biography", "photograph", "display_order"]
        widgets = {
            "position": forms.Select(attrs={"class": "form-select"}),
            "year_started": forms.NumberInput(attrs={"class": "form-control", "min": 1950, "max": 2100}),
            "year_ended": forms.NumberInput(attrs={"class": "form-control", "min": 1950, "max": 2100}),
            "biography": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "photograph": forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "user", "class": "form-control", "data-camera-input": "1"}),
            "display_order": forms.NumberInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["member"].queryset = Member.objects.filter(status="ACTIVE").order_by("surname", "first_name", "full_name")
        self.fields["biography"].required = False
        self.fields["photograph"].required = False
        self.fields["display_order"].required = False
        if self.instance and self.instance.pk:
            matched = self.fields["member"].queryset.filter(full_name=self.instance.name).first()
            if matched:
                self.initial["member"] = matched.pk

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("year_started"), cleaned.get("year_ended")
        if start and end and end < start:
            self.add_error("year_ended", "Year ended cannot be earlier than year started.")
        return cleaned

    def save(self, commit=True):
        obj = super().save(commit=False)
        member = self.cleaned_data["member"]
        obj.name = member.full_name or " ".join(
            part for part in [member.surname, member.first_name, member.other_name] if part
        )
        # An explicitly uploaded replacement photograph takes precedence.
        # Otherwise use the member's existing registered passport photograph.
        if not self.cleaned_data.get("photograph") and member.photograph:
            obj.photograph = member.photograph
        if commit:
            obj.save()
            self.save_m2m()
        return obj

class SiteSettingsForm(forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = ["branch_name","tagline","about_title","about_text","mission","vision",
                  "chairman_message","logo","whatsapp_url","facebook_url","instagram_url",
                  "x_url","linkedin_url","youtube_url","tiktok_url","worldwide_url",
                  "anthem_audio_url","anthem_video_url","contact_email","contact_phone"]
        widgets = {
            "about_text": forms.Textarea(attrs={"class":"form-control","rows":6}),
            "mission": forms.Textarea(attrs={"class":"form-control","rows":3}),
            "vision": forms.Textarea(attrs={"class":"form-control","rows":3}),
            "chairman_message": forms.Textarea(attrs={"class":"form-control","rows":4}),
            "logo": forms.ClearableFileInput(attrs={"class":"form-control","accept":"image/*"}),
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class AnnouncementForm(forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ["title", "body", "publish_from", "publish_until", "attachment", "pinned", "published"]
        widgets = {
            "body": forms.Textarea(attrs={"rows": 6, "class": "form-control"}),
            "publish_from": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "form-control"}),
            "publish_until": forms.DateTimeInput(attrs={"type": "datetime-local", "class": "form-control"}),
            "attachment": forms.ClearableFileInput(attrs={"class": "form-control"}),
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-check-input" if isinstance(field.widget, forms.CheckboxInput) else "form-control")


class DownloadItemForm(forms.ModelForm):
    class Meta:
        model = DownloadItem
        fields = ["title", "description", "file", "published"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
                   "file": forms.ClearableFileInput(attrs={"class": "form-control"})}
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-check-input" if isinstance(field.widget, forms.CheckboxInput) else "form-control")


class EmploymentOpportunityForm(forms.ModelForm):
    class Meta:
        model = EmploymentOpportunity
        fields = ["title", "organisation", "location", "description", "application_url", "closing_date", "contact_email", "published"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 6, "class": "form-control"}),
            "closing_date": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-check-input" if isinstance(field.widget, forms.CheckboxInput) else "form-control")


class AlumniAwardForm(forms.ModelForm):
    class Meta:
        model = AlumniAward
        fields = ["recipient", "recipient_name", "award_title", "award_year", "citation", "photograph", "published"]
        widgets = {
            "citation": forms.Textarea(attrs={"rows": 4, "class": "form-control"}),
            "photograph": forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "user", "class": "form-control"}),
            "award_year": forms.NumberInput(attrs={"min": 1950, "max": 2100, "class": "form-control"}),
        }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-check-input" if isinstance(field.widget, forms.CheckboxInput) else "form-control")


class BankPaymentSubmissionForm(forms.Form):
    payer_name = forms.CharField(max_length=180, required=True, label="Name of person who made payment",
        widget=forms.TextInput(attrs={"class":"form-control", "placeholder":"Enter payer's full name", "autocomplete":"name"}))
    payment_date = forms.DateField(required=True, label="Date payment was made",
        widget=forms.DateInput(attrs={"class":"form-control", "type":"date"}))
    assessment = forms.ModelChoiceField(queryset=FinancialAssessment.objects.none(), required=False,
        widget=forms.Select(attrs={"class":"form-select"}))
    amount = forms.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"),
        widget=forms.NumberInput(attrs={"class":"form-control","step":"0.01","min":"0.01","placeholder":"Enter amount paid"}))
    reference = forms.CharField(max_length=100, required=False,
        widget=forms.TextInput(attrs={"class":"form-control","placeholder":"Bank teller / transfer reference"}))
    transaction_message = forms.CharField(required=False,
        widget=forms.Textarea(attrs={"class":"form-control","rows":5,"placeholder":"Paste bank alert SMS or transaction message here"}))
    evidence = forms.FileField(required=False, widget=forms.ClearableFileInput(attrs={"class":"form-control",
        "accept":".jpg,.jpeg,.png,.pdf"}))
    def __init__(self, *args, member=None, **kwargs):
        super().__init__(*args, **kwargs)
        from django.utils import timezone
        self.fields["payment_date"].initial = timezone.localdate()
        if member:
            self.fields["payer_name"].initial = member.full_name
            self.fields["assessment"].queryset = member.assessments.exclude(assessment_type="THRIFT").order_by("-created_at")
            self.fields["assessment"].label = "Assessment (optional)"
            self.fields["assessment"].label_from_instance = lambda obj: f"{obj.get_assessment_type_display()} — {obj.description} — ₦{obj.amount:,.2f}"
    def clean(self):
        data = super().clean()
        if not data.get("evidence") and not (data.get("transaction_message") or "").strip():
            raise forms.ValidationError("Upload a payment evidence file or paste the bank alert/message.")
        return data


class MemberProfileChangeForm(forms.Form):
    phone = forms.CharField(max_length=40, required=True, widget=forms.TextInput(attrs={"class": "form-control"}))
    email = forms.EmailField(required=False, widget=forms.EmailInput(attrs={"class": "form-control"}))
    address = forms.CharField(required=False, widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}))
    photograph = forms.ImageField(required=False, widget=forms.ClearableFileInput(attrs={"class": "form-control", "accept": "image/*"}))
    birthday_reminder_visible = forms.BooleanField(required=False, label="Allow my birthday (day and month only) to appear in member celebrations")
    def clean_photograph(self):
        image = self.cleaned_data.get("photograph")
        if image and image.size > 5 * 1024 * 1024: raise forms.ValidationError("Photograph must not exceed 5 MB.")
        return image
