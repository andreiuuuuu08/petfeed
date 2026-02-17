from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from pets.models import Pet


class PetEditProfileTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(
            username="admin_pets",
            email="admin_pets@example.com",
            password="Admin123!",
            is_staff=True,
            is_superuser=True,
        )
        self.regular = User.objects.create_user(
            username="regular_pets",
            email="regular_pets@example.com",
            password="User123!!",
            is_staff=False,
            is_superuser=False,
        )
        self.pet = Pet.objects.create(
            name="Bantay",
            pet_type=Pet.TYPE_DOG,
            breed="Aspin",
            age_years=3,
            weight_kg=12.0,
            is_active=True,
        )

    def test_admin_can_open_pet_edit_profile(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("pet-edit", args=[self.pet.id]))
        self.assertEqual(response.status_code, 200)

    def test_admin_can_update_pet_profile(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("pet-edit", args=[self.pet.id]),
            data={
                "name": "Bantay Updated",
                "pet_type": Pet.TYPE_DOG,
                "breed": "Mixed",
                "age_years": 4,
                "weight_kg": "13.50",
                "is_active": "on",
            },
        )
        self.assertRedirects(response, reverse("pets"))

        self.pet.refresh_from_db()
        self.assertEqual(self.pet.name, "Bantay Updated")
        self.assertEqual(self.pet.breed, "Mixed")
        self.assertEqual(self.pet.age_years, 4)
        self.assertEqual(float(self.pet.weight_kg), 13.5)
        self.assertTrue(self.pet.is_active)

    def test_non_admin_cannot_open_pet_edit_profile(self):
        self.client.force_login(self.regular)
        response = self.client.get(reverse("pet-edit", args=[self.pet.id]))
        self.assertEqual(response.status_code, 403)

    def test_admin_can_delete_pet_profile_with_confirmation(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("pet-edit", args=[self.pet.id]),
            data={
                "form_type": "delete",
                "confirm_pet_name": "Bantay",
                "confirm_delete": "on",
            },
        )
        self.assertRedirects(response, reverse("pets"))
        self.assertFalse(Pet.objects.filter(id=self.pet.id).exists())

    def test_delete_pet_profile_requires_exact_name(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("pet-edit", args=[self.pet.id]),
            data={
                "form_type": "delete",
                "confirm_pet_name": "WrongName",
                "confirm_delete": "on",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Type the exact pet name")
        self.assertTrue(Pet.objects.filter(id=self.pet.id).exists())
