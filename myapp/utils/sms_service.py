from django.conf import settings


def _sms_config():
    account_sid = getattr(settings, "TWILIO_ACCOUNT_SID", "")
    auth_token = getattr(settings, "TWILIO_AUTH_TOKEN", "")
    from_number = getattr(settings, "TWILIO_FROM_NUMBER", "")
    return account_sid, auth_token, from_number


def is_sms_configured():
    account_sid, auth_token, from_number = _sms_config()
    return all([account_sid, auth_token, from_number])


def _normalize_phone_number(phone_number):
    normalized = (phone_number or "").strip().replace(" ", "").replace("-", "")
    if not normalized:
        return ""
    if normalized.startswith("00"):
        normalized = f"+{normalized[2:]}"
    if normalized.startswith("+"):
        return f"+{normalized[1:].replace('+', '')}"
    return normalized


def send_bulk_sms(phone_numbers, message):
    """
    Send one SMS to each unique phone number.
    Returns list of tuples: (phone_number, ok, error_message).
    """
    unique_numbers = sorted(
        {
            _normalize_phone_number(phone_number)
            for phone_number in phone_numbers
            if _normalize_phone_number(phone_number)
        }
    )
    if not unique_numbers:
        return []

    if not is_sms_configured():
        return [(phone_number, False, "SMS provider is not configured.") for phone_number in unique_numbers]

    try:
        from twilio.rest import Client
    except Exception as exc:  # pragma: no cover - depends on optional dependency
        return [(phone_number, False, f"Twilio SDK unavailable: {exc}") for phone_number in unique_numbers]

    account_sid, auth_token, from_number = _sms_config()
    client = Client(account_sid, auth_token)

    results = []
    for phone_number in unique_numbers:
        try:
            client.messages.create(body=message, from_=from_number, to=phone_number)
            results.append((phone_number, True, ""))
        except Exception as exc:  # pragma: no cover - depends on SMS runtime
            results.append((phone_number, False, str(exc)))
    return results
