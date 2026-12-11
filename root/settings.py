"""HuquqBor — Django sozlamalari.

Barcha sirlar va muhitga bog'liq qiymatlar environment o'zgaruvchilaridan (yoki .env faylidan) o'qiladi.
Production rejimida (DJANGO_DEBUG=0, HUQUQBOR_DEMO=0) majburiy sirlar berilmasa, tizim aniq xato bilan to'xtaydi.
"""
from __future__ import annotations

import os
import sys
from datetime import timedelta
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    if not path.is_file() or "pytest" in sys.modules:
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if value[:1] in "\"'" and value[-1:] == value[:1] and len(value) >= 2:
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)


_load_dotenv(BASE_DIR / ".env")


def env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def env_bool(name: str, default: bool = False) -> bool:
    value = env(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    value = env(name)
    return int(value) if value is not None else default


TESTING = "pytest" in sys.modules or env_bool("HUQUQBOR_TESTING")
DEBUG = env_bool("DJANGO_DEBUG", False)
# Demo/sandbox rejimi: SMS va 2FA kodlari javobda ko'rsatiladi, to'lov va OneID sinov sahifasi orqali ishlaydi.
DEMO_MODE = env_bool("HUQUQBOR_DEMO", DEBUG or TESTING)


def required(name: str, dev_default: str) -> str:
    value = env(name)
    if value:
        return value
    if DEBUG or TESTING or DEMO_MODE:
        return dev_default
    raise ImproperlyConfigured(f"{name} berilmagan (production rejimi).")


SECRET_KEY = required("DJANGO_SECRET_KEY", "dev-only-insecure-huquqbor-key-0123456789abcdef")
FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY", "")  # bo'sh bo'lsa (faqat dev) SECRET_KEY dan hosil qilinadi
if not FIELD_ENCRYPTION_KEY and not (DEBUG or TESTING or DEMO_MODE):
    raise ImproperlyConfigured("FIELD_ENCRYPTION_KEY berilmagan (production rejimi).")

ALLOWED_HOSTS = ['huquqbor-master.onrender.com']
# ALLOWED_HOSTS = [h.strip() for h in (env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver") or "").split(",") if h.strip() or 'huquqbor-master.onrender.com']
CSRF_TRUSTED_ORIGINS = [o.strip() for o in (env("DJANGO_CSRF_TRUSTED_ORIGINS", "") or "").split(",") if o.strip()]
CORS_ALLOWED_ORIGINS = [o.strip() for o in (env("CORS_ALLOWED_ORIGINS", "http://localhost:5173") or "").split(",") if o.strip()]
PUBLIC_URL = env("PUBLIC_URL", "http://127.0.0.1:8000")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "django_filters",
    "drf_spectacular",
    "app",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware" ,
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "app.services.middleware.SecurityHeadersMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "app.services.middleware.RequestContextMiddleware",
]

ROOT_URLCONF = "root.urls"
WSGI_APPLICATION = "root.wsgi.application"
ASGI_APPLICATION = "root.asgi.application"
AUTH_USER_MODEL = "app.User"

FRONTEND_DIST = Path(env("FRONTEND_DIST", str(BASE_DIR / "templates" / "dist")) or BASE_DIR / "templates" / "dist")  # yig'ilgan React sayt (templates/ da manba kodi)

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [FRONTEND_DIST],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

DATABASES = {
    "default": dj_database_url.parse(
        env("DATABASE_URL", f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
        conn_max_age=env_int("DB_CONN_MAX_AGE", 60),
        conn_health_checks=True,
    )
}
if DATABASES["default"]["ENGINE"].endswith("sqlite3"):
    DATABASES["default"].setdefault("OPTIONS", {})["timeout"] = 20
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CACHES = {
    "default": (
        {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": env("REDIS_URL")}
        if env("REDIS_URL") and not TESTING
        else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    )
}

CORS_ALLOWED_ORIGINS = [
    'http://localhost:3000',
    'https://your-frontend.vercel.app',
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"] if TESTING else [
    "django.contrib.auth.hashers.ScryptPasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

LANGUAGE_CODE = "uz"
TIME_ZONE = "Asia/Tashkent"   # NFR: UTC da saqlanadi, Toshkent vaqtida ko'rsatiladi
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS: list = []
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "media")) or BASE_DIR / "media")
PRIVATE_ROOT = Path(env("PRIVATE_ROOT", str(BASE_DIR / "media" / "private")) or BASE_DIR / "media" / "private")  # shifrlangan fayllar
WHITENOISE_ROOT = FRONTEND_DIST if FRONTEND_DIST.is_dir() else None
WHITENOISE_INDEX_FILE = False
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not (DEBUG or TESTING or DEMO_MODE)
CSRF_COOKIE_SECURE = not (DEBUG or TESTING or DEMO_MODE)
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"
if env_bool("SECURE_SSL_REDIRECT", False):
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["app.services.jwt_auth.HuquqJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "app.services.drf.CursorPage",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "app.services.infra.problem_handler",
    "DEFAULT_THROTTLE_CLASSES": ["app.services.drf.UserRate", "app.services.drf.AnonRate"],
    "DEFAULT_THROTTLE_RATES": {
        "user": env("RATE_USER", "60/min"),       # NFR: 60 so'rov/daqiqa
        "anon": env("RATE_ANON", "60/min"),
        "ai": env("RATE_AI", "20/min"),           # AI endpointlari 20 so'rov/daqiqa
        "otp": env("RATE_OTP", "30/min" if DEMO_MODE else "5/min"),
    },
    "DATETIME_FORMAT": "iso-8601",
}
if TESTING:
    REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].update({"user": "10000/min", "anon": "10000/min", "ai": "10000/min", "otp": "10000/min"})

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env_int("JWT_ACCESS_MINUTES", 15)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env_int("JWT_REFRESH_DAYS", 30)),
    "ROTATE_REFRESH_TOKENS": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "SIGNING_KEY": SECRET_KEY,
    "USER_ID_CLAIM": "uid",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "HuquqBor API",
    "DESCRIPTION": "HuquqBor — huquqiy savoldan hal qilingan ishgacha. TZ v2.2, 17-bo'lim.",
    "VERSION": "1.0.0",
    "OAS_VERSION": "3.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}

