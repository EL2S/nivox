
"""
Django settings for NIVOX project.

Generated with Django 5.0.6.
"""

from pathlib import Path
import os


# ============================================================
# PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent


# ============================================================
# ENVIRONMENT
# ============================================================

ENVIRONMENT = os.getenv("DJANGO_ENV", "development").lower()

if ENVIRONMENT not in ("development", "production", "testing"):
    raise ValueError(f"Invalid DJANGO_ENV: {ENVIRONMENT}")


# ============================================================
# SECURITY
# ============================================================

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")

if not SECRET_KEY:
    if ENVIRONMENT == "production":
        raise RuntimeError("DJANGO_SECRET_KEY must be configured in production.")

    SECRET_KEY = "django-insecure-nivox-development-only-change-me"

DEBUG = os.getenv(
    "DJANGO_DEBUG",
    "1" if ENVIRONMENT == "development" else "0"
) == "1"

_raw_hosts = os.getenv("DJANGO_ALLOWED_HOSTS", "")

ALLOWED_HOSTS = [
    host.strip()
    for host in _raw_hosts.split(",")
    if host.strip()
]

if not ALLOWED_HOSTS:
    if ENVIRONMENT == "production":
        raise RuntimeError("DJANGO_ALLOWED_HOSTS must be configured in production.")

    ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]


# ============================================================
# APPLICATIONS
# ============================================================

INSTALLED_APPS = [
    # Django
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # NIVOX Apps
    "apps.core",
    "apps.pages",
    "apps.services",
    "apps.portfolio",
    "apps.actualites",
    "apps.equipe",
    "apps.contacts",
    "apps.newsletter",
    "apps.network",
]


# ============================================================
# MIDDLEWARE
# ============================================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# ============================================================
# URLS AND APPLICATION ENTRY POINTS
# ============================================================

ROOT_URLCONF = "config.urls"

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


# ============================================================
# TEMPLATES
# ============================================================

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.public_context.site_settings",
            ],
        },
    },
]


# ============================================================
# DATABASE - MYSQL
# ============================================================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.getenv("DB_NAME", "nivox_db"),
        "USER": os.getenv("DB_USER", "root"),
        "PASSWORD": os.getenv("DB_PASSWORD", ""),
        "HOST": os.getenv("DB_HOST", "127.0.0.1"),
        "PORT": os.getenv("DB_PORT", "3306"),
        "CONN_MAX_AGE": int(os.getenv("DB_CONN_MAX_AGE", "60")),
        "OPTIONS": {
            "charset": "utf8mb4",
        },
    }
}

_db_test_name = os.getenv("DB_TEST_NAME")

if _db_test_name:
    DATABASES["default"]["TEST"] = {
        "NAME": _db_test_name,
    }

if ENVIRONMENT == "production":
    missing_db = [
        key
        for key in ("DB_NAME", "DB_USER", "DB_PASSWORD", "DB_HOST")
        if not os.getenv(key)
    ]

    if missing_db:
        raise RuntimeError(
            "Missing required database settings: "
            + ", ".join(missing_db)
        )


# ============================================================
# PASSWORD VALIDATION
# ============================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# ============================================================
# INTERNATIONALIZATION
# ============================================================

LANGUAGE_CODE = "fr"

TIME_ZONE = "Indian/Comoro"

USE_I18N = True
USE_TZ = True


# ============================================================
# STATIC FILES
# ============================================================

STATIC_URL = "/static/"

STATICFILES_DIRS = [
    BASE_DIR / "static",
]

STATIC_ROOT = BASE_DIR / "staticfiles"

# Use content-hashed URLs in production so browsers and CDNs can cache assets
# safely across deployments.  WhiteNoise is optional and is not configured here.
if ENVIRONMENT == "production":
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage",
        },
    }


# ============================================================
# MEDIA FILES
# ============================================================

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"


# ============================================================
# CSRF
# ============================================================

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "DJANGO_CSRF_TRUSTED_ORIGINS", ""
    ).split(",")
    if origin.strip()
]


# ============================================================
# CONTACT EMAIL DELIVERY
# ============================================================

EMAIL_BACKEND = os.getenv(
    "DJANGO_EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend"
    if ENVIRONMENT == "development"
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "1") == "1"
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "10"))
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "")
NEWSLETTER_FROM_EMAIL = os.getenv("NEWSLETTER_FROM_EMAIL", DEFAULT_FROM_EMAIL)
NEWSLETTER_REPLY_TO = os.getenv("NEWSLETTER_REPLY_TO", EMAIL_HOST_USER or DEFAULT_FROM_EMAIL)
CONTACT_RECIPIENT_EMAIL = os.getenv("CONTACT_RECIPIENT_EMAIL", "")
PUBLIC_SITE_URL = os.getenv("PUBLIC_SITE_URL", "https://nivoxsarl.pythonanywhere.com").rstrip("/")


# ============================================================
# PRODUCTION SECURITY
# ============================================================

SECURE_SETTINGS_ENABLED = (
    ENVIRONMENT == "production"
    or os.getenv("DJANGO_SECURE", "0") == "1"
)

SESSION_COOKIE_SECURE = SECURE_SETTINGS_ENABLED
CSRF_COOKIE_SECURE = SECURE_SETTINGS_ENABLED
SECURE_SSL_REDIRECT = SECURE_SETTINGS_ENABLED

SECURE_HSTS_SECONDS = int(
    os.getenv(
        "DJANGO_SECURE_HSTS_SECONDS",
        "31536000" if SECURE_SETTINGS_ENABLED else "0"
    )
)

# Subdomain HSTS and browser preload can affect every host below the domain.
# Enable them only after confirming the domain-wide HTTPS policy.
SECURE_HSTS_INCLUDE_SUBDOMAINS = (
    SECURE_SETTINGS_ENABLED
    and os.getenv("DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", "0") == "1"
)
SECURE_HSTS_PRELOAD = (
    SECURE_SETTINGS_ENABLED
    and os.getenv("DJANGO_SECURE_HSTS_PRELOAD", "0") == "1"
)

SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CONTENT_TYPE_NOSNIFF = True

X_FRAME_OPTIONS = "DENY"

SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

if os.getenv("DJANGO_SECURE_PROXY_SSL_HEADER", "0") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")


# ============================================================
# CACHE
# ============================================================

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "nivox-cache",
    }
}


# ============================================================
# LOGGING
# ============================================================

LOG_LEVEL = os.getenv("DJANGO_LOG_LEVEL", "INFO")
SQL_LOG_LEVEL = os.getenv("DJANGO_SQL_LOG_LEVEL", "WARNING")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,

    "formatters": {
        "default": {
            "format": "[{asctime}] {levelname} {name} {message}",
            "style": "{",
        },
        "verbose": {
            "format": "[{asctime}] {levelname} {name} "
                      "{module}:{lineno} {message}",
            "style": "{",
        },
    },

    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "default",
        },
    },

    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": LOG_LEVEL,
        },
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
        "django.security": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
        "django.db.backends": {
            "handlers": ["console"],
            "level": SQL_LOG_LEVEL,
            "propagate": False,
        },
    },
}

LOG_FILE = os.getenv("DJANGO_LOG_FILE")

if LOG_FILE:
    LOGGING["handlers"]["file"] = {
        "class": "logging.handlers.RotatingFileHandler",
        "formatter": "verbose",
        "filename": LOG_FILE,
        "maxBytes": 5 * 1024 * 1024,
        "backupCount": 3,
    }

    LOGGING["loggers"]["django"]["handlers"].append("file")


# ============================================================
# DEFAULT PRIMARY KEY
# ============================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
