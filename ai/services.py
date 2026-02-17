from __future__ import annotations

import datetime as dt
import json
import logging
import re
import statistics
from dataclasses import asdict, dataclass
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request

import numpy as np
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from ai.models import AIRecommendation, MLModelSnapshot
from common.db.retry import with_sqlite_retry
from feeding.models import FeedingLog, FeedingSchedule


SAFE_BOUNDS = {
    "dog": (100, 800),
    "cat": (40, 300),
    "other": (20, 400),
}

GRAMS_PER_KG = {
    "dog": 20,
    "cat": 18,
    "other": 15,
}

SUGGESTED_TIMES = {
    "dog": {
        "young": ["06:30", "12:30", "18:30"],
        "adult": ["07:00", "17:30"],
    },
    "cat": {
        "young": ["07:00", "13:00", "19:00"],
        "adult": ["08:00", "18:00"],
    },
    "other": {
        "young": ["08:00", "14:00", "20:00"],
        "adult": ["08:00", "20:00"],
    },
}


@dataclass
class RecommendationResult:
    recommendation: AIRecommendation
    ml_used: bool


logger = logging.getLogger(__name__)
TIME_PATTERN = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*$")


def _normalize_time_string(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    matched = TIME_PATTERN.match(value)
    if not matched:
        return None

    hour = int(matched.group(1))
    minute = int(matched.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return f"{hour:02d}:{minute:02d}"


def _normalize_suggested_times(candidate: object, fallback_times: list[str]) -> list[str]:
    candidate_values = candidate if isinstance(candidate, list) else []
    normalized: list[str] = []
    for value in candidate_values:
        clean = _normalize_time_string(value)
        if clean and clean not in normalized:
            normalized.append(clean)

    if normalized:
        return normalized

    fallback_normalized: list[str] = []
    for value in fallback_times:
        clean = _normalize_time_string(value)
        if clean and clean not in fallback_normalized:
            fallback_normalized.append(clean)

    return fallback_normalized or ["08:00", "18:00"]


def _extract_json_object(raw_text: str) -> dict[str, object]:
    text = raw_text.strip()
    if not text:
        raise ValueError("empty model response")

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    matched = re.search(r"\{[\s\S]*\}", text)
    if not matched:
        raise ValueError("model response does not include a JSON object")

    parsed = json.loads(matched.group(0))
    if not isinstance(parsed, dict):
        raise ValueError("model JSON payload is not an object")
    return parsed


def _build_recommendation_copy(
    *,
    pet_name: str,
    daily_grams: int,
    times: list[str],
    ml_rationale: dict[str, object],
) -> tuple[str, str]:
    safe_times = times or ["08:00", "18:00"]
    meals = max(1, len(safe_times))
    per_meal = max(1, int(round(daily_grams / meals)))
    times_label = ", ".join(safe_times)

    message = (
        f"{pet_name} should receive about {daily_grams}g daily "
        f"split into {meals} meal(s) (~{per_meal}g each) at {times_label}."
    )

    if bool(ml_rationale.get("ml_used")):
        model_version = ml_rationale.get("model_version", "ridge-v1")
        ml_prediction = ml_rationale.get("ml_prediction")
        if isinstance(ml_prediction, (int, float)):
            prediction_text = f"{float(ml_prediction):.1f}g/day"
        else:
            prediction_text = "model-adjusted amount"

        summary = (
            f"AI summary: ML model {model_version} reviewed recent successful feeding behavior, "
            f"estimated {prediction_text}, then produced a safe final target of {daily_grams}g/day."
        )
    else:
        summary = (
            f"AI summary: rule-based recommendation only. The plan uses pet profile signals "
            f"(weight, age, and safe feeding bounds) because historical data is currently "
            f"insufficient for ML adjustment."
        )

    return message, summary


def recommendation_message_summary(recommendation: AIRecommendation) -> tuple[str, str]:
    rationale = recommendation.rationale_json or {}
    message = rationale.get("message")
    summary = rationale.get("summary")
    if message and summary:
        return str(message), str(summary)

    generated_message, generated_summary = _build_recommendation_copy(
        pet_name=recommendation.pet.name,
        daily_grams=recommendation.daily_grams,
        times=list(recommendation.suggested_times_json or []),
        ml_rationale=dict(rationale.get("ml") or {}),
    )
    return str(message or generated_message), str(summary or generated_summary)


def _safe_clamp(pet_type: str, grams: int) -> int:
    min_g, max_g = SAFE_BOUNDS.get(pet_type, SAFE_BOUNDS["other"])
    return max(min_g, min(max_g, grams))


def _gemini_flash3_recommendation(
    *,
    pet,
    candidate_daily_grams: int,
    candidate_times: list[str],
    ml_rationale: dict[str, object],
    user_message: str = "",
) -> tuple[int, list[str], str, str, dict[str, object]]:
    api_key = str(getattr(settings, "GEMINI_API_KEY", "") or "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    model = str(getattr(settings, "GEMINI_MODEL", "gemini-3-flash") or "gemini-3-flash").strip()
    timeout_sec = float(getattr(settings, "GEMINI_TIMEOUT_SEC", 20))
    bounds = SAFE_BOUNDS.get(pet.pet_type, SAFE_BOUNDS["other"])

    payload_context = {
        "pet_name": pet.name,
        "pet_type": pet.pet_type,
        "age_years": pet.age_years,
        "weight_kg": float(pet.weight_kg),
        "safe_daily_grams_range": [bounds[0], bounds[1]],
        "candidate_daily_grams": candidate_daily_grams,
        "candidate_times": candidate_times,
        "ml_context": ml_rationale,
        "user_message": user_message,
    }

    prompt = (
        "You are Google Gemini Flash 3 acting as a pet feeding recommendation assistant. "
        "Return STRICT JSON only with keys: daily_grams (int), suggested_times (array of HH:MM), "
        "message (string), summary (string). "
        "If user_message is provided, respond to it directly but keep the recommendation practical and safe. "
        "Keep values safe and practical. "
        f"Input data: {json.dumps(payload_context)}"
    )

    request_body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{urllib_parse.quote(model, safe='-_.')}:generateContent?key="
        f"{urllib_parse.quote(api_key, safe='')}"
    )

    req = urllib_request.Request(
        url=url,
        data=json.dumps(request_body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib_request.urlopen(req, timeout=timeout_sec) as response:
            raw_response = response.read().decode("utf-8")
    except urllib_error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Gemini HTTP {exc.code}: {body[:240]}") from exc
    except urllib_error.URLError as exc:
        raise RuntimeError(f"Gemini request failed: {exc.reason}") from exc

    outer_payload = json.loads(raw_response)
    candidates = outer_payload.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini returned no candidates")

    parts = ((candidates[0] or {}).get("content") or {}).get("parts") or []
    model_text = "".join(
        part.get("text", "") for part in parts if isinstance(part, dict) and isinstance(part.get("text"), str)
    ).strip()
    if not model_text:
        raise RuntimeError("Gemini returned empty text")

    parsed = _extract_json_object(model_text)

    raw_daily = parsed.get("daily_grams", candidate_daily_grams)
    try:
        parsed_daily = int(raw_daily)
    except (TypeError, ValueError):
        parsed_daily = candidate_daily_grams
    parsed_daily = _safe_clamp(pet.pet_type, parsed_daily)

    parsed_times = _normalize_suggested_times(parsed.get("suggested_times"), candidate_times)

    fallback_message, fallback_summary = _build_recommendation_copy(
        pet_name=pet.name,
        daily_grams=parsed_daily,
        times=parsed_times,
        ml_rationale=ml_rationale,
    )
    parsed_message = str(parsed.get("message") or "").strip() or fallback_message
    parsed_summary = str(parsed.get("summary") or "").strip() or fallback_summary

    meta = {
        "used": True,
        "provider": "google_gemini",
        "model": model,
    }
    return parsed_daily, parsed_times, parsed_message, parsed_summary, meta


def _rule_baseline(pet) -> tuple[int, list[str], dict[str, object]]:
    weight = float(pet.weight_kg)
    grams = int(round(weight * GRAMS_PER_KG.get(pet.pet_type, GRAMS_PER_KG["other"])))

    age_factor = 1.0
    age_bucket = "adult"
    if pet.age_years < 1:
        age_factor = 1.2
        age_bucket = "young"
    elif pet.age_years >= 8:
        age_factor = 0.9

    grams = int(round(grams * age_factor))
    grams = _safe_clamp(pet.pet_type, grams)

    times = SUGGESTED_TIMES.get(pet.pet_type, SUGGESTED_TIMES["other"])[age_bucket]
    rationale = {
        "rule": {
            "weight_kg": weight,
            "base_rate": GRAMS_PER_KG.get(pet.pet_type, GRAMS_PER_KG["other"]),
            "age_factor": age_factor,
            "clamped_range": SAFE_BOUNDS.get(pet.pet_type, SAFE_BOUNDS["other"]),
        }
    }
    return grams, times, rationale


def _daily_stats(pet, days: int = 30):
    cutoff = timezone.now() - dt.timedelta(days=days)
    logs = (
        FeedingLog.objects.filter(
            pet=pet,
            result=FeedingLog.RESULT_SUCCESS,
            created_at__gte=cutoff,
        )
        .order_by("created_at")
    )

    per_day: dict[dt.date, list[FeedingLog]] = {}
    for log in logs:
        key = timezone.localtime(log.created_at).date()
        per_day.setdefault(key, []).append(log)

    rows = []
    day_keys = sorted(per_day.keys())
    for index, day in enumerate(day_keys):
        day_logs = per_day[day]
        day_target = sum(item.target_grams for item in day_logs)
        day_actual = sum(item.actual_grams for item in day_logs)

        prev_days = day_keys[max(0, index - 7):index]
        prev_targets = [sum(item.target_grams for item in per_day[d]) for d in prev_days]
        prev_actuals = [sum(item.actual_grams for item in per_day[d]) for d in prev_days]

        avg_target = float(sum(prev_targets) / len(prev_targets)) if prev_targets else float(day_target)
        avg_actual = float(sum(prev_actuals) / len(prev_actuals)) if prev_actuals else float(day_actual)
        adherence = float(avg_actual / avg_target) if avg_target else 1.0
        variance = float(statistics.pvariance(prev_actuals)) if len(prev_actuals) > 1 else 0.0

        rows.append(
            {
                "date": day,
                "y": float(day_actual),
                "features": [
                    float(pet.weight_kg),
                    float(pet.age_years),
                    avg_target,
                    avg_actual,
                    adherence,
                    variance,
                ],
            }
        )

    return rows


def _fit_ridge(X: np.ndarray, y: np.ndarray, l2_lambda: float = 0.5) -> np.ndarray:
    n_features = X.shape[1]
    identity = np.eye(n_features)
    return np.linalg.inv(X.T @ X + l2_lambda * identity) @ X.T @ y


def _ml_adjustment(pet, rule_grams: int) -> tuple[int, dict[str, object], bool]:
    rows = _daily_stats(pet)
    total_valid_logs = FeedingLog.objects.filter(pet=pet, result=FeedingLog.RESULT_SUCCESS).count()
    if total_valid_logs < 30 or len(rows) < 7:
        return rule_grams, {"ml_used": False, "reason": "insufficient_data"}, False

    X = np.array([row["features"] for row in rows], dtype=float)
    y = np.array([row["y"] for row in rows], dtype=float)

    coefficients = _fit_ridge(X, y)

    last_window = rows[-7:]
    avg_target = float(sum(row["features"][2] for row in last_window) / len(last_window))
    avg_actual = float(sum(row["features"][3] for row in last_window) / len(last_window))
    adherence = float(sum(row["features"][4] for row in last_window) / len(last_window))
    variance = float(sum(row["features"][5] for row in last_window) / len(last_window))

    feature_vector = np.array([
        float(pet.weight_kg),
        float(pet.age_years),
        avg_target,
        avg_actual,
        adherence,
        variance,
    ])

    ml_prediction = float(feature_vector @ coefficients)
    blended = int(round((rule_grams * 0.4) + (ml_prediction * 0.6)))
    adjusted = _safe_clamp(pet.pet_type, blended)

    residuals = y - (X @ coefficients)
    mae = float(np.mean(np.abs(residuals))) if len(residuals) else 0.0

    snapshot = MLModelSnapshot.objects.create(
        version=f"ridge-v1-{timezone.now().strftime('%Y%m%d%H%M%S')}",
        feature_schema_json={
            "features": [
                "weight_kg",
                "age_years",
                "avg_target_7d",
                "avg_actual_7d",
                "adherence_7d",
                "variance_7d",
            ]
        },
        coefficients_json={"coefficients": coefficients.tolist()},
        metrics_json={"mae": mae, "samples": len(rows)},
    )

    rationale = {
        "ml_used": True,
        "model_version": snapshot.version,
        "ml_prediction": ml_prediction,
        "blended_output": blended,
        "clamped_output": adjusted,
        "mae": mae,
    }
    return adjusted, rationale, True


@with_sqlite_retry()
@transaction.atomic
def generate_recommendation(*, pet, user_message: str = "") -> RecommendationResult:
    rule_grams, times, rationale = _rule_baseline(pet)
    adjusted_grams, ml_rationale, ml_used = _ml_adjustment(pet, rule_grams)
    cleaned_user_message = user_message.strip()[:800]

    fallback_message, fallback_summary = _build_recommendation_copy(
        pet_name=pet.name,
        daily_grams=adjusted_grams,
        times=times,
        ml_rationale=ml_rationale,
    )
    if cleaned_user_message:
        fallback_message = f"User note: {cleaned_user_message} {fallback_message}"

    final_grams = adjusted_grams
    final_times = times
    final_message = fallback_message
    final_summary = fallback_summary
    model_used = "rule_ml" if ml_used else "rule"
    gemini_meta: dict[str, object] = {
        "used": False,
        "provider": "google_gemini",
        "model": str(getattr(settings, "GEMINI_MODEL", "gemini-3-flash") or "gemini-3-flash"),
    }

    try:
        (
            final_grams,
            final_times,
            final_message,
            final_summary,
            returned_meta,
        ) = _gemini_flash3_recommendation(
            pet=pet,
            candidate_daily_grams=adjusted_grams,
            candidate_times=times,
            ml_rationale=ml_rationale,
            user_message=cleaned_user_message,
        )
        gemini_meta.update(returned_meta)
        model_used = str(gemini_meta.get("model", model_used))
    except Exception as exc:
        error_text = str(exc)
        gemini_meta["error"] = error_text
        logger.warning("Gemini Flash 3 unavailable; falling back to local model: %s", error_text)

    rationale.update(
        {
            "ml": ml_rationale,
            "gemini": gemini_meta,
            "user_message": cleaned_user_message,
            "message": final_message,
            "summary": final_summary,
        }
    )
    model_used = model_used[:32]
    recommendation = AIRecommendation.objects.create(
        pet=pet,
        daily_grams=final_grams,
        suggested_times_json=final_times,
        rationale_json=rationale,
        model_used=model_used,
    )
    return RecommendationResult(recommendation=recommendation, ml_used=ml_used)


@with_sqlite_retry()
@transaction.atomic
def adopt_recommendation(*, recommendation: AIRecommendation, actor=None) -> list[FeedingSchedule]:
    times = recommendation.suggested_times_json or []
    if not times:
        raise ValueError("Recommendation has no suggested times")

    meals = len(times)
    base = recommendation.daily_grams // meals
    rem = recommendation.daily_grams % meals

    schedules: list[FeedingSchedule] = []
    for index, value in enumerate(times):
        hour, minute = [int(part) for part in value.split(":", 1)]
        grams = base + (1 if index < rem else 0)
        defaults = {
            "grams": grams,
            "repeat_daily": True,
            "is_active": True,
        }
        if actor is not None:
            defaults["created_by"] = actor

        schedule, _ = FeedingSchedule.objects.update_or_create(
            pet=recommendation.pet,
            time_of_day=dt.time(hour=hour, minute=minute),
            defaults=defaults,
        )
        schedules.append(schedule)

    recommendation.adopted_at = timezone.now()
    recommendation.save(update_fields=["adopted_at"])
    return schedules


def recommendation_as_dict(result: RecommendationResult) -> dict[str, object]:
    rec = result.recommendation
    rationale = rec.rationale_json or {}
    message, summary = recommendation_message_summary(rec)

    payload = {
        "id": rec.id,
        "pet_id": rec.pet_id,
        "daily_grams": rec.daily_grams,
        "suggested_times": rec.suggested_times_json,
        "rationale": rationale,
        "user_message": rationale.get("user_message", ""),
        "message": message,
        "summary": summary,
        "model_used": rec.model_used,
        "created_at": rec.created_at.isoformat(),
        "ml_used": result.ml_used,
    }
    return payload
