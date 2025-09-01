import os
import datetime as dt
from pathlib import Path

import environ
from django.core.exceptions import ImproperlyConfigured


BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, True),
)
environ.Env.read_env(env_file=os.path.join(BASE_DIR, ".env"))


SECRET_KEY = env("SECRET_KEY", default="dev-secret-key")
DEBUG = env.bool("DEBUG", default=True)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["*"])


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "outlook_integration",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "outlook_integration.middleware.ApiKeyMiddleware",
]

ROOT_URLCONF = "core.urls"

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

WSGI_APPLICATION = "core.wsgi.application"


# Database
DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default="postgres://mailuser:mailpass@db:5432/maildb",
    )
}


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True


STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Celery
CELERY_BROKER_URL = env("REDIS_URL", default="redis://redis:6379/0")
CELERY_RESULT_BACKEND = env("REDIS_URL", default="redis://redis:6379/0")
CELERY_TASK_ALWAYS_EAGER = False


# Outlook / Graph settings
MS_CLIENT_ID = env("MS_CLIENT_ID", default="")
MS_CLIENT_SECRET = env("MS_CLIENT_SECRET", default="")
MS_TENANT = env("MS_TENANT", default="consumers")
MS_REDIRECT_URI = env("MS_REDIRECT_URI", default="http://localhost:8000/api/oauth/callback")
MS_SCOPES = env.list(
    "MS_SCOPES",
    default=["openid", "profile", "offline_access", "User.Read", "Mail.Read"],
)

FERNET_KEY = env("FERNET_KEY", default="")
API_KEY = env("API_KEY", default="")
SYNC_LOOKBACK_DAYS = env.int("SYNC_LOOKBACK_DAYS", default=90)
ATTACHMENT_MAX_BYTES = env.int("ATTACHMENT_MAX_BYTES", default=20 * 1024 * 1024)
EMAIL_RETENTION_DAYS = env.int("EMAIL_RETENTION_DAYS", default=365)
POLL_INTERVAL_SECONDS = env.int("POLL_INTERVAL_SECONDS", default=10)
SYNC_SINCE_SLACK_SECONDS = env.int("SYNC_SINCE_SLACK_SECONDS", default=30)

# Fail fast on unsafe production settings
if not DEBUG:
    if not ALLOWED_HOSTS or ALLOWED_HOSTS == ["*"]:
        raise ImproperlyConfigured("ALLOWED_HOSTS must be set in production")
    if not API_KEY:
        raise ImproperlyConfigured("API_KEY must be set in production")


# Logging (basic JSON-like formatter)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "%(levelname)s %(asctime)s %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "simple",
        },
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}

# Celery beat schedule (timedelta for readability)
CELERY_BEAT_SCHEDULE = {
    "sync_mailbox_every_poll": {
        "task": "outlook_integration.tasks.sync.sync_mailbox_periodic",
        "schedule": dt.timedelta(seconds=POLL_INTERVAL_SECONDS),
    },
    "retention_daily_cleanup": {
        "task": "outlook_integration.tasks.sync.retention_cleanup_periodic",
        "schedule": dt.timedelta(days=1),
    },
}
