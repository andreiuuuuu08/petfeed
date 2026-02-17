from __future__ import annotations

from django.db import models

from pets.models import Pet


class AIRecommendation(models.Model):
    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name="ai_recommendations")
    daily_grams = models.PositiveSmallIntegerField()
    suggested_times_json = models.JSONField(default=list)
    rationale_json = models.JSONField(default=dict)
    model_used = models.CharField(max_length=32, default="rule")
    created_at = models.DateTimeField(auto_now_add=True)
    adopted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.pet.name} {self.daily_grams}g ({self.model_used})"


class MLModelSnapshot(models.Model):
    version = models.CharField(max_length=40)
    feature_schema_json = models.JSONField(default=dict)
    coefficients_json = models.JSONField(default=dict)
    metrics_json = models.JSONField(default=dict)
    trained_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-trained_at",)

    def __str__(self) -> str:
        return self.version
