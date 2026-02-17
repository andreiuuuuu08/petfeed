from django.contrib import admin

from ai.models import AIRecommendation, MLModelSnapshot


@admin.register(AIRecommendation)
class AIRecommendationAdmin(admin.ModelAdmin):
    list_display = ("pet", "daily_grams", "model_used", "created_at", "adopted_at")
    list_filter = ("model_used",)


@admin.register(MLModelSnapshot)
class MLModelSnapshotAdmin(admin.ModelAdmin):
    list_display = ("version", "trained_at")
