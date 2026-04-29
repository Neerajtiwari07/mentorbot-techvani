from django import forms
from .models import Course, EmailCampaign, Student


class StudentRegistrationForm(forms.Form):
    COURSE_CHOICES = [
        ("python_full_stack", "Python Full Stack"),
        ("java_full_stack", "Java Full Stack"),
        ("mern_stack", "MERN Stack"),
        ("aiml", "AI / ML"),
        ("data_science", "Data Science"),
    ]

    name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Enter full name"}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": "form-control", "placeholder": "Enter email"}),
    )
    phone_number = forms.CharField(
        required=False,
        max_length=20,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Enter phone number"}),
    )
    course = forms.ChoiceField(
        choices=COURSE_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    fee_total = forms.IntegerField(
        min_value=0,
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": "Enter total fee"}),
    )
    fees_paid = forms.IntegerField(
        min_value=0,
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": "Enter paid fee"}),
    )
    notifications_enabled = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        active_courses = Course.objects.filter(is_active=True).values_list("code", "name")
        if active_courses:
            self.fields["course"].choices = list(active_courses)

    def clean_name(self):
        return self.cleaned_data["name"].strip()

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Student.objects.filter(email=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email

    def clean_phone_number(self):
        phone_number = (self.cleaned_data.get("phone_number") or "").strip()
        if not phone_number:
            return ""

        normalized = phone_number.replace(" ", "").replace("-", "")
        if normalized.startswith("+"):
            normalized_digits = f"+{normalized[1:].replace('+', '')}"
        else:
            normalized_digits = normalized

        digit_count = len(normalized_digits.replace("+", ""))
        if digit_count < 10 or digit_count > 15:
            raise forms.ValidationError("Enter a valid phone number with 10 to 15 digits.")
        if not all(ch.isdigit() or ch == "+" for ch in normalized_digits):
            raise forms.ValidationError("Phone number can contain digits and an optional leading + only.")
        return normalized_digits

    def clean(self):
        cleaned_data = super().clean()
        fee_total = cleaned_data.get("fee_total")
        fees_paid = cleaned_data.get("fees_paid")

        if fee_total is not None and fees_paid is not None and fees_paid > fee_total:
            self.add_error("fees_paid", "Paid fee cannot be greater than total fee.")

        return cleaned_data


class FeedbackCollectionForm(forms.Form):
    FEEDBACK_TYPE_CHOICES = [
        ("enrollment", "Post Enrollment"),
        ("interaction", "Post Interaction"),
    ]
    DEFAULT_COURSE_CHOICES = [
        ("python_full_stack", "Python Full Stack"),
        ("java_full_stack", "Java Full Stack"),
        ("mern_stack", "MERN Stack"),
        ("aiml", "AI / ML"),
        ("data_science", "Data Science"),
    ]

    student_name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control form-control-lg", "placeholder": "Enter your name"}),
    )
    student_email = forms.EmailField(
        required=False,
        widget=forms.EmailInput(attrs={"class": "form-control form-control-lg", "placeholder": "Enter your email"}),
    )
    feedback_type = forms.ChoiceField(
        choices=FEEDBACK_TYPE_CHOICES,
        widget=forms.Select(attrs={"class": "form-select form-select-lg"}),
    )
    course_code = forms.ChoiceField(
        required=False,
        choices=[("", "Select course (optional)")],
        widget=forms.Select(attrs={"class": "form-select form-select-lg"}),
    )
    subject = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control form-control-lg", "placeholder": "Feedback subject"}),
    )
    rating = forms.IntegerField(
        min_value=1,
        max_value=5,
        widget=forms.NumberInput(
            attrs={"class": "form-control form-control-lg", "placeholder": "Rate from 1 to 5"}
        ),
    )
    feedback = forms.CharField(
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 4, "placeholder": "Share your honest feedback..."}
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        active_courses = list(Course.objects.filter(is_active=True).values_list("code", "name"))
        if active_courses:
            self.fields["course_code"].choices = [("", "Select course (optional)")] + active_courses
        else:
            self.fields["course_code"].choices = [("", "Select course (optional)")] + self.DEFAULT_COURSE_CHOICES

    def clean_student_name(self):
        return self.cleaned_data["student_name"].strip()

    def clean(self):
        cleaned_data = super().clean()
        feedback_type = cleaned_data.get("feedback_type")
        course_code = cleaned_data.get("course_code")
        if feedback_type == "enrollment" and not course_code:
            self.add_error("course_code", "Course is required for enrollment feedback.")
        return cleaned_data


class EmailCampaignForm(forms.ModelForm):
    scheduled_for = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(attrs={"class": "form-control", "type": "datetime-local"}),
    )

    class Meta:
        model = EmailCampaign
        fields = ["title", "campaign_type", "delivery_mode", "scheduled_for", "message", "is_active"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control", "placeholder": "Campaign title"}),
            "campaign_type": forms.Select(attrs={"class": "form-select"}),
            "delivery_mode": forms.Select(attrs={"class": "form-select"}),
            "message": forms.Textarea(attrs={"class": "form-control", "rows": 5, "placeholder": "Email message"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
