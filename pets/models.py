from __future__ import annotations

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Pet(models.Model):
    TYPE_DOG = "dog"
    TYPE_CAT = "cat"
    TYPE_OTHER = "other"

    PET_TYPE_CHOICES = [
        (TYPE_DOG, "Dog"),
        (TYPE_CAT, "Cat"),
        (TYPE_OTHER, "Other"),
    ]

    name = models.CharField(max_length=120)
    pet_type = models.CharField(max_length=16, choices=PET_TYPE_CHOICES, default=TYPE_DOG)
    breed = models.CharField(max_length=120, blank=True)
    age_years = models.PositiveSmallIntegerField(validators=[MinValueValidator(0), MaxValueValidator(40)])
    weight_kg = models.DecimalField(max_digits=5, decimal_places=2, validators=[MinValueValidator(0.1)])
    photo = models.ImageField(upload_to="pets/", blank=True, null=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="pets",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name
