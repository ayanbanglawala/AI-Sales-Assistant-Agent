"""
Django settings for the Nxvora AI Sales Assistant control panel.
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Load the SAME .env used by the agent core (single source of truth)
load_dotenv(BASE_DIR / ".env")

# Make the original, untouched agent code importable as "agent_core.*"
AGENT_CORE_DIR = BASE_DIR / "agent_core"
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
if str(AGENT_CORE_DIR) not in sys.path:
    sys.path.insert(0, str(AGENT_CORE_DIR))

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-secret-change-in-production-nxvora")

DEBUG = os.getenv("DJANGO_DEBUG", "True") == "True"

ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    "core",
    "accounts",
    "dashboard",
    "inbox",
    "calendarapp",
    "knowledge",
    "activity",
    "customers",
    "drafts",
    "analytics",
    "quotations",
    "workspace",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "accounts.middleware.MicrosoftLoginRequiredMiddleware",
    "accounts.middleware.AgentTimezoneMiddleware",
]

ROOT_URLCONF = "webui.urls"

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
                "core.context_processors.nxvora_context",
            ],
        },
    },
]

WSGI_APPLICATION = "webui.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Nxvora / Microsoft / Agent specific settings
# ---------------------------------------------------------------------------

COMPANY_NAME = "Nxvora"
PRODUCT_NAME = "AI Sales Assistant"

# Microsoft OAuth (Public Client, NO client secret — see README for Azure setup)
AZURE_CLIENT_ID = os.getenv("AZURE_CLIENT_ID")
AZURE_TENANT_ID = os.getenv("AZURE_TENANT_ID", "common")
MS_REDIRECT_PATH = "/accounts/microsoft/callback/"

# How often (seconds) the background agent checks the inbox.
# This is intentionally controlled in code only (not exposed in the UI),
# per product requirement. Change this value to tune the polling speed.
AGENT_CHECK_INTERVAL_SECONDS = 60
# Minutes before a meeting starts that a reminder notification should fire.
MEETING_REMINDER_MINUTES = 15

# AI reply confidence threshold (0.0–1.0).
# Replies with confidence >= this value are auto-sent immediately.
# Replies below this are saved as drafts for human approval.
AUTO_SEND_CONFIDENCE_THRESHOLD = 0.9

LOGIN_URL = "/accounts/login/"
