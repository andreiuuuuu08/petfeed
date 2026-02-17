from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import get_user_model
from django.shortcuts import redirect, render

from accounts.forms import RegularUserCreationForm
from common.auth import admin_required

User = get_user_model()


def register_view(request):
    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect("admin-dashboard")
        return redirect("user-dashboard")

    if request.method == "POST":
        form = RegularUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Welcome, {user.first_name or user.username}!")
            return redirect("user-dashboard")
    else:
        form = RegularUserCreationForm()

    return render(request, "accounts/register.html", {"form": form})


@admin_required
def manage_users_view(request):
    if request.method == "POST":
        form = RegularUserCreationForm(request.POST)
        if form.is_valid():
            created_user = form.save()
            messages.success(request, f"Created user '{created_user.username}'")
            return redirect("manage-users")
    else:
        form = RegularUserCreationForm()

    users = User.objects.filter(is_staff=False).order_by("username")
    return render(
        request,
        "accounts/manage_users.html",
        {
            "form": form,
            "users": users,
        },
    )
