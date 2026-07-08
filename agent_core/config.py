import os
from pathlib import Path
from dotenv import load_dotenv

# This file lives inside agent_core/ — anchor all relative paths here so the
# agent behaves identically whether run via main.py (terminal) or imported
# by the Django web UI (different working directory).
BASE_DIR = Path(__file__).resolve().parent

# Load environment variables from the project-root .env (one .env for everything)
load_dotenv(BASE_DIR.parent / ".env")
load_dotenv(BASE_DIR / ".env")

# ===========================
# Mistral Configuration
# ===========================

MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")

# ===========================
# Microsoft Outlook Configuration
# ===========================

AZURE_CLIENT_ID = os.getenv("AZURE_CLIENT_ID")

# Use "common" so any Microsoft account can authenticate
AZURE_TENANT_ID = os.getenv("AZURE_TENANT_ID", "common")

MICROSOFT_AUTHORITY = (
    f"https://login.microsoftonline.com/{AZURE_TENANT_ID}"
)

MICROSOFT_GRAPH_ENDPOINT = "https://graph.microsoft.com/v1.0"

# OAuth scopes requested from Microsoft Graph
GRAPH_SCOPES = [
    "User.Read",
    "Mail.Read",
    "Mail.Send",
    "Mail.ReadWrite",
    "Calendars.Read",
    "Calendars.ReadWrite",
    "MailboxSettings.Read",
]

# ===========================
# Storage
# ===========================

TOKEN_CACHE_FILE = str(BASE_DIR / "storage" / "ms_token_cache.bin")

# ===========================
# Logging
# ===========================

LOG_FILE = str(BASE_DIR / "logs" / "agent.log")

# ===========================
# Google Calendar Configuration
# ===========================

GOOGLE_CREDENTIALS_FILE = str(BASE_DIR / "credentials" / "credentials.json")

GOOGLE_TOKEN_FILE = str(BASE_DIR / "storage" / "google_token.json")

GOOGLE_CALENDAR_SCOPES = [
    "https://www.googleapis.com/auth/calendar.events"
]