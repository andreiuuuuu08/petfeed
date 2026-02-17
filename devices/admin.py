from django.contrib import admin

from devices.models import CalibrationProfile, Device, DeviceStatus


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ("name", "is_enabled", "last_seen")


@admin.register(DeviceStatus)
class DeviceStatusAdmin(admin.ModelAdmin):
    list_display = ("device", "food_level_percent", "last_dispensed_grams", "system_status", "updated_at")


@admin.register(CalibrationProfile)
class CalibrationProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "grams_per_step", "distance_full_cm", "distance_empty_cm", "updated_at")
