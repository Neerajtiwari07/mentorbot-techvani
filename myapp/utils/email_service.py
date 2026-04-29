import smtplib

from django.conf import settings
from django.core.mail import send_mail


def _from_email():
    return getattr(settings, "DEFAULT_FROM_EMAIL", settings.EMAIL_HOST_USER)


def _mask_email(value):
    if not value or "@" not in value:
        return ""
    local_part, domain = value.split("@", 1)
    if len(local_part) <= 2:
        masked_local = local_part[:1] + "*"
    else:
        masked_local = local_part[:2] + ("*" * (len(local_part) - 2))
    return f"{masked_local}@{domain}"


def _normalize_email_exception(exc):
    error_text = str(exc)
    if isinstance(exc, smtplib.SMTPAuthenticationError) or "Username and Password not accepted" in error_text:
        sender = _mask_email(getattr(settings, "EMAIL_HOST_USER", ""))
        sender_hint = f" for {sender}" if sender else ""
        return (
            "Gmail rejected the SMTP login"
            f"{sender_hint}. Set a valid Gmail App Password in EMAIL_HOST_PASSWORD "
            "and make sure EMAIL_HOST_USER matches that Gmail account."
        )
    return error_text


def get_email_configuration_status():
    backend = getattr(settings, "EMAIL_BACKEND", "")
    host = getattr(settings, "EMAIL_HOST", "")
    sender = getattr(settings, "EMAIL_HOST_USER", "")
    password = getattr(settings, "EMAIL_HOST_PASSWORD", "")
    issues = []

    if backend != "django.core.mail.backends.smtp.EmailBackend":
        issues.append("SMTP backend is not active, so Gmail settings are currently bypassed.")
    if not sender:
        issues.append("EMAIL_HOST_USER is missing.")
    if not password:
        issues.append("EMAIL_HOST_PASSWORD is missing.")
    if host == "smtp.gmail.com" and sender and sender.endswith("@gmail.com") and not password:
        issues.append("Gmail SMTP requires a 16-character App Password, not the normal Gmail password.")

    return {
        "configured": not issues,
        "backend": backend,
        "host": host,
        "port": getattr(settings, "EMAIL_PORT", ""),
        "sender_masked": _mask_email(sender),
        "issues": issues,
    }


def send_reminder_email(to_email, subject, message):
    send_mail(
        subject,
        message,
        _from_email(),
        [to_email],
        fail_silently=False,
    )


def send_bulk_plain_email(recipients, subject, message):
    """
    Send one plain-text email to each recipient.
    Returns list of tuples: (email, ok, error_message).
    """
    results = []
    unique_recipients = sorted({(email or "").strip().lower() for email in recipients if email})
    for email in unique_recipients:
        try:
            send_mail(subject, message, _from_email(), [email], fail_silently=False)
            results.append((email, True, ""))
        except Exception as exc:  # pragma: no cover - depends on SMTP runtime
            results.append((email, False, _normalize_email_exception(exc)))
    return results
