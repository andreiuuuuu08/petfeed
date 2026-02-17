from django.urls import path

from devices.views import calibration_settings_view, device_status_api, device_toggle_api

urlpatterns = [
    path("api/device/status", device_status_api, name="api-device-status"),
    path("api/device/toggle", device_toggle_api, name="api-device-toggle"),
    path("settings/calibration", calibration_settings_view, name="calibration-settings"),
]
