from django.urls import path

from pets.views import pet_edit_view, pets_view

urlpatterns = [
    path("pets", pets_view, name="pets"),
    path("pets/<int:pet_id>/edit", pet_edit_view, name="pet-edit"),
]
