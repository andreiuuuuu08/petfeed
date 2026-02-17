from __future__ import annotations

import datetime as dt
import json
import uuid

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from accounts.forms import UserAccountUpdateForm, UserProfileUpdateForm
from accounts.models import UserProfile
from ai.models import AIRecommendation
from ai.services import adopt_recommendation, generate_recommendation, recommendation_message_summary
from alerts.models import Alert
from dashboard.algorithms import build_admin_metrics, build_user_metrics
from devices.services_gpio import status_as_dict
from feeding.forms import FeedingScheduleForm
from feeding.models import FeedingLog, FeedingSchedule
from pets.forms import PetForm
from pets.models import Pet


def healthz(request):
    return JsonResponse({"ok": True})


def home_redirect(request):
    if not request.user.is_authenticated:
        return render(request, "dashboard/landing.html")

    if request.user.is_staff:
        return redirect("admin-dashboard")
    return redirect("user-dashboard")


@login_required
def dashboard_redirect(request):
    if request.user.is_staff:
        return redirect("admin-dashboard")
    return redirect("user-dashboard")


@login_required
def admin_dashboard_view(request):
    if not request.user.is_staff:
        return redirect("user-dashboard")

    snapshot_id = uuid.uuid4().hex
    request.session["admin_dashboard_snapshot"] = snapshot_id

    context = {
        "pets": Pet.objects.filter(is_active=True),
        "schedules": FeedingSchedule.objects.select_related("pet").filter(is_active=True)[:20],
        "recent_logs": FeedingLog.objects.select_related("pet")[:20],
        "recent_recommendations": AIRecommendation.objects.select_related("pet")[:10],
        "metrics": build_admin_metrics(),
        "dashboard_snapshot": snapshot_id,
    }
    return render(request, "dashboard/dashboard.html", context)


@login_required
def user_dashboard_view(request):
    if request.user.is_staff:
        return redirect("admin-dashboard")

    user_pets = Pet.objects.filter(owner=request.user)
    context = {
        "device_status_pretty": json.dumps(status_as_dict(), indent=2),
        "recent_logs": FeedingLog.objects.select_related("pet").filter(pet__owner=request.user)[:20],
        "recent_alerts": Alert.objects.filter(Q(user=request.user) | Q(user__isnull=True))[:10],
        "metrics": build_user_metrics(user=request.user),
        "recent_recommendations": AIRecommendation.objects.select_related("pet").filter(pet__owner=request.user)[:5],
        "active_schedules": FeedingSchedule.objects.select_related("pet").filter(is_active=True, pet__owner=request.user)[:6],
        "active_pets": user_pets.filter(is_active=True)[:6],
    }
    return render(request, "dashboard/user_dashboard.html", context)


@login_required
def user_ai_recommendations_view(request):
    if request.user.is_staff:
        return redirect("admin-dashboard")

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip()
        if action == "generate":
            pet_id = request.POST.get("pet_id")
            user_message = (request.POST.get("user_message") or "").strip()
            pet = Pet.objects.filter(id=pet_id, is_active=True, owner=request.user).first()
            if not pet:
                messages.error(request, "Invalid pet selection.")
            else:
                result = generate_recommendation(pet=pet, user_message=user_message)
                messages.success(
                    request,
                    (
                        f"AI recommendation generated for {pet.name} "
                        f"({result.recommendation.daily_grams}g/day)."
                    ),
                )
            return redirect("user-ai-recommendations")

        if action == "adopt":
            recommendation_id = request.POST.get("recommendation_id")
            recommendation = (
                AIRecommendation.objects.filter(id=recommendation_id, pet__owner=request.user).select_related("pet").first()
            )
            if not recommendation:
                messages.error(request, "Invalid recommendation selection.")
            else:
                schedules = adopt_recommendation(recommendation=recommendation, actor=request.user)
                messages.success(
                    request,
                    (
                        f"Recommended action applied for {recommendation.pet.name}. "
                        f"Updated {len(schedules)} schedule(s)."
                    ),
                )
            return redirect("user-ai-recommendations")

        messages.error(request, "Unknown AI action.")
        return redirect("user-ai-recommendations")

    rows = list(AIRecommendation.objects.select_related("pet").filter(pet__owner=request.user)[:100])
    for row in rows:
        row.generated_message, row.generated_summary = recommendation_message_summary(row)
    total = len(rows)
    adopted = sum(1 for row in rows if row.adopted_at)
    avg_daily_grams = round(sum(row.daily_grams for row in rows) / total, 1) if total else 0

    context = {
        "recommendations": rows,
        "stats": {
            "total": total,
            "adopted": adopted,
            "pending": total - adopted,
            "avg_daily_grams": avg_daily_grams,
        },
        "active_pets": Pet.objects.filter(owner=request.user, is_active=True).order_by("name"),
    }
    return render(request, "dashboard/user_ai_recommendations.html", context)


