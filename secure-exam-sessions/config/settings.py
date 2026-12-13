"""
Django settings for the Secure Exam Sessions project.

Security-relevant settings are grouped and commented so they can be
discussed in a report or viva. Values marked "DEV" should be changed
before any real deployment.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# DEV: replace with a real secret from the environment in production.
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-only-insecure-key-change-me-0f9c2a7e5b1d4c8a",
)
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Project apps
    "security.apps.SecurityConfig",
    "exams.apps.ExamsConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    # Must come AFTER Authentication (needs request.user) and Messages
    # (it tells the user why they were signed out).
    "security.middleware.SessionIntegrityMiddleware",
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

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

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
STATICFILES_DIRS = [BASE_DIR / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "security:login"
LOGIN_REDIRECT_URL = "exams:home"
LOGOUT_REDIRECT_URL = "security:login"

# ---------------------------------------------------------------------------
# Session hardening
# ---------------------------------------------------------------------------
SESSION_ENGINE = "django.contrib.sessions.backends.db"  # server-side, revocable
SESSION_COOKIE_AGE = 2 * 60 * 60            # 2 hours: long enough for one exam
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True              # JavaScript cannot read the cookie
SESSION_COOKIE_SAMESITE = "Strict"          # blocks cross-site request riding
SESSION_COOKIE_SECURE = not DEBUG           # HTTPS-only cookie in production
CSRF_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"                    # exam pages cannot be framed

# ---------------------------------------------------------------------------
# Secure Exam Sessions policy (read by security/policy.py)
# ---------------------------------------------------------------------------
SECURE_EXAM = {
    # "block_new": refuse a second login while the first session is alive.
    # "terminate_old": allow the new login and kill the previous session.
    "CONCURRENT_LOGIN_POLICY": os.environ.get("SE_CONCURRENT_POLICY", "block_new"),
    # A session with no activity for this long is treated as abandoned,
    # so a student whose laptop crashed is not locked out forever.
    "IDLE_TIMEOUT_SECONDS": 15 * 60,
    # Bind each session to the browser it was created in.
    "BIND_USER_AGENT": True,
    # Also bind to the IP address. Off by default because mobile and campus
    # networks can change IP mid-session (a documented false-positive source).
    "BIND_IP_ADDRESS": False,
    # Only write last_seen to the database at most this often.
    "HEARTBEAT_WRITE_INTERVAL_SECONDS": 30,
}
