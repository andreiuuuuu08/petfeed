from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from ai.models import AIRecommendation
from accounts.models import UserProfile
from feeding.models import FeedingSchedule
from pets.models import Pet


class DashboardRoleRoutingTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(
            username="admin_role",
            email="admin_role@example.com",
            password="Admin123!",
            is_staff=True,
            is_superuser=True,
        )
        self.user = User.objects.create_user(
            username="user_role",
            email="user_role@example.com",
            password="User123!!",
            is_staff=False,
            is_superuser=False,
        )
        self.other_user = User.objects.create_user(
            username="other_role",
            email="other_role@example.com",
            password="Other123!!",
            is_staff=False,
            is_superuser=False,
        )

    def test_home_redirects_admin_to_admin_dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("home"))
        self.assertRedirects(response, reverse("admin-dashboard"))

    def test_home_redirects_user_to_user_dashboard(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("home"))
        self.assertRedirects(response, reverse("user-dashboard"))

    def test_home_renders_public_landing_for_anonymous(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/landing.html")

    def test_user_blocked_from_admin_dashboard(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("admin-dashboard"))
        self.assertRedirects(response, reverse("user-dashboard"))

    def test_admin_redirected_from_user_dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("user-dashboard"))
        self.assertRedirects(response, reverse("admin-dashboard"))

    def test_user_can_open_new_user_pages(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("user-ai-recommendations")).status_code, 200)
        self.assertEqual(self.client.get(reverse("user-pet-avatars")).status_code, 200)
        self.assertEqual(self.client.get(reverse("user-schedule-track")).status_code, 200)
        self.assertEqual(self.client.get(reverse("user-profile-settings")).status_code, 200)

    def test_admin_redirected_from_new_user_pages(self):
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.get(reverse("user-ai-recommendations")), reverse("admin-dashboard"))
        self.assertRedirects(self.client.get(reverse("user-pet-avatars")), reverse("admin-dashboard"))
        self.assertRedirects(self.client.get(reverse("user-schedule-track")), reverse("admin-dashboard"))
        self.assertRedirects(self.client.get(reverse("user-profile-settings")), reverse("admin-dashboard"))

    def test_user_can_update_profile_settings(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-profile-settings"),
            data={
                "form_type": "profile",
                "first_name": "User",
                "last_name": "Updated",
                "email": "updated_user@example.com",
                "nickname": "FeedMaster",
                "phone": "09170001111",
                "ai_locked": "on",
            },
        )
        self.assertRedirects(response, reverse("user-profile-settings"))

        self.user.refresh_from_db()
        profile = UserProfile.objects.get(user=self.user)
        self.assertEqual(self.user.first_name, "User")
        self.assertEqual(self.user.last_name, "Updated")
        self.assertEqual(self.user.email, "updated_user@example.com")
        self.assertEqual(profile.nickname, "FeedMaster")
        self.assertEqual(profile.phone, "09170001111")
        self.assertTrue(profile.ai_locked)

    def test_user_can_change_password_from_profile_settings(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-profile-settings"),
            data={
                "form_type": "password",
                "old_password": "User123!!",
                "new_password1": "NewUserPass123!",
                "new_password2": "NewUserPass123!",
            },
        )
        self.assertRedirects(response, reverse("user-profile-settings"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NewUserPass123!"))

    def test_user_can_create_schedule_from_user_schedule_track(self):
        pet = Pet.objects.create(
            name="SchedulePet",
            pet_type=Pet.TYPE_DOG,
            age_years=2,
            weight_kg=10.5,
            owner=self.user,
            is_active=True,
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-schedule-track"),
            data={
                "pet": pet.id,
                "time_of_day": "08:30",
                "grams": 40,
                "repeat_daily": "on",
                "is_active": "on",
            },
        )
        self.assertRedirects(response, reverse("user-schedule-track"))
        self.assertTrue(
            FeedingSchedule.objects.filter(
                pet=pet,
                time_of_day="08:30",
                grams=40,
                repeat_daily=True,
                is_active=True,
                created_by=self.user,
            ).exists()
        )

    def test_user_can_add_pet_from_user_pet_avatars(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-pet-avatars"),
            data={
                "form_type": "add",
                "name": "Muning",
                "pet_type": Pet.TYPE_CAT,
                "breed": "Persian",
                "age_years": 2,
                "weight_kg": "4.30",
                "is_active": "on",
            },
        )
        self.assertRedirects(response, reverse("user-pet-avatars"))
        self.assertTrue(Pet.objects.filter(name="Muning", owner=self.user).exists())

    def test_user_can_edit_owned_pet_from_user_pet_avatars(self):
        pet = Pet.objects.create(
            name="EditMe",
            pet_type=Pet.TYPE_CAT,
            age_years=2,
            weight_kg=3.9,
            owner=self.user,
            is_active=True,
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-pet-avatars"),
            data={
                "form_type": "edit",
                "pet_id": pet.id,
                "name": "EditedCat",
                "pet_type": Pet.TYPE_CAT,
                "breed": "Siamese",
                "age_years": 3,
                "weight_kg": "4.20",
                "is_active": "on",
            },
        )
        self.assertRedirects(response, reverse("user-pet-avatars"))
        pet.refresh_from_db()
        self.assertEqual(pet.name, "EditedCat")
        self.assertEqual(pet.owner, self.user)

    def test_user_can_delete_pet_from_user_pet_avatars(self):
        pet = Pet.objects.create(
            name="DeleteMe",
            pet_type=Pet.TYPE_DOG,
            age_years=1,
            weight_kg=5.2,
            owner=self.user,
            is_active=True,
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-pet-avatars"),
            data={
                "form_type": "delete",
                "pet_id": pet.id,
            },
        )
        self.assertRedirects(response, reverse("user-pet-avatars"))
        self.assertFalse(Pet.objects.filter(id=pet.id).exists())

    def test_user_cannot_delete_other_users_pet(self):
        pet = Pet.objects.create(
            name="NotMine",
            pet_type=Pet.TYPE_DOG,
            age_years=2,
            weight_kg=7.1,
            owner=self.other_user,
            is_active=True,
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-pet-avatars"),
            data={
                "form_type": "delete",
                "pet_id": pet.id,
            },
        )
        self.assertRedirects(response, reverse("user-pet-avatars"))
        self.assertTrue(Pet.objects.filter(id=pet.id).exists())

    def test_user_can_generate_ai_recommendation_from_user_page(self):
        pet = Pet.objects.create(
            name="PromptPet",
            pet_type=Pet.TYPE_CAT,
            age_years=3,
            weight_kg=4.8,
            owner=self.user,
            is_active=True,
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-ai-recommendations"),
            data={
                "action": "generate",
                "pet_id": pet.id,
                "user_message": "Please reduce late-night feeding.",
            },
        )
        self.assertRedirects(response, reverse("user-ai-recommendations"))

        recommendation = AIRecommendation.objects.filter(pet=pet).order_by("-id").first()
        self.assertIsNotNone(recommendation)
        self.assertEqual(recommendation.rationale_json.get("user_message"), "Please reduce late-night feeding.")

    def test_user_cannot_generate_recommendation_for_other_users_pet(self):
        pet = Pet.objects.create(
            name="OtherOwnedPet",
            pet_type=Pet.TYPE_CAT,
            age_years=2,
            weight_kg=3.7,
            owner=self.other_user,
            is_active=True,
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-ai-recommendations"),
            data={
                "action": "generate",
                "pet_id": pet.id,
                "user_message": "test",
            },
        )
        self.assertRedirects(response, reverse("user-ai-recommendations"))
        self.assertFalse(AIRecommendation.objects.filter(pet=pet).exists())

    def test_user_can_apply_ai_recommendation_from_user_page(self):
        pet = Pet.objects.create(
            name="ApplyPet",
            pet_type=Pet.TYPE_DOG,
            age_years=2,
            weight_kg=9.0,
            owner=self.user,
            is_active=True,
        )
        recommendation = AIRecommendation.objects.create(
            pet=pet,
            daily_grams=90,
            suggested_times_json=["07:00", "19:00"],
            rationale_json={"message": "test", "summary": "test"},
            model_used="rule",
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-ai-recommendations"),
            data={
                "action": "adopt",
                "recommendation_id": recommendation.id,
            },
        )
        self.assertRedirects(response, reverse("user-ai-recommendations"))
        recommendation.refresh_from_db()
        self.assertIsNotNone(recommendation.adopted_at)
        self.assertGreaterEqual(FeedingSchedule.objects.filter(pet=pet, is_active=True).count(), 2)
        self.assertTrue(FeedingSchedule.objects.filter(pet=pet, created_by=self.user).exists())

    def test_user_cannot_apply_other_users_recommendation(self):
        pet = Pet.objects.create(
            name="ForeignPet",
            pet_type=Pet.TYPE_DOG,
            age_years=4,
            weight_kg=11.0,
            owner=self.other_user,
            is_active=True,
        )
        recommendation = AIRecommendation.objects.create(
            pet=pet,
            daily_grams=100,
            suggested_times_json=["08:00", "20:00"],
            rationale_json={"message": "test", "summary": "test"},
            model_used="rule",
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-ai-recommendations"),
            data={
                "action": "adopt",
                "recommendation_id": recommendation.id,
            },
        )
        self.assertRedirects(response, reverse("user-ai-recommendations"))
        recommendation.refresh_from_db()
        self.assertIsNone(recommendation.adopted_at)
        self.assertFalse(FeedingSchedule.objects.filter(pet=pet).exists())

    def test_user_can_update_schedule_they_created(self):
        pet = Pet.objects.create(
            name="SchedEditPet",
            pet_type=Pet.TYPE_DOG,
            age_years=3,
            weight_kg=10.0,
            owner=self.user,
            is_active=True,
        )
        schedule = FeedingSchedule.objects.create(
            pet=pet,
            created_by=self.user,
            time_of_day="07:30",
            grams=50,
            repeat_daily=True,
            is_active=True,
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-schedule-track"),
            data={
                "form_type": "update",
                "schedule_id": schedule.id,
                "pet": pet.id,
                "time_of_day": "08:00",
                "grams": 60,
                "repeat_daily": "on",
                "is_active": "on",
            },
        )
        self.assertRedirects(response, reverse("user-schedule-track"))
        schedule.refresh_from_db()
        self.assertEqual(str(schedule.time_of_day), "08:00:00")
        self.assertEqual(schedule.grams, 60)

    def test_user_can_delete_schedule_they_created(self):
        pet = Pet.objects.create(
            name="SchedDeletePet",
            pet_type=Pet.TYPE_CAT,
            age_years=2,
            weight_kg=4.3,
            owner=self.user,
            is_active=True,
        )
        schedule = FeedingSchedule.objects.create(
            pet=pet,
            created_by=self.user,
            time_of_day="09:15",
            grams=35,
            repeat_daily=True,
            is_active=True,
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-schedule-track"),
            data={
                "form_type": "delete",
                "schedule_id": schedule.id,
            },
        )
        self.assertRedirects(response, reverse("user-schedule-track"))
        self.assertFalse(FeedingSchedule.objects.filter(id=schedule.id).exists())

    def test_user_cannot_update_schedule_not_created_by_them(self):
        pet = Pet.objects.create(
            name="NotCreatorPet",
            pet_type=Pet.TYPE_DOG,
            age_years=4,
            weight_kg=12.0,
            owner=self.user,
            is_active=True,
        )
        schedule = FeedingSchedule.objects.create(
            pet=pet,
            created_by=self.other_user,
            time_of_day="06:45",
            grams=45,
            repeat_daily=True,
            is_active=True,
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("user-schedule-track"),
            data={
                "form_type": "update",
                "schedule_id": schedule.id,
                "pet": pet.id,
                "time_of_day": "07:15",
                "grams": 70,
                "repeat_daily": "on",
                "is_active": "on",
            },
        )
        self.assertRedirects(response, reverse("user-schedule-track"))
        schedule.refresh_from_db()
        self.assertEqual(str(schedule.time_of_day), "06:45:00")
        self.assertEqual(schedule.grams, 45)
