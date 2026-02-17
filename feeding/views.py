from __future__ import annotations

import json

from django.http import HttpRequest, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from common.auth import admin_required, enforce_admin_dashboard_snapshot
from feeding.forms import FeedingScheduleForm
from feeding.models import FeedingLog, FeedingSchedule
from feeding.services import dispatch_feed, dispatch_result_as_dict
from pets.models import Pet


@admin_required
def schedules_view(request: HttpRequest):
    if request.method == "POST":
        form = FeedingScheduleForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("schedules")
    else:
        form = FeedingScheduleForm()

    schedules = FeedingSchedule.objects.select_related("pet").all()
    return render(request, "feeding/schedules.html", {"form": form, "schedules": schedules})


@admin_required
@require_GET
def logs_view(request: HttpRequest):
    logs = FeedingLog.objects.select_related("pet").all()[:200]
    return render(request, "feeding/logs.html", {"logs": logs})


@admin_required
@require_POST
def create_schedule_api(request: HttpRequest) -> JsonResponse:
    snapshot_error = enforce_admin_dashboard_snapshot(request)
    if snapshot_error:
        return snapshot_error
    payload = json.loads(request.body or "{}") if request.body else request.POST
    pet_id = payload.get("pet_id")
    time_of_day = payload.get("time_of_day")
    grams = payload.get("grams")

    pet = Pet.objects.filter(id=pet_id, is_active=True).first()
    if not pet:
        return JsonResponse({"ok": False, "error": "Invalid pet_id"}, status=400)

    form = FeedingScheduleForm(
        data={
            "pet": pet.id,
            "time_of_day": time_of_day,
            "grams": grams,
            "repeat_daily": True,
            "is_active": True,
        }
    )
    if not form.is_valid():
        return JsonResponse({"ok": False, "errors": form.errors}, status=400)

    schedule = form.save()
    return JsonResponse(
        {
            "ok": True,
            "schedule": {
                "id": schedule.id,
                "pet_id": schedule.pet_id,
                "time_of_day": schedule.time_of_day.strftime("%H:%M:%S"),
                "grams": schedule.grams,
            },
        }
    )


@admin_required
@require_POST
def dispense_api(request: HttpRequest) -> JsonResponse:
    snapshot_error = enforce_admin_dashboard_snapshot(request)
    if snapshot_error:
        return snapshot_error
    payload = json.loads(request.body or "{}") if request.body else request.POST
    pet_id = payload.get("pet_id")
    source = payload.get("source", FeedingLog.SOURCE_MANUAL)

    try:
        grams = int(payload.get("grams", 0))
    except (TypeError, ValueError):
        return JsonResponse({"ok": False, "error": "grams must be an integer"}, status=400)

    if source == FeedingLog.SOURCE_MANUAL and not (1 <= grams <= 10):
        return JsonResponse({"ok": False, "error": "manual grams must be between 1 and 10"}, status=400)

    if source != FeedingLog.SOURCE_MANUAL and not (1 <= grams <= 200):
        return JsonResponse({"ok": False, "error": "grams must be between 1 and 200"}, status=400)

    pet = Pet.objects.filter(id=pet_id, is_active=True).first()
    if not pet:
        return JsonResponse({"ok": False, "error": "Invalid pet_id"}, status=400)

    result = dispatch_feed(pet=pet, grams=grams, source=source)
    return JsonResponse({"ok": result.success, "result": dispatch_result_as_dict(result)})
