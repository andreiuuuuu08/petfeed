from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from alerts.services import create_alert
from common.db.retry import with_sqlite_retry
from devices.services_gpio import SafetyInterlockError, dispense, read_status
from feeding.models import FeedingLog, FeedingSchedule


@dataclass
class FeedDispatchResult:
    success: bool
    log_id: int
    result: str
    message: str
    target_grams: int
    actual_grams: int


@with_sqlite_retry()
@transaction.atomic
def dispatch_feed(
    *,
    pet,
    grams: int,
    source: str,
    scheduled_time: dt.datetime | None = None,
) -> FeedDispatchResult:
    try:
        dispense_result = dispense(grams, source=source)
        log = FeedingLog.objects.create(
            pet=pet,
            source=source,
            target_grams=grams,
            actual_grams=dispense_result.actual_grams,
            result=FeedingLog.RESULT_SUCCESS,
            message=dispense_result.message,
            scheduled_time=scheduled_time,
        )

        status = read_status()
        if status.food_level_percent <= settings.LOW_FOOD_THRESHOLD_PERCENT:
            create_alert(
                alert_type="low_food",
                severity="warning",
                message=f"Low food level detected ({status.food_level_percent}%)",
            )

        return FeedDispatchResult(
            success=True,
            log_id=log.id,
            result=log.result,
            message=log.message,
            target_grams=grams,
            actual_grams=dispense_result.actual_grams,
        )
    except SafetyInterlockError as exc:
        log = FeedingLog.objects.create(
            pet=pet,
            source=source,
            target_grams=grams,
            actual_grams=0,
            result=FeedingLog.RESULT_BLOCKED,
            message=str(exc),
            scheduled_time=scheduled_time,
        )
        create_alert(
            alert_type="missed_feeding",
            severity="high",
            message=f"Feeding blocked for {pet.name}: {exc}",
        )
        return FeedDispatchResult(
            success=False,
            log_id=log.id,
            result=log.result,
            message=log.message,
            target_grams=grams,
            actual_grams=0,
        )
    except Exception as exc:
        log = FeedingLog.objects.create(
            pet=pet,
            source=source,
            target_grams=grams,
            actual_grams=0,
            result=FeedingLog.RESULT_FAILED,
            message=str(exc),
            scheduled_time=scheduled_time,
        )
        create_alert(
            alert_type="sensor_error",
            severity="critical",
            message=f"Dispense error for {pet.name}: {exc}",
        )
        return FeedDispatchResult(
            success=False,
            log_id=log.id,
            result=log.result,
            message=log.message,
            target_grams=grams,
            actual_grams=0,
        )


def _slot_datetime(now: dt.datetime) -> dt.datetime:
    return now.replace(second=0, microsecond=0)


@with_sqlite_retry(retries=settings.SCHEDULER_LOCK_RETRIES)
def execute_due_schedules(now: dt.datetime | None = None) -> dict[str, int]:
    now = now or timezone.localtime()
    schedule_time = dt.time(hour=now.hour, minute=now.minute)
    slot_dt = _slot_datetime(now)

    due_schedules = FeedingSchedule.objects.select_related("pet").filter(
        is_active=True,
        repeat_daily=True,
        time_of_day=schedule_time,
        pet__is_active=True,
    )

    executed = 0
    skipped = 0

    for schedule in due_schedules:
        already_logged = FeedingLog.objects.filter(
            source=FeedingLog.SOURCE_SCHEDULED,
            pet=schedule.pet,
            scheduled_time=slot_dt,
        ).exists()
        if already_logged:
            skipped += 1
            continue

        dispatch_feed(
            pet=schedule.pet,
            grams=schedule.grams,
            source=FeedingLog.SOURCE_SCHEDULED,
            scheduled_time=slot_dt,
        )
        executed += 1

    return {"executed": executed, "skipped": skipped}


def dispatch_result_as_dict(result: FeedDispatchResult) -> dict[str, object]:
    return asdict(result)
