from django.urls import path
from django.contrib.auth.views import LoginView, LogoutView

from dashboard.views import (
    admin_dashboard_view,
    dashboard_redirect,
    healthz,
    home_redirect,
    user_ai_recommendations_view,
    user_dashboard_view,
    user_pet_avatars_view,
    user_profile_settings_view,
    user_schedule_track_view,
)

urlpatterns = [
    path("", home_redirect, name="home"),
    path("login/", LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", LogoutView.as_view(next_page="login"), name="logout"),
    path("dashboard", dashboard_redirect, name="dashboard"),
    path("dashboard/admin", admin_dashboard_view, name="admin-dashboard"),
    path("dashboard/user", user_dashboard_view, name="user-dashboard"),
    path("dashboard/user/ai-recommendations", user_ai_recommendations_view, name="user-ai-recommendations"),
    path("dashboard/user/pet-avatars", user_pet_avatars_view, name="user-pet-avatars"),
    path("dashboard/user/schedule-track", user_schedule_track_view, name="user-schedule-track"),
    path("dashboard/user/profile-settings", user_profile_settings_view, name="user-profile-settings"),
    path("healthz", healthz, name="healthz"),
]
