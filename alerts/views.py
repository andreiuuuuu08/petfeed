from __future__ import annotations

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from alerts.models import Alert
from common.auth import admin_required, enforce_admin_dashboard_snapshot


@admin_required
@require_GET
def alerts_view(request):
    alerts = Alert.objects.all()[:200]
    return render(request, "alerts/alerts.html", {"alerts": alerts})


@admin_required
@require_GET
def alerts_api(request):
    snapshot_error = enforce_admin_dashboard_snapshot(request)
    if snapshot_error:
        return snapshot_error
    rows = Alert.objects.all()[:50]
    data = [
        {
            "id": row.id,
            "type": row.type,
            "severity": row.severity,
            "message": row.message,
            "is_read": row.is_read,
            "channel_status": row.channel_status_json,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]
    return JsonResponse({"alerts": data})
