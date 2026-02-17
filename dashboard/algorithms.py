from __future__ import annotations

import datetime as dt

from django.db.models import Q
from django.utils import timezone

from alerts.models import Alert
from feeding.models import FeedingLog, FeedingSchedule
from pets.models import Pet


def _success_rate(total: int, success: int) -> float:
    if total <= 0:
        return 0.0
    return round((success / total) * 100.0, 1)


def _user_alerts_queryset(*, user):
    if user is None:
        return Alert.objects.filter(is_read=False)
    return Alert.objects.filter(is_read=False).filter(Q(user=user) | Q(user__isnull=True))


def build_admin_metrics() -> dict[str, object]:
    now = timezone.now()
    since_24h = now - dt.timedelta(hours=24)

    logs_24h = FeedingLog.objects.filter(created_at__gte=since_24h)
    total_logs = logs_24h.count()
    success_logs = logs_24h.filter(result=FeedingLog.RESULT_SUCCESS).count()
    blocked_logs = logs_24h.filter(result=FeedingLog.RESULT_BLOCKED).count()
    failed_logs = logs_24h.filter(result=FeedingLog.RESULT_FAILED).count()

    return {
        "active_pets": Pet.objects.filter(is_active=True).count(),
        "active_schedules": FeedingSchedule.objects.filter(is_active=True, repeat_daily=True).count(),
        "feeds_24h": total_logs,
        "success_rate_24h": _success_rate(total_logs, success_logs),
        "blocked_24h": blocked_logs,
        "failed_24h": failed_logs,
        "unread_alerts": Alert.objects.filter(is_read=False).count(),
    }


def build_user_metrics(*, user=None) -> dict[str, object]:
    now = timezone.now()
    since_24h = now - dt.timedelta(hours=24)

    logs_24h = FeedingLog.objects.filter(created_at__gte=since_24h)
    latest_log_qs = FeedingLog.objects.select_related("pet")
    if user is not None:
        logs_24h = logs_24h.filter(pet__owner=user)
        latest_log_qs = latest_log_qs.filter(pet__owner=user)

    total_logs = logs_24h.count()
    success_logs = logs_24h.filter(result=FeedingLog.RESULT_SUCCESS).count()
    latest_log = latest_log_qs.first()

    return {
        "feeds_24h": total_logs,
        "success_rate_24h": _success_rate(total_logs, success_logs),
        "active_alerts": _user_alerts_queryset(user=user).count(),
        "latest_event": (
            f"{latest_log.pet.name}: {latest_log.result} ({latest_log.actual_grams}g)"
            if latest_log
            else "No feeding activity yet"
        ),
    }
