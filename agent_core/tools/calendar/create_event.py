from datetime import datetime

from tools.outlook.graph import GraphClient
from tools.calendar.meeting_links import JOIN_LINK_MARKER
from tools.calendar.google_meet import generate_meet_link, GoogleMeetNotConfigured
from tools.calendar.scheduling_config import agent_tzname


class OutlookCalendarCreator:
    """
    Creates Outlook Calendar events using Microsoft Graph.
    """

    def __init__(self):
        self.graph = GraphClient()

    def create_event(
        self,
        subject: str,
        start: datetime,
        end: datetime,
        attendees: list[str] | None = None,
        location: str = "",
        body: str = "",
        online_meeting: bool = True,
    ):

        if attendees is None:
            attendees = []

        endpoint = "/me/events"

        tz = agent_tzname()
        payload = {
            "subject": subject,
            "body": {
                "contentType": "Text",
                "content": body,
            },
            "start": {
                "dateTime": start.strftime("%Y-%m-%dT%H:%M:%S"),
                "timeZone": tz,
            },
            "end": {
                "dateTime": end.strftime("%Y-%m-%dT%H:%M:%S"),
                "timeZone": tz,
            },
            "location": {
                "displayName": location,
            },
            "attendees": [
                {
                    "emailAddress": {
                        "address": email,
                    },
                    "type": "required",
                }
                for email in attendees
            ],
        }

        # Ask Microsoft to auto-generate a real Teams meeting. This only
        # actually works on licensed work/school (Microsoft 365) accounts —
        # personal @outlook.com / @hotmail.com / @live.com accounts silently
        # ignore these fields, so we detect that below and fall back to a
        # free Google Meet link instead. Because the sender is included in
        # `attendees`, Microsoft Graph emails them the calendar invite and
        # adds the event straight to their own calendar either way.
        if online_meeting:
            payload["isOnlineMeeting"] = True
            payload["onlineMeetingProvider"] = "teamsForBusiness"

        response = self.graph.post(
            endpoint=endpoint,
            body=payload,
        )

        if online_meeting and not self.get_join_url(response):
            event_id = response.get("id")
            fallback_url = ""
            note = ""

            try:
                fallback_url = generate_meet_link(subject=subject, start=start, end=end)
            except GoogleMeetNotConfigured as e:
                note = str(e)
            except Exception as e:
                note = f"Video link could not be generated automatically ({e})."

            if event_id and fallback_url:
                new_body = (f"{body}\n\n" if body else "") + f"{JOIN_LINK_MARKER}\n{fallback_url}"
                patch_body = {
                    "body": {"contentType": "Text", "content": new_body},
                    # Put the link in Location too — Outlook shows Location
                    # prominently at the top of the event and most clients
                    # auto-linkify it, which is as close as we can get to a
                    # native "Join" button for a non-Microsoft provider.
                    "location": {"displayName": fallback_url},
                }
                try:
                    self.graph.patch(f"/me/events/{event_id}", patch_body)
                except Exception:
                    pass  # event still exists even if the body update fails

                response["_fallback_join_url"] = fallback_url

            elif event_id and note:
                new_body = (f"{body}\n\n" if body else "") + note
                try:
                    self.graph.patch(
                        f"/me/events/{event_id}",
                        {"body": {"contentType": "Text", "content": new_body}},
                    )
                except Exception:
                    pass

        return response

    @staticmethod
    def get_join_url(event_response: dict) -> str:
        """Real Teams link if Microsoft provisioned one, otherwise the Google Meet fallback."""
        event_response = event_response or {}
        online_meeting = event_response.get("onlineMeeting") or {}
        if online_meeting.get("joinUrl"):
            return online_meeting["joinUrl"]
        return event_response.get("_fallback_join_url", "")