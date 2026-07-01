"""
setup_google_meet.py
=====================
Run this ONCE, from a terminal on a machine with a web browser, to connect
a free Google account for generating Google Meet links:

    cd agent_core
    python setup_google_meet.py

It will:
  1. Read agent_core/credentials/credentials.json (your OAuth Client ID,
     downloaded from Google Cloud Console — see README.md for how to get it).
  2. Open your browser so you can sign in with any Gmail account and grant
     calendar access.
  3. Save the resulting token to agent_core/storage/google_token.json.

After this, the web app generates Google Meet links silently — you never
have to run this again unless you revoke access or delete the token file.
"""

import sys
from pathlib import Path

import config


def main():
    creds_path = Path(config.GOOGLE_CREDENTIALS_FILE)

    if not creds_path.exists():
        print("=" * 70)
        print("Missing credentials.json")
        print("=" * 70)
        print(f"Expected to find it at:\n  {creds_path}\n")
        print("Steps to get one (free):")
        print("  1. https://console.cloud.google.com/ → create a project")
        print("  2. APIs & Services → Library → enable 'Google Calendar API'")
        print("  3. APIs & Services → Credentials → Create Credentials")
        print("     → OAuth client ID → Application type: Desktop app")
        print("  4. Download the JSON and save it exactly at the path above.")
        sys.exit(1)

    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(
        str(creds_path), config.GOOGLE_CALENDAR_SCOPES
    )

    print("Opening your browser to sign in with Google…")
    creds = flow.run_local_server(port=0)

    token_path = Path(config.GOOGLE_TOKEN_FILE)
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(creds.to_json())

    print("\n✅  Google Meet is connected.")
    print(f"Token saved to: {token_path}")
    print("You can close this window — the web app will use it automatically.")


if __name__ == "__main__":
    main()
