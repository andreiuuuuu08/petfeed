from __future__ import annotations

from django.conf import settings
from django.core.mail import send_mail

from alerts.models import Alert


def _send_email(message: str) -> str:
    try:
        send_mail(
            subject="AI Pet Feeder Alert",
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[settings.DEFAULT_FROM_EMAIL],
            fail_silently=False,
        )
        return "sent"
    except Exception as exc:
        return f"failed: {exc}"


def _send_sms(message: str) -> str:
    if not all([settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, settings.TWILIO_FROM_NUMBER, settings.TWILIO_TO_NUMBER]):
        return "skipped: missing_twilio_config"

    try:
        from twilio.rest import Client

        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        client.messages.create(body=message, from_=settings.TWILIO_FROM_NUMBER, to=settings.TWILIO_TO_NUMBER)
        return "sent"
    except Exception as exc:
        return f"failed: {exc}"


def create_alert(*, alert_type: str, severity: str, message: str, user=None, send_channels: bool = True) -> Alert:
    channel_status = {"in_app": "stored"}

    if send_channels:
        channel_status["email"] = _send_email(message)
        channel_status["sms"] = _send_sms(message)

    return Alert.objects.create(
        user=user,
        type=alert_type,
        severity=severity,
        message=message,
        channel_status_json=channel_status,
    )
