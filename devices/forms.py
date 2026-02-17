from django import forms

from devices.models import CalibrationProfile


class CalibrationProfileForm(forms.ModelForm):
    class Meta:
        model = CalibrationProfile
        fields = [
            "hx711_scale",
            "hx711_offset",
            "grams_per_step",
            "distance_full_cm",
            "distance_empty_cm",
        ]
