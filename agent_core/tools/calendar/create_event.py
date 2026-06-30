from datetime import datetime

from tools.outlook.graph import GraphClient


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

        payload = {
            "subject": subject,
            "body": {
                "contentType": "Text",
                "content": body,
            },
            "start": {
                "dateTime": start.strftime("%Y-%m-%dT%H:%M:%S"),
                "timeZone": "Asia/Kolkata",
            },
            "end": {
                "dateTime": end.strftime("%Y-%m-%dT%H:%M:%S"),
                "timeZone": "Asia/Kolkata",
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

        # Auto-generate a real Microsoft Teams meeting and attach its join
        # link to the event. Because the sender is included in `attendees`,
        # Microsoft Graph emails them the calendar invite (with the Teams
        # link baked in) and adds the event straight to their own calendar.
        if online_meeting:
            payload["isOnlineMeeting"] = True
            payload["onlineMeetingProvider"] = "teamsForBusiness"

        response = self.graph.post(
            endpoint=endpoint,
            body=payload,
        )

        return response

    @staticmethod
    def get_join_url(event_response: dict) -> str:
        """Extracts the Teams join link from a created/fetched event, if any."""
        online_meeting = (event_response or {}).get("onlineMeeting") or {}
        return online_meeting.get("joinUrl", "")