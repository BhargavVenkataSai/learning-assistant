"""
Django settings for Learning Assistant project.
"""
import os
import sys
from pathlib import Path
from datetime import timedelta
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent

# Load environment variables
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BASE_DIR / ".env")

# Quick-start development settings - unsuitable for production
_INSECURE_SECRET_KEY_DEFAULT = (
    "django-insecure-learning-assistant-ai-platform-dev-key-change-in-production"
)
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", _INSECURE_SECRET_KEY_DEFAULT)

DEBUG = os.getenv("DJANGO_DEBUG", "True").lower() in ("true", "1", "t", "yes")

ALLOWED_HOSTS = [h.strip() for h in os.getenv("DJANGO_ALLOWED_HOSTS", "*").split(",") if h.strip()]

# Fail fast rather than silently serving an insecure production deployment.
# Skipped for `manage.py test` / pytest so CI and local test runs never need
# production env vars configured.
_RUNNING_TESTS = "test" in sys.argv or "pytest" in sys.modules
if not DEBUG and not _RUNNING_TESTS:
    if SECRET_KEY == _INSECURE_SECRET_KEY_DEFAULT:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be set to a unique, secret value when DJANGO_DEBUG=False."
        )
    if "*" in ALLOWED_HOSTS:
        raise ImproperlyConfigured(
            "DJANGO_ALLOWED_HOSTS must be set to explicit host(s) when DJANGO_DEBUG=False "
            "(wildcard '*' is not permitted in production)."
        )

# Application definition
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # Third-party packages
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",

    # Local application apps
    "apps.users.apps.UsersConfig",
    "apps.profiles.apps.ProfilesConfig",
    "apps.learning.apps.LearningConfig",
    "apps.research.apps.ResearchConfig",
    "apps.ai_service.apps.AiServiceConfig",
]

# Custom User Model
AUTH_USER_MODEL = "users.User"

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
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
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Database Configuration
# Primary: PostgreSQL. Fallback: SQLite
DB_ENGINE = os.getenv("DB_ENGINE", "postgresql")
DB_NAME = os.getenv("DB_NAME", "learning_assistant")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")

if DB_ENGINE == "postgresql" and os.getenv("USE_POSTGRES", "False").lower() in ("true", "1", "t", "yes"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": DB_NAME,
            "USER": DB_USER,
            "PASSWORD": DB_PASSWORD,
            "HOST": DB_HOST,
            "PORT": DB_PORT,
        }
    }
else:
    # SQLite fallback for seamless local execution & testing
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "learning_assistant_django.db",
        }
    }

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# Internationalization
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Django REST Framework Configuration
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 10,
    "DATETIME_FORMAT": "%Y-%m-%dT%H:%M:%SZ",
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": os.getenv("DRF_THROTTLE_ANON_RATE", "100/min"),
        "user": os.getenv("DRF_THROTTLE_USER_RATE", "300/min"),
        # Tighter scope applied explicitly to auth endpoints (register/login)
        # to slow down credential-stuffing / brute-force attempts.
        "auth": os.getenv("DRF_THROTTLE_AUTH_RATE", "10/min"),
        "study_summary": "5/min",
    },
}

# SimpleJWT Settings
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=4),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    # Blacklist the old refresh token as soon as it is rotated, so a leaked
    # or replayed refresh token stops working the moment the legitimate
    # client refreshes. Requires the frontend to persist the *new* rotated
    # refresh token returned on every /auth/refresh/ call (see api.js).
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# CORS Settings
# In development (DEBUG=True) allow any localhost/127.0.0.1 origin for
# convenience. In production, an explicit allowlist must be supplied via
# DJANGO_CORS_ALLOWED_ORIGINS (comma-separated) — wildcard origins are never
# permitted once DEBUG=False.
CORS_ALLOW_CREDENTIALS = True
_cors_env = os.getenv("DJANGO_CORS_ALLOWED_ORIGINS", "")
CORS_ALLOWED_ORIGINS = [o.strip() for o in _cors_env.split(",") if o.strip()]

if DEBUG:
    CORS_ALLOW_ALL_ORIGINS = not CORS_ALLOWED_ORIGINS
    CORS_ALLOWED_ORIGIN_REGEXES = [
        r"^http://localhost:\d+$",
        r"^http://127\.0\.0\.1:\d+$",
    ]
else:
    CORS_ALLOW_ALL_ORIGINS = False
    if not CORS_ALLOWED_ORIGINS and not _RUNNING_TESTS:
        raise ImproperlyConfigured(
            "DJANGO_CORS_ALLOWED_ORIGINS must be set to explicit origin(s) when DJANGO_DEBUG=False."
        )

# Logging
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": os.getenv("DJANGO_LOG_LEVEL", "INFO" if DEBUG else "WARNING"),
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": os.getenv("DJANGO_LOG_LEVEL", "INFO" if DEBUG else "WARNING"),
            "propagate": False,
        },
        "apps": {
            "handlers": ["console"],
            "level": os.getenv("APPS_LOG_LEVEL", "INFO"),
            "propagate": False,
        },
    },
}

# --- External Service Configuration ---

# Groq AI
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# Apify
APIFY_API_TOKEN = os.getenv("APIFY_API_TOKEN", "")

# ChromaDB
CHROMA_DATA_PATH = str(BASE_DIR / "chroma_data")

# Test runs share a single process/cache across the whole suite, and many
# unrelated tests call /auth/login/ or /auth/register/ for setup. A real
# cache backend would let DRF's rate throttling (see REST_FRAMEWORK above)
# bleed across unrelated tests and cause order-dependent failures. Disable
# caching (and therefore throttling) by default during tests; the dedicated
# throttle test explicitly opts back into a real cache via override_settings.
if _RUNNING_TESTS:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.dummy.DummyCache",
        }
    }

