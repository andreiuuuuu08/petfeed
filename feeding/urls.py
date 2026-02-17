from django.urls import path

from feeding.views import create_schedule_api, dispense_api, logs_view, schedules_view

urlpatterns = [
    path("schedules", schedules_view, name="schedules"),
    path("logs", logs_view, name="logs"),
    path("api/schedules", create_schedule_api, name="api-schedules"),
    path("api/feed/dispense", dispense_api, name="api-feed-dispense"),
]
