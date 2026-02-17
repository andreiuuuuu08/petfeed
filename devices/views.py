from __future__ import annotations

import json

from django.http import HttpRequest, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from common.auth import admin_required, enforce_admin_dashboard_snapshot
from devices.forms import CalibrationProfileForm
from devices.models import CalibrationProfile
from devices.services_gpio import set_enabled, status_as_dict


@admin_required
@require_GET
def device_status_api(request: HttpRequest) -> JsonResponse:
    snapshot_error = enforce_admin_dashboard_snapshot(request)
    if snapshot_error:
        return snapshot_error
    return JsonResponse(status_as_dict())


@admin_required
@require_POST
def device_toggle_api(request: HttpRequest) -> JsonResponse:
    snapshot_error = enforce_admin_dashboard_snapshot(request)
    if snapshot_error:
        return snapshot_error
    payload = json.loads(request.body or "{}") if request.body else request.POST
    enabled = str(payload.get("enabled", "")).lower() in {"1", "true", "yes", "on"}
    set_enabled(enabled)
    return JsonResponse({"ok": True, "enabled": enabled})


@admin_required
def calibration_settings_view(request: HttpRequest):
    profile = CalibrationProfile.get_solo()
    if request.method == "POST":
        form = CalibrationProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            return redirect("calibration-settings")
    else:
        form = CalibrationProfileForm(instance=profile)

    return render(request, "settings/calibration.html", {"form": form, "profile": profile})