@login_required
def user_pet_avatars_view(request):
    if request.user.is_staff:
        return redirect("admin-dashboard")

    editing_pet = None
    if request.method == "POST":
        form_type = request.POST.get("form_type", "add").strip()
        if form_type == "delete":
            pet_id = request.POST.get("pet_id")
            pet = Pet.objects.filter(id=pet_id, owner=request.user).first()
            if pet:
                deleted_name = pet.name
                pet.delete()
                messages.success(request, f"Deleted pet profile for {deleted_name}.")
            else:
                messages.error(request, "Pet not found.")
            return redirect("user-pet-avatars")

        if form_type == "edit":
            pet_id = request.POST.get("pet_id")
            editing_pet = Pet.objects.filter(id=pet_id, owner=request.user).first()
            if not editing_pet:
                messages.error(request, "Pet not found.")
                return redirect("user-pet-avatars")

            pet_form = PetForm(request.POST, request.FILES, instance=editing_pet)
            if pet_form.is_valid():
                updated_pet = pet_form.save()
                messages.success(request, f"Updated profile for {updated_pet.name}.")
                return redirect("user-pet-avatars")
        else:
            pet_form = PetForm(request.POST, request.FILES)
            if pet_form.is_valid():
                created_pet = pet_form.save(commit=False)
                created_pet.owner = request.user
                created_pet.save()
                messages.success(request, f"Added pet profile for {created_pet.name}.")
                return redirect("user-pet-avatars")
    else:
        edit_id = request.GET.get("edit")
        if edit_id:
            editing_pet = Pet.objects.filter(id=edit_id, owner=request.user).first()
            if editing_pet:
                pet_form = PetForm(instance=editing_pet)
            else:
                messages.error(request, "Pet not found.")
                pet_form = PetForm()
        else:
            pet_form = PetForm()

    pets = list(
        Pet.objects.filter(owner=request.user)
        .annotate(
            active_schedule_count=Count("schedules", filter=Q(schedules__is_active=True), distinct=True),
            recommendation_count=Count("ai_recommendations", distinct=True),
        )
        .order_by("name")
    )

    latest_logs: dict[int, FeedingLog] = {}
    for log in (
        FeedingLog.objects.select_related("pet")
        .filter(pet__owner=request.user)
        .order_by("pet_id", "-created_at")
    ):
        if log.pet_id not in latest_logs:
            latest_logs[log.pet_id] = log

    pet_cards = [
        {
            "pet": pet,
            "latest_log": latest_logs.get(pet.id),
            "active_schedule_count": pet.active_schedule_count,
            "recommendation_count": pet.recommendation_count,
            "has_photo": bool(pet.photo),
        }
        for pet in pets
    ]

    avatar_stats = {
        "active_pets": sum(1 for item in pet_cards if item["pet"].is_active),
        "with_photo": sum(1 for item in pet_cards if item["has_photo"]),
        "with_schedule": sum(1 for item in pet_cards if item["active_schedule_count"] > 0),
        "with_recent_log": sum(1 for item in pet_cards if item["latest_log"] is not None),
    }

    return render(
        request,
        "dashboard/user_pet_avatars.html",
        {
            "pet_form": pet_form,
            "editing_pet": editing_pet,
            "pet_cards": pet_cards,
            "avatar_stats": avatar_stats,
        },
    )


