from __future__ import annotations

import importlib.util
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-secret-key")
DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [host.strip() for host in os.getenv("DJANGO_ALLOWED_HOSTS", "*").split(",") if host.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts.apps.AccountsConfig",
    "pets.apps.PetsConfig",
    "devices.apps.DevicesConfig",
    "feeding.apps.FeedingConfig",
    "ai.apps.AiConfig",
    "alerts.apps.AlertsConfig",
    "dashboard.apps.DashboardConfig",
]

if importlib.util.find_spec("django_apscheduler") is not None:
    INSTALLED_APPS.append("django_apscheduler")

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        "OPTIONS": {
            "timeout": int(os.getenv("SQLITE_TIMEOUT", "30")),
        },
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.getenv("PETFEED_TIME_ZONE", "UTC")
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "templates" / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/dashboard"

LOW_FOOD_THRESHOLD_PERCENT = int(os.getenv("LOW_FOOD_THRESHOLD_PERCENT", "20"))
SCHEDULER_TICK_SECONDS = int(os.getenv("SCHEDULER_TICK_SECONDS", "30"))
SCHEDULER_LOCK_RETRIES = int(os.getenv("SCHEDULER_LOCK_RETRIES", "5"))
BACKUP_RETENTION_DAYS = int(os.getenv("BACKUP_RETENTION_DAYS", "14"))

EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "petfeeder@localhost")

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = os.getenv("TWILIO_FROM_NUMBER", "")
TWILIO_TO_NUMBER = os.getenv("TWILIO_TO_NUMBER", "")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3-flash")
GEMINI_TIMEOUT_SEC = float(os.getenv("GEMINI_TIMEOUT_SEC", "20"))

HARDWARE_SIMULATION = os.getenv("HARDWARE_SIMULATION", "1") == "1"

LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
        "app_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "app.log"),
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 5,
            "formatter": "standard",
        },
        "scheduler_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "scheduler.log"),
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 5,
            "formatter": "standard",
        },
    },
    "loggers": {
        "": {
            "handlers": ["console", "app_file"],
            "level": "INFO",
        },
        "feeding.scheduler": {
            "handlers": ["console", "scheduler_file"],
            "level": "INFO",
            "propagate": False,
        },
    },
}

HW_GPIO_IR = int(os.getenv("HW_GPIO_IR", "17"))
HW_GPIO_ULTRASONIC_TRIG = int(os.getenv("HW_GPIO_ULTRASONIC_TRIG", "27"))
HW_GPIO_ULTRASONIC_ECHO = int(os.getenv("HW_GPIO_ULTRASONIC_ECHO", "22"))
HW_GPIO_HX711_DT = int(os.getenv("HW_GPIO_HX711_DT", "4"))
HW_GPIO_HX711_SCK = int(os.getenv("HW_GPIO_HX711_SCK", "18"))
HW_GPIO_STEPPER_IN1 = int(os.getenv("HW_GPIO_STEPPER_IN1", "5"))
HW_GPIO_STEPPER_IN2 = int(os.getenv("HW_GPIO_STEPPER_IN2", "6"))
HW_GPIO_STEPPER_IN3 = int(os.getenv("HW_GPIO_STEPPER_IN3", "13"))
HW_GPIO_STEPPER_IN4 = int(os.getenv("HW_GPIO_STEPPER_IN4", "19"))
HW_GPIO_LED_GREEN = int(os.getenv("HW_GPIO_LED_GREEN", "20"))
HW_GPIO_LED_RED = int(os.getenv("HW_GPIO_LED_RED", "21"))
HW_GPIO_BUZZER = int(os.getenv("HW_GPIO_BUZZER", "23"))

HW_IR_ACTIVE_LOW = os.getenv("HW_IR_ACTIVE_LOW", "1") == "1"
HW_ULTRASONIC_TIMEOUT_SEC = float(os.getenv("HW_ULTRASONIC_TIMEOUT_SEC", "0.03"))
HW_ULTRASONIC_SAMPLES = int(os.getenv("HW_ULTRASONIC_SAMPLES", "5"))
HW_STEPPER_STEP_DELAY_SEC = float(os.getenv("HW_STEPPER_STEP_DELAY_SEC", "0.0015"))
HW_HX711_SAMPLES = int(os.getenv("HW_HX711_SAMPLES", "5"))
HW_HX711_TIMEOUT_SEC = float(os.getenv("HW_HX711_TIMEOUT_SEC", "0.2"))
HW_HX711_SETTLE_SEC = float(os.getenv("HW_HX711_SETTLE_SEC", "0.25"))


