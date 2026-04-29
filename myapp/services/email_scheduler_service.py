from django.db import transaction
from django.utils import timezone

from myapp.models import EmailCampaign, EmailNotificationLog, Student
from myapp.utils.email_service import send_bulk_plain_email
from myapp.utils.sms_service import send_bulk_sms


def _recipient_emails():
    return list(
        Student.objects.filter(notifications_enabled=True)
        .exclude(email__isnull=True)
        .exclude(email__exact="")
        .values_list("email", flat=True)
    )


def _recipient_phone_numbers():
    return list(
        Student.objects.filter(notifications_enabled=True)
        .exclude(phone_number__isnull=True)
        .exclude(phone_number__exact="")
        .values_list("phone_number", flat=True)
    )


def process_due_email_campaigns():
    now = timezone.now()
    due_campaigns = EmailCampaign.objects.filter(
        is_active=True,
        is_sent=False,
        scheduled_for__lte=now,
    ).order_by("scheduled_for")

    total_sent = 0
    total_failed = 0
    sms_sent = 0
    sms_failed = 0

    for campaign in due_campaigns:
        email_recipients = _recipient_emails() if campaign.delivery_mode in {"email", "both"} else []
        phone_recipients = _recipient_phone_numbers() if campaign.delivery_mode in {"sms", "both"} else []

        if not email_recipients and not phone_recipients:
            campaign.is_sent = True
            campaign.sent_at = now
            campaign.save(update_fields=["is_sent", "sent_at"])
            continue

        log_rows = []
        if email_recipients:
            email_results = send_bulk_plain_email(
                recipients=email_recipients,
                subject=campaign.title,
                message=campaign.message,
            )
            for email, ok, error_message in email_results:
                log_rows.append(
                    EmailNotificationLog(
                        campaign=campaign,
                        channel="email",
                        recipient_email=email,
                        status="sent" if ok else "failed",
                        error_message=error_message if not ok else "",
                    )
                )
                if ok:
                    total_sent += 1
                else:
                    total_failed += 1

        if phone_recipients:
            sms_results = send_bulk_sms(phone_recipients, campaign.message)
            for phone_number, ok, error_message in sms_results:
                log_rows.append(
                    EmailNotificationLog(
                        campaign=campaign,
                        channel="sms",
                        recipient_phone=phone_number,
                        status="sent" if ok else "failed",
                        error_message=error_message if not ok else "",
                    )
                )
                if ok:
                    sms_sent += 1
                else:
                    sms_failed += 1

        with transaction.atomic():
            if log_rows:
                EmailNotificationLog.objects.bulk_create(log_rows)
            campaign.is_sent = True
            campaign.sent_at = timezone.now()
            campaign.save(update_fields=["is_sent", "sent_at"])

    return {
        "campaigns_processed": due_campaigns.count(),
        "emails_sent": total_sent,
        "emails_failed": total_failed,
        "sms_sent": sms_sent,
        "sms_failed": sms_failed,
    }
