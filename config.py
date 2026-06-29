import os
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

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
]

# ===========================
# Storage
# ===========================

TOKEN_CACHE_FILE = "storage/ms_token_cache.bin"

# ===========================
# Logging
# ===========================

LOG_FILE = "logs/agent.log"

# ===========================
# Google Calendar Configuration
# ===========================

GOOGLE_CREDENTIALS_FILE = "credentials/credentials.json"

GOOGLE_TOKEN_FILE = "storage/google_token.json"

GOOGLE_CALENDAR_SCOPES = [
    "https://www.googleapis.com/auth/calendar"
]