# --- Tashqi xizmatlar (bo'sh bo'lsa — sandbox rejimi) ---
GEMINI_API_KEY = env("GEMINI_API_KEY", "")
GEMINI_MODEL = env("GEMINI_MODEL", "gemini-3.1-flash-lite")
GEMINI_FALLBACK_MODEL = env("GEMINI_FALLBACK_MODEL", "gemini-3.6-flash")
LLM_API_URL = env("LLM_API_URL", "")          # OpenAI-ga mos /v1/chat/completions manzili
LLM_API_KEY = env("LLM_API_KEY", "")
LLM_MODEL = env("LLM_MODEL", "")
LLM_TIMEOUT = env_int("LLM_TIMEOUT", 20)
STT_PROVIDER = env("STT_PROVIDER", "")         # muxlisa | aisha
STT_API_KEY = env("STT_API_KEY", "")
SMS_PROVIDER = env("SMS_PROVIDER", "")         # eskiz
SMS_EMAIL = env("SMS_EMAIL", "")
SMS_PASSWORD = env("SMS_PASSWORD", "")
SMS_FROM = env("SMS_FROM", "4546")
TELEGRAM_BOT_TOKEN = env("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_BOT_USERNAME = env("TELEGRAM_BOT_USERNAME", "huquqbor_bot")
ONEID_CLIENT_ID = env("ONEID_CLIENT_ID", "")
ONEID_CLIENT_SECRET = env("ONEID_CLIENT_SECRET", "")
ONEID_URL = env("ONEID_URL", "https://sso.egov.uz/sso/oauth/Authorization.do")
OCTO_MODE = env("OCTO_MODE", "off").strip().lower()
OCTO_SITE_URL = env("OCTO_SITE_URL", "").strip().rstrip("/")
OCTO_SHOP_ID = env("OCTO_SHOP_ID", "").strip()
OCTO_SECRET = env("OCTO_SECRET", "")
OCTO_NOTIFY_KEY = env("OCTO_NOTIFY_KEY", "")
OCTO_FORMATION_ID = env("OCTO_FORMATION_ID", "").strip()
OCTO_PLATFORM_SHOP_ID = env("OCTO_PLATFORM_SHOP_ID", "").strip()
PAYME_KEY = env("PAYME_KEY", "")
CLICK_SECRET = env("CLICK_SECRET", "")
UZUM_SECRET = env("UZUM_SECRET", "")
SANDBOX_PAYMENT_SECRET = required("SANDBOX_PAYMENT_SECRET", "sandbox-payment-secret")
OCR_LANGS = env("OCR_LANGS", "uzb+uzb_cyrl+rus+eng")
VIDEO_BASE_URL = env("VIDEO_BASE_URL", "https://meet.jit.si/huquqbor-")
CELERY_BROKER_URL = env("CELERY_BROKER_URL", env("REDIS_URL", ""))

# --- Biznes qoidalari (TZ dagi takliflar; .env orqali o'zgartiriladi) ---
HOLD_MINUTES = env_int("HOLD_MINUTES", 10)                       # SR-01
LAWYER_RESPONSE_HOURS = env_int("LAWYER_RESPONSE_HOURS", 2)      # SR-08, AC-21
FREE_CANCEL_HOURS = env_int("FREE_CANCEL_HOURS", 12)             # SR-07 (OQ-12)
LATE_CANCEL_REFUND_PERCENT = env_int("LATE_CANCEL_REFUND_PERCENT", 50)
REVIEW_WINDOW_DAYS = env_int("REVIEW_WINDOW_DAYS", 30)           # BR-06
REVERIFY_DAYS = env_int("REVERIFY_DAYS", 30)                     # BR-05
ACCOUNT_DELETE_DAYS = env_int("ACCOUNT_DELETE_DAYS", 30)         # AC-30
AUDIO_RETENTION_HOURS = env_int("AUDIO_RETENTION_HOURS", 24)     # AC-36
FILE_LINK_MINUTES = env_int("FILE_LINK_MINUTES", 15)             # NFR-05
MAX_UPLOAD_MB = env_int("MAX_UPLOAD_MB", 20)                     # NFR-15
MAX_UPLOAD_PAGES = env_int("MAX_UPLOAD_PAGES", 100)
FREE_DAILY_QUESTIONS = env_int("FREE_DAILY_QUESTIONS", 20)
FREE_MONTHLY_ANALYSES = env_int("FREE_MONTHLY_ANALYSES", 1)
DISPUTE_SLA_DAYS = env_int("DISPUTE_SLA_DAYS", 3)
PRIVILEGED_ROLES = ("lawyer", "formation_admin", "moderator", "legal_qa", "admin")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
    "loggers": {"django.server": {"level": "WARNING"}},
}
