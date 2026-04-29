import csv
import os
from io import TextIOWrapper

from django import forms
from django.conf import settings
from django.contrib import admin
from django.template.response import TemplateResponse
from django.urls import path

from .models import (
    Announcement,
    Contact,
    Course,
    EmailCampaign,
    EmailNotificationLog,
    Feedback,
    Student,
)
from .services.email_scheduler_service import process_due_email_campaigns


class CsvImportForm(forms.Form):
    csv_upload = forms.FileField()


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "email",
        "phone_number",
        "selected_course",
        "status",
        "fee_total",
        "fees_paid",
        "notifications_enabled",
        "created_at",
    )
    list_filter = ("selected_course", "notifications_enabled", "created_at")
    search_fields = ("name", "email", "phone_number", "selected_course", "status")
    ordering = ("-created_at",)

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path("upload-csv/", self.admin_site.admin_view(self.upload_csv), name="myapp_student_upload_csv"),
        ]
        return custom_urls + urls

    def upload_csv(self, request):
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Upload Students CSV",
            "form": CsvImportForm(),
        }

        if request.method == "POST":
            form = CsvImportForm(request.POST, request.FILES)
            context["form"] = form
            if form.is_valid():
                csv_file = form.cleaned_data["csv_upload"]
                reader = csv.DictReader(TextIOWrapper(csv_file, encoding="utf-8"))
                for row in reader:
                    email = (row.get("Email") or "").strip().lower()
                    name = (row.get("Name") or "").strip()
                    if not email or not name:
                        continue
                    selected_course = (row.get("CourseCode") or "python_full_stack").strip()
                    phone_number = (row.get("PhoneNumber") or "").strip()
                    fee_total = int(row.get("FeeTotal") or 0)
                    fees_paid = int(row.get("FeesPaid") or 0)
                    status = (row.get("Status") or "Registered").strip()[:50]
                    notifications_enabled = (row.get("NotificationsEnabled") or "true").strip().lower() in {
                        "true",
                        "1",
                        "yes",
                    }
                    Student.objects.update_or_create(
                        email=email,
                        defaults={
                            "name": name,
                            "selected_course": selected_course,
                            "phone_number": phone_number,
                            "fee_total": fee_total,
                            "fees_paid": fees_paid,
                            "status": status,
                            "notifications_enabled": notifications_enabled,
                        },
                    )
                self.export_to_csv()
                self.message_user(request, "CSV file imported successfully.")
                context["form"] = CsvImportForm()

        return TemplateResponse(request, "admin/student_csv_upload.html", context)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        self.export_to_csv()

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        self.export_to_csv()

    def export_to_csv(self):
        file_path = os.path.join(settings.BASE_DIR, "students.csv")
        with open(file_path, mode="w", newline="", encoding="utf-8") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(
                ["Name", "Email", "PhoneNumber", "CourseCode", "Status", "FeeTotal", "FeesPaid", "NotificationsEnabled"]
            )
            for student in Student.objects.all():
                writer.writerow(
                    [
                        student.name,
                        student.email,
                        student.phone_number,
                        student.selected_course,
                        student.status,
                        student.fee_total,
                        student.fees_paid,
                        student.notifications_enabled,
                    ]
                )


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "fee_default", "is_active", "created_at")
    list_filter = ("is_active", "created_at")
    search_fields = ("name", "code")
    ordering = ("name",)


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "subject", "submitted_at")
    search_fields = ("name", "email", "subject")
    ordering = ("-submitted_at",)


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("student_name", "student_email", "feedback_type", "course_code", "rating", "sentiment", "created_at")
    list_filter = ("feedback_type", "sentiment", "created_at")
    search_fields = ("student_name", "student_email", "subject", "course_code", "feedback_text")
    ordering = ("-created_at",)


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("message_english", "created_at")
    search_fields = ("message_english",)
    ordering = ("-created_at",)


@admin.register(EmailCampaign)
class EmailCampaignAdmin(admin.ModelAdmin):
    list_display = ("title", "campaign_type", "delivery_mode", "scheduled_for", "is_active", "is_sent", "sent_at", "created_at")
    list_filter = ("campaign_type", "delivery_mode", "is_active", "is_sent", "scheduled_for", "created_at")
    search_fields = ("title", "message")
    ordering = ("scheduled_for", "-created_at")
    actions = ("send_due_campaigns_now",)

    @admin.action(description="Process due campaigns now")
    def send_due_campaigns_now(self, request, queryset):
        result = process_due_email_campaigns()
        self.message_user(
            request,
            (
                f"Processed={result['campaigns_processed']}, "
                f"email_sent={result['emails_sent']}, email_failed={result['emails_failed']}, "
                f"sms_sent={result['sms_sent']}, sms_failed={result['sms_failed']}"
            ),
        )


@admin.register(EmailNotificationLog)
class EmailNotificationLogAdmin(admin.ModelAdmin):
    list_display = ("channel", "recipient_email", "recipient_phone", "campaign", "status", "sent_at")
    list_filter = ("channel", "status", "sent_at", "campaign__campaign_type")
    search_fields = ("recipient_email", "recipient_phone", "error_message", "campaign__title")
    ordering = ("-sent_at",)
    readonly_fields = ("campaign", "channel", "recipient_email", "recipient_phone", "status", "error_message", "sent_at")
