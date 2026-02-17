from django import forms

from pets.models import Pet


class PetForm(forms.ModelForm):
    class Meta:
        model = Pet
        fields = ["name", "pet_type", "breed", "age_years", "weight_kg", "photo", "is_active"]
