from __future__ import annotations

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Device(models.Model):
    name = models.CharField(max_length=120, default="Main Feeder")
    is_enabled = models.BooleanField(default=True)
    last_seen = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Device"
        verbose_name_plural = "Device"

    def clean(self):
        if not self.pk and Device.objects.exists():
            raise ValidationError("Only one Device is allowed")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls) -> "Device":
        instance = cls.objects.first()
        if instance:
            return instance
        return cls.objects.create(name="Main Feeder")

    def __str__(self) -> str:
        return self.name


class DeviceStatus(models.Model):
    STATUS_OK = "ok"
    STATUS_WARN = "warn"
    STATUS_ERROR = "error"

    STATUS_CHOICES = [
        (STATUS_OK, "OK"),
        (STATUS_WARN, "Warning"),
        (STATUS_ERROR, "Error"),
    ]

    device = models.OneToOneField(Device, on_delete=models.CASCADE, related_name="status")
    food_level_percent = models.PositiveSmallIntegerField(
        default=100,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    last_dispensed_grams = models.PositiveSmallIntegerField(default=0)
    system_status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_OK)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def get_or_create_for_device(cls, device: Device) -> "DeviceStatus":
        status, _ = cls.objects.get_or_create(device=device)
        return status

    def __str__(self) -> str:
        return f"{self.device.name} ({self.system_status})"


class CalibrationProfile(models.Model):
    name = models.CharField(max_length=80, default="default", unique=True)
    hx711_scale = models.FloatField(default=1.0)
    hx711_offset = models.FloatField(default=0.0)
    grams_per_step = models.FloatField(default=0.05)
    distance_full_cm = models.FloatField(default=3.0)
    distance_empty_cm = models.FloatField(default=20.0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Calibration Profile"

    @classmethod
    def get_solo(cls) -> "CalibrationProfile":
        profile, _ = cls.objects.get_or_create(name="default")
        return profile

    def __str__(self) -> str:
        return self.name
