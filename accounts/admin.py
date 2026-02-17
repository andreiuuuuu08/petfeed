from django.contrib import admin

from accounts.models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "nickname", "phone", "ai_locked")
    search_fields = ("user__username", "nickname", "phone")
