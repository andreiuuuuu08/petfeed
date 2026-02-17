from django.contrib import admin

from alerts.models import Alert


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ("type", "severity", "message", "is_read", "created_at")
    list_filter = ("type", "severity", "is_read")
    search_fields = ("message",)
