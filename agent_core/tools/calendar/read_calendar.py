from datetime import datetime, timedelta, timezone

from tools.calendar.models import CalendarEvent
from tools.calendar.meeting_links import extract_join_link_from_text
from tools.outlook.graph import GraphClient


class OutlookCalendarReader:
    """
    Reads Outlook Calendar events from Microsoft Graph.
    """

    def __init__(self):
        self.graph = GraphClient()

    @staticmethod
    def _parse_datetime(date_string: str) -> datetime:
        """
        Microsoft Graph returns datetime with 7 fractional digits.

        Python supports only 6, so trim it.
        """

        if "." in date_string:
            base, fraction = date_string.split(".")
            date_string = f"{base}.{fraction[:6]}"

        return datetime.fromisoformat(date_string)

    def get_upcoming_events(self, top=50):

        start = datetime.now(timezone.utc)

        end = start + timedelta(days=30)

        endpoint = "/me/calendarView"

        params = {
            "startDateTime": start.isoformat(),
            "endDateTime": end.isoformat(),
            "$orderby": "start/dateTime",
            "$top": top,
            "$select": (
                "id,"
                "subject,"
                "start,"
                "end,"
                "location,"
                "organizer,"
                "isAllDay,"
                "isOnlineMeeting,"
                "onlineMeeting,"
                "body"
            ),
        }

        response = self.graph.get(
            endpoint=endpoint,
            params=params,
        )

        events = []

        for event in response.get("value", []):

            start_dt = self._parse_datetime(
                event["start"]["dateTime"]
            )

            end_dt = self._parse_datetime(
                event["end"]["dateTime"]
            )

            join_url = (event.get("onlineMeeting") or {}).get("joinUrl", "")
            if not join_url:
                join_url = extract_join_link_from_text(
                    (event.get("body") or {}).get("content", "")
                )

            events.append(

                CalendarEvent(

                    id=event.get("id", ""),

                    subject=event.get("subject", ""),

                    start=start_dt,

                    end=end_dt,

                    location=event.get(
                        "location",
                        {}
                    ).get(
                        "displayName",
                        "",
                    ),

                    organizer=event.get(
                        "organizer",
                        {}
                    ).get(
                        "emailAddress",
                        {}
                    ).get(
                        "address",
                        "",
                    ),

                    is_all_day=event.get(
                        "isAllDay",
                        False,
                    ),

                    join_url=join_url,
                )

            )

        return events