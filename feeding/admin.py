from django.contrib import admin

from feeding.models import FeedingLog, FeedingSchedule


@admin.register(FeedingSchedule)
class FeedingScheduleAdmin(admin.ModelAdmin):
    list_display = ("pet", "time_of_day", "grams", "repeat_daily", "is_active")
    list_filter = ("is_active", "repeat_daily")


@admin.register(FeedingLog)
class FeedingLogAdmin(admin.ModelAdmin):
    list_display = ("pet", "source", "target_grams", "actual_grams", "result", "created_at")
    list_filter = ("source", "result")
