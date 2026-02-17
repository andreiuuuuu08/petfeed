from django import forms

from feeding.models import FeedingSchedule


class FeedingScheduleForm(forms.ModelForm):
    class Meta:
        model = FeedingSchedule
        fields = ["pet", "time_of_day", "grams", "repeat_daily", "is_active"]
