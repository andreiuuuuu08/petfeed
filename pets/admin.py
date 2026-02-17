from django.contrib import admin

from pets.models import Pet


@admin.register(Pet)
class PetAdmin(admin.ModelAdmin):
    list_display = ("name", "pet_type", "age_years", "weight_kg", "is_active")
    list_filter = ("pet_type", "is_active")
    search_fields = ("name", "breed")
