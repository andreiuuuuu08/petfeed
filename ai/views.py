from __future__ import annotations

import json

from django.contrib import messages
from django.http import HttpRequest, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from ai.models import AIRecommendation
from ai.services import (
    adopt_recommendation,
    generate_recommendation,
    recommendation_as_dict,
    recommendation_message_summary,
)
from common.auth import admin_required
from pets.models import Pet


@admin_required
@require_GET
def recommendations_view(request: HttpRequest):
    rows = list(AIRecommendation.objects.select_related("pet").all()[:100])
    for row in rows:
        row.generated_message, row.generated_summary = recommendation_message_summary(row)
    return render(
        request,
        "ai/recommendations.html",
        {
            "recommendations": rows,
            "active_pets": Pet.objects.filter(is_active=True).order_by("name"),
        },
    )


@admin_required
@require_POST
def generate_recommendation_action_view(request: HttpRequest):
    pet_id = request.POST.get("pet_id")
    pet = Pet.objects.filter(id=pet_id, is_active=True).first()
    if not pet:
        messages.error(request, "Invalid pet selection.")
        return redirect("recommendations")

    result = generate_recommendation(pet=pet)
    messages.success(request, f"Generated recommendation for {pet.name} ({result.recommendation.daily_grams}g/day).")
    return redirect("recommendations")


@admin_required
@require_POST
def adopt_recommendation_action_view(request: HttpRequest):
    recommendation_id = request.POST.get("recommendation_id")
    recommendation = AIRecommendation.objects.filter(id=recommendation_id).select_related("pet").first()
    if not recommendation:
        messages.error(request, "Invalid recommendation selection.")
        return redirect("recommendations")

    schedules = adopt_recommendation(recommendation=recommendation)
    messages.success(
        request,
        f"Recommended action applied for {recommendation.pet.name}. Updated {len(schedules)} schedule(s).",
    )
    return redirect("recommendations")


@admin_required
@require_POST
def generate_recommendation_api(request: HttpRequest) -> JsonResponse:
    payload = json.loads(request.body or "{}") if request.body else request.POST
    pet_id = payload.get("pet_id")

    pet = Pet.objects.filter(id=pet_id, is_active=True).first()
    if not pet:
        return JsonResponse({"ok": False, "error": "Invalid pet_id"}, status=400)

    result = generate_recommendation(pet=pet)
    return JsonResponse({"ok": True, "recommendation": recommendation_as_dict(result)})


@admin_required
@require_POST
def adopt_recommendation_api(request: HttpRequest) -> JsonResponse:
    payload = json.loads(request.body or "{}") if request.body else request.POST
    recommendation_id = payload.get("recommendation_id")

    recommendation = AIRecommendation.objects.filter(id=recommendation_id).select_related("pet").first()
    if not recommendation:
        return JsonResponse({"ok": False, "error": "Invalid recommendation_id"}, status=400)

    schedules = adopt_recommendation(recommendation=recommendation)
    return JsonResponse(
        {
            "ok": True,
            "schedules": [
                {
                    "id": item.id,
                    "pet_id": item.pet_id,
                    "time_of_day": item.time_of_day.strftime("%H:%M:%S"),
                    "grams": item.grams,
                }
                for item in schedules
            ],
        }
    )
