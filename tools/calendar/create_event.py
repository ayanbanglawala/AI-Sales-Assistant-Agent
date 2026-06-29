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

        response = self.graph.post(
            endpoint=endpoint,
            body=payload,
        )

        return response