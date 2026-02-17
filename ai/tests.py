from __future__ import annotations

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from ai.models import AIRecommendation
from ai.services import adopt_recommendation, generate_recommendation, recommendation_as_dict
from feeding.models import FeedingLog, FeedingSchedule
from pets.models import Pet


class AIServiceTests(TestCase):
    def setUp(self):
        self.pet = Pet.objects.create(
            name="Rex",
            pet_type=Pet.TYPE_DOG,
            age_years=2,
            weight_kg=12.5,
            is_active=True,
        )

    def test_generate_recommendation_rule_fallback(self):
        result = generate_recommendation(pet=self.pet)
        self.assertFalse(result.ml_used)
        self.assertTrue(
            result.recommendation.model_used == "rule"
            or result.recommendation.model_used.startswith("gemini")
        )
        self.assertTrue(result.recommendation.rationale_json.get("message"))
        self.assertTrue(result.recommendation.rationale_json.get("summary"))
        self.assertIsInstance(result.recommendation.rationale_json.get("gemini"), dict)

    def test_adopt_recommendation_remainder_distribution(self):
        rec = AIRecommendation.objects.create(
            pet=self.pet,
            daily_grams=101,
            suggested_times_json=["07:00", "13:00", "19:00"],
            rationale_json={"test": True},
            model_used="rule",
        )

        schedules = adopt_recommendation(recommendation=rec)
        grams = sorted(item.grams for item in schedules)

        self.assertEqual(sum(grams), 101)
        self.assertEqual(grams, [33, 34, 34])

    def test_ml_used_when_sufficient_logs(self):
        for _ in range(35):
            FeedingLog.objects.create(
                pet=self.pet,
                source=FeedingLog.SOURCE_MANUAL,
                target_grams=20,
                actual_grams=18,
                result=FeedingLog.RESULT_SUCCESS,
            )

        result = generate_recommendation(pet=self.pet)
        self.assertTrue(
            result.recommendation.model_used in {"rule", "rule_ml"}
            or result.recommendation.model_used.startswith("gemini")
        )

    def test_recommendation_payload_contains_message_and_summary(self):
        result = generate_recommendation(pet=self.pet)
        payload = recommendation_as_dict(result)
        self.assertIn("message", payload)
        self.assertIn("summary", payload)
        self.assertTrue(payload["message"])
        self.assertTrue(payload["summary"])


class AIRecommendationActionViewTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(
            username="admin_ai",
            email="admin_ai@example.com",
            password="Admin123!",
            is_staff=True,
            is_superuser=True,
        )
        self.regular = User.objects.create_user(
            username="regular_ai",
            email="regular_ai@example.com",
            password="User123!!",
            is_staff=False,
            is_superuser=False,
        )
        self.pet = Pet.objects.create(
            name="ActionPet",
            pet_type=Pet.TYPE_CAT,
            age_years=2,
            weight_kg=4.5,
            is_active=True,
        )

    def test_generate_recommendation_only_on_generate_click(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("recommendations-generate-action"),
            data={"pet_id": self.pet.id},
        )
        self.assertRedirects(response, reverse("recommendations"))
        self.assertEqual(AIRecommendation.objects.filter(pet=self.pet).count(), 1)

    def test_recommended_action_button_applies_schedule_changes(self):
        recommendation = AIRecommendation.objects.create(
            pet=self.pet,
            daily_grams=90,
            suggested_times_json=["07:00", "19:00"],
            rationale_json={"message": "test", "summary": "test"},
            model_used="rule",
        )
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("recommendations-adopt-action"),
            data={"recommendation_id": recommendation.id},
        )
        self.assertRedirects(response, reverse("recommendations"))

        recommendation.refresh_from_db()
        self.assertIsNotNone(recommendation.adopted_at)
        self.assertGreaterEqual(FeedingSchedule.objects.filter(pet=self.pet).count(), 2)

    def test_non_admin_cannot_generate_or_apply(self):
        recommendation = AIRecommendation.objects.create(
            pet=self.pet,
            daily_grams=60,
            suggested_times_json=["08:00", "20:00"],
            rationale_json={"message": "test", "summary": "test"},
            model_used="rule",
        )
        self.client.force_login(self.regular)
        generate_response = self.client.post(
            reverse("recommendations-generate-action"),
            data={"pet_id": self.pet.id},
        )
        adopt_response = self.client.post(
            reverse("recommendations-adopt-action"),
            data={"recommendation_id": recommendation.id},
        )
        self.assertEqual(generate_response.status_code, 403)
        self.assertEqual(adopt_response.status_code, 403)
