from __future__ import annotations

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from pets.models import Pet


class FeedingSchedule(models.Model):
    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name="schedules")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_schedules",
    )
    time_of_day = models.TimeField()
    grams = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(200)])
    repeat_daily = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("time_of_day",)
        constraints = [
            models.UniqueConstraint(
                fields=["pet", "time_of_day"],
                condition=Q(is_active=True),
                name="uniq_active_schedule_per_pet_time",
            )
        ]

    def __str__(self) -> str:
        return f"{self.pet.name} at {self.time_of_day} ({self.grams}g)"


class FeedingLog(models.Model):
    SOURCE_MANUAL = "manual"
    SOURCE_SCHEDULED = "scheduled"
    SOURCE_AI = "ai"

    SOURCE_CHOICES = [
        (SOURCE_MANUAL, "Manual"),
        (SOURCE_SCHEDULED, "Scheduled"),
        (SOURCE_AI, "AI"),
    ]

    RESULT_SUCCESS = "success"
    RESULT_FAILED = "failed"
    RESULT_BLOCKED = "blocked"

    RESULT_CHOICES = [
        (RESULT_SUCCESS, "Success"),
        (RESULT_FAILED, "Failed"),
        (RESULT_BLOCKED, "Blocked"),
    ]

    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name="feeding_logs")
    source = models.CharField(max_length=16, choices=SOURCE_CHOICES)
    target_grams = models.PositiveSmallIntegerField()
    actual_grams = models.PositiveSmallIntegerField(default=0)
    result = models.CharField(max_length=16, choices=RESULT_CHOICES)
    message = models.CharField(max_length=255, blank=True)
    scheduled_time = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.pet.name} {self.source} {self.result}"
