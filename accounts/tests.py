from __future__ import annotations

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class ManageUsersViewTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_manage_users",
            email="admin_manage_users@example.com",
            password="Admin123!",
            is_staff=True,
            is_superuser=True,
        )
        self.regular = User.objects.create_user(
            username="regular_manage_users",
            email="regular_manage_users@example.com",
            password="User123!!",
            is_staff=False,
            is_superuser=False,
        )

    def test_admin_can_open_manage_users_page(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("manage-users"))
        self.assertEqual(response.status_code, 200)

    def test_non_admin_forbidden(self):
        self.client.force_login(self.regular)
        response = self.client.get(reverse("manage-users"))
        self.assertEqual(response.status_code, 403)

    def test_admin_creates_regular_user(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("manage-users"),
            data={
                "username": "new_user_1",
                "email": "new_user_1@example.com",
                "first_name": "New",
                "last_name": "User",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, 302)

        created = User.objects.get(username="new_user_1")
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertTrue(created.is_active)
        self.assertEqual(created.email, "new_user_1@example.com")


class RegisterViewTests(TestCase):
    def test_register_page_is_public(self):
        response = self.client.get(reverse("register"))
        self.assertEqual(response.status_code, 200)

    def test_register_creates_and_logs_in_regular_user(self):
        response = self.client.post(
            reverse("register"),
            data={
                "username": "registered_user_1",
                "email": "registered_user_1@example.com",
                "first_name": "Reg",
                "last_name": "User",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertRedirects(response, reverse("user-dashboard"))
        created = User.objects.get(username="registered_user_1")
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertTrue(created.is_active)
        self.assertEqual(created.email, "registered_user_1@example.com")

    def test_authenticated_user_redirected_from_register(self):
        regular = User.objects.create_user(
            username="already_in",
            email="already_in@example.com",
            password="User123!!",
            is_staff=False,
            is_superuser=False,
        )
        self.client.force_login(regular)
        response = self.client.get(reverse("register"))
        self.assertRedirects(response, reverse("user-dashboard"))
