"""
google_meet.py
================
Generates real, working Google Meet links via the Google Calendar API.

Unlike a Jitsi-style room name, you can't fabricate a meet.google.com code
and have it work — Google only issues a joinable link when it's actually
minted through a real Calendar event on a real Google account. The good
news: unlike Teams, that account can be any free personal Gmail account —
no Microsoft 365 license required.

This module quietly creates a small "link holder" event on the connected
Google account's OWN calendar purely to obtain a valid Meet link, then that
link gets embedded into the real Outlook event your customer actually sees.
No one is invited to the Google-side event and no one is notified about it.

----------------------------------------------------------------------------
ONE-TIME SETUP (see README.md for the full walkthrough):

1. Create a free Google Cloud project and enable the "Google Calendar API".
2. Create an OAuth Client ID of type "Desktop app" and download it as:
       agent_core/credentials/credentials.json
3. From a terminal, run once:
       cd agent_core
       python setup_google_meet.py
   This opens a browser, you sign in with any Gmail account, and it saves a
   refresh token to agent_core/storage/google_token.json. From then on,
   Meet links are generated silently — no further sign-in needed.
----------------------------------------------------------------------------
"""

import uuid
from datetime import datetime
from pathlib import Path

import config


class GoogleMeetNotConfigured(Exception):
    """Raised when the one-time Google Meet setup hasn't been completed yet."""


def _token_path() -> Path:
    return Path(config.GOOGLE_TOKEN_FILE)


def _load_credentials():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request

    token_path = _token_path()

    if not token_path.exists():
        raise GoogleMeetNotConfigured(
            "Google Meet isn't connected yet. From a terminal, run "
            "'cd agent_core && python setup_google_meet.py' once to "
            "authorize a free Google account, then try again."
        )

    creds = Credentials.from_authorized_user_file(str(token_path), config.GOOGLE_CALENDAR_SCOPES)

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json())

    if not creds or not creds.valid:
        raise GoogleMeetNotConfigured(
            "Google Meet authorization has expired. From a terminal, run "
            "'cd agent_core && python setup_google_meet.py' again."
        )

    return creds


def generate_meet_link(subject: str, start: datetime, end: datetime) -> str:
    """Returns a real, joinable https://meet.google.com/... link."""
    from googleapiclient.discovery import build

    from tools.calendar.scheduling_config import agent_tzname

    creds = _load_credentials()
    service = build("calendar", "v3", credentials=creds, cache_discovery=False)

    tz = agent_tzname()
    event_body = {
        "summary": f"[Meet link] {subject}",
        "start": {"dateTime": start.isoformat(), "timeZone": tz},
        "end": {"dateTime": end.isoformat(), "timeZone": tz},
        "conferenceData": {
            "createRequest": {
                "requestId": uuid.uuid4().hex,
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        },
    }

    created = (
        service.events()
        .insert(
            calendarId="primary",
            body=event_body,
            conferenceDataVersion=1,
            sendUpdates="none",
        )
        .execute()
    )

    for entry in (created.get("conferenceData", {}) or {}).get("entryPoints", []):
        if entry.get("entryPointType") == "video" and entry.get("uri"):
            return entry["uri"]

    return created.get("hangoutLink", "")
