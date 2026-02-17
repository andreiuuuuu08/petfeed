from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse


def admin_required(view_func: Callable[..., Any]) -> Callable[..., Any]:
    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied("Admin privileges are required")
        return view_func(request, *args, **kwargs)

    return wrapper


def enforce_admin_dashboard_snapshot(request):
    """Reject stale dashboard API calls from older opened links/tabs."""
    if not request.user.is_authenticated or not request.user.is_staff:
        raise PermissionDenied("Admin privileges are required")

    expected = request.session.get("admin_dashboard_snapshot")
    provided = request.headers.get("X-Dashboard-Snapshot")

    if not expected:
        return JsonResponse(
            {"ok": False, "error": "dashboard snapshot missing; reopen admin dashboard"},
            status=409,
        )

    if provided != expected:
        return JsonResponse(
            {"ok": False, "error": "stale dashboard session; reopen admin dashboard"},
            status=409,
        )

    return None
