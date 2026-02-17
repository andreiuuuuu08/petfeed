from django.urls import path

from alerts.views import alerts_api, alerts_view

urlpatterns = [
    path("alerts", alerts_view, name="alerts"),
    path("api/alerts", alerts_api, name="api-alerts"),
]
