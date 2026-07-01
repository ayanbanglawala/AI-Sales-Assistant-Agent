"""
meeting_links.py
=================
The fallback join link (a real Google Meet link, see google_meet.py) gets
embedded directly into the Outlook event body as plain text so it's visible
from inside Outlook itself. This module just marks where it lives in the
body and re-extracts it from there later (e.g. while syncing the calendar).
"""

import re

JOIN_LINK_MARKER = "Join video meeting:"
URL_RE = re.compile(r"https?://\S+")


def extract_join_link_from_text(text: str) -> str:
    """Pulls the fallback join link back out of an event body, if present."""
    if not text:
        return ""

    idx = text.find(JOIN_LINK_MARKER)
    if idx != -1:
        after = text[idx + len(JOIN_LINK_MARKER):]
        match = URL_RE.search(after)
        if match:
            return match.group(0).rstrip(".,)>\"'").strip()

    match = URL_RE.search(text)
    return match.group(0).rstrip(".,)>\"'").strip() if match else ""