@login_required
def user_schedule_track_view(request):
    if request.user.is_staff:
        return redirect("admin-dashboard")

    owned_active_pets = Pet.objects.filter(owner=request.user, is_active=True)
    editing_schedule = None

    if request.method == "POST":
        form_type = request.POST.get("form_type", "create").strip()
        if form_type == "delete":
            schedule_id = request.POST.get("schedule_id")
            schedule = (
                FeedingSchedule.objects.select_related("pet")
                .filter(id=schedule_id, created_by=request.user, pet__owner=request.user)
                .first()
            )
            if schedule:
                removed_pet_name = schedule.pet.name
                removed_time = schedule.time_of_day.strftime("%H:%M")
                schedule.delete()
                messages.success(request, f"Deleted schedule for {removed_pet_name} at {removed_time}.")
            else:
                messages.error(request, "Schedule not found or cannot be deleted.")
            return redirect("user-schedule-track")

        if form_type == "update":
            schedule_id = request.POST.get("schedule_id")
            editing_schedule = (
                FeedingSchedule.objects.select_related("pet")
                .filter(id=schedule_id, created_by=request.user, pet__owner=request.user)
                .first()
            )
            if not editing_schedule:
                messages.error(request, "Schedule not found or cannot be edited.")
                return redirect("user-schedule-track")

            schedule_form = FeedingScheduleForm(request.POST, instance=editing_schedule)
            schedule_form.fields["pet"].queryset = owned_active_pets
            if schedule_form.is_valid():
                updated_schedule = schedule_form.save(commit=False)
                updated_schedule.created_by = request.user
                updated_schedule.save()
                messages.success(request, "Schedule updated successfully.")
                return redirect("user-schedule-track")
        else:
            schedule_form = FeedingScheduleForm(request.POST)
            schedule_form.fields["pet"].queryset = owned_active_pets
            if schedule_form.is_valid():
                new_schedule = schedule_form.save(commit=False)
                new_schedule.created_by = request.user
                new_schedule.save()
                messages.success(request, "Schedule created successfully.")
                return redirect("user-schedule-track")
    else:
        edit_id = request.GET.get("edit")
        if edit_id:
            editing_schedule = (
                FeedingSchedule.objects.select_related("pet")
                .filter(id=edit_id, created_by=request.user, pet__owner=request.user)
                .first()
            )
            if not editing_schedule:
                messages.error(request, "Schedule not found or cannot be edited.")
        if editing_schedule:
            schedule_form = FeedingScheduleForm(instance=editing_schedule)
        else:
            schedule_form = FeedingScheduleForm(initial={"repeat_daily": True, "is_active": True})
        schedule_form.fields["pet"].queryset = owned_active_pets

    now = timezone.localtime()
    tracked = []

    schedules = (
        FeedingSchedule.objects.select_related("pet")
        .filter(is_active=True, pet__owner=request.user)
        .order_by("time_of_day", "pet__name")
    )
    for schedule in schedules:
        next_run = now.replace(
            hour=schedule.time_of_day.hour,
            minute=schedule.time_of_day.minute,
            second=0,
            microsecond=0,
        )
        if next_run < now:
            next_run += dt.timedelta(days=1)

        minutes_until = max(0, int((next_run - now).total_seconds() // 60))
        tracked.append(
            {
                "schedule": schedule,
                "next_run": next_run,
                "minutes_until": minutes_until,
                "hours_until": round(minutes_until / 60, 2),
                "can_manage": schedule.created_by_id == request.user.id,
            }
        )

    tracked.sort(key=lambda item: item["next_run"])

    context = {
        "schedule_form": schedule_form,
        "editing_schedule": editing_schedule,
        "tracked_schedules": tracked,
        "recent_logs": FeedingLog.objects.select_related("pet").filter(pet__owner=request.user)[:30],
        "now_local": now,
    }
    return render(request, "dashboard/user_schedule_track.html", context)


@login_required
def user_profile_settings_view(request):
    if request.user.is_staff:
        return redirect("admin-dashboard")

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        form_type = request.POST.get("form_type", "profile")
        if form_type == "password":
            account_form = UserAccountUpdateForm(instance=request.user)
            profile_form = UserProfileUpdateForm(instance=profile)
            password_form = PasswordChangeForm(user=request.user, data=request.POST)
            if password_form.is_valid():
                updated_user = password_form.save()
                update_session_auth_hash(request, updated_user)
                messages.success(request, "Password changed successfully.")
                return redirect("user-profile-settings")
        else:
            account_form = UserAccountUpdateForm(request.POST, instance=request.user)
            profile_form = UserProfileUpdateForm(request.POST, request.FILES, instance=profile)
            password_form = PasswordChangeForm(user=request.user)
            if account_form.is_valid() and profile_form.is_valid():
                account_form.save()
                profile_form.save()
                messages.success(request, "Profile and settings updated.")
                return redirect("user-profile-settings")
    else:
        account_form = UserAccountUpdateForm(instance=request.user)
        profile_form = UserProfileUpdateForm(instance=profile)
        password_form = PasswordChangeForm(user=request.user)

    context = {
        "account_form": account_form,
        "profile_form": profile_form,
        "password_form": password_form,
        "profile": profile,
    }
    return render(request, "dashboard/user_profile_settings.html", context)
