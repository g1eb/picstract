"""Django settings for Picstract. All environment-specific values come from env vars / .env."""

from pathlib import Path

import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CORS_ALLOWED_ORIGINS=(list, ["http://localhost:5173"]),
)
environ.Env.read_env(BASE_DIR.parent / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "core",
    "papers",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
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
        "DIRS": [],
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

DATABASES = {"default": env.db("DATABASE_URL")}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Uploads: keep MAX_UPLOAD_MB in line with nginx client_max_body_size
MAX_UPLOAD_MB = env.int("MAX_UPLOAD_MB", default=20)
MAX_PDF_PAGES = env.int("MAX_PDF_PAGES", default=60)
UPLOADS_PER_CLIENT_PER_DAY = env.int("UPLOADS_PER_CLIENT_PER_DAY", default=3)

# Hard stop on API spend: new jobs are refused once this month's spend reaches the cap
MONTHLY_BUDGET_USD = env.float("MONTHLY_BUDGET_USD", default=500.0)
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_MB * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# CORS (the Vite dev server runs on another port)
CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")

# Django REST Framework
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": "120/minute"},
}

# Celery
CELERY_BROKER_URL = env("REDIS_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = CELERY_BROKER_URL
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_TIME_LIMIT = 15 * 60

# External services
GROBID_URL = env("GROBID_URL", default="http://localhost:8070")
GROBID_TIMEOUT = env.int("GROBID_TIMEOUT", default=180)

# Claude models per pipeline stage (ANTHROPIC_API_KEY is read by the SDK from the environment)
CLASSIFIER_MODEL = env("CLASSIFIER_MODEL", default="claude-haiku-5-5")
ANALYSIS_MODEL = env("ANALYSIS_MODEL", default="claude-opus-5-5")
ANALYSIS_EFFORT = env("ANALYSIS_EFFORT", default="high")

# Cloudflare Turnstile on uploads. In development the default is Cloudflare's always-pass test secret;
# in production the variable is required.
TURNSTILE_TEST_SECRET_KEY = "1x0000000000000000000000000000000AA"
TURNSTILE_SECRET_KEY = env("TURNSTILE_SECRET_KEY", default="")
if not TURNSTILE_SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("Set TURNSTILE_SECRET_KEY: uploads must be protected in production.")
    TURNSTILE_SECRET_KEY = TURNSTILE_TEST_SECRET_KEY

# Panel illustrations (Recraft)
RECRAFT_API_KEY = env("RECRAFT_API_KEY", default="")
ILLUSTRATION_MODEL = env("ILLUSTRATION_MODEL", default="recraftv4_1_flash_v2")
ILLUSTRATION_SIZE = env("ILLUSTRATION_SIZE", default="1:1")
