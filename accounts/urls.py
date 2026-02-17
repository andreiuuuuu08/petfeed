from django.urls import path

from accounts.views import manage_users_view, register_view

urlpatterns = [
    path("register/", register_view, name="register"),
    path("users/manage", manage_users_view, name="manage-users"),
]
