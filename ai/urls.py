from django.urls import path

from ai.views import (
    adopt_recommendation_action_view,
    adopt_recommendation_api,
    generate_recommendation_action_view,
    generate_recommendation_api,
    recommendations_view,
)

urlpatterns = [
    path("recommendations", recommendations_view, name="recommendations"),
    path("recommendations/generate", generate_recommendation_action_view, name="recommendations-generate-action"),
    path("recommendations/adopt", adopt_recommendation_action_view, name="recommendations-adopt-action"),
    path("api/recommendations/generate", generate_recommendation_api, name="api-recommendation-generate"),
    path("api/recommendations/adopt", adopt_recommendation_api, name="api-recommendation-adopt"),
]
