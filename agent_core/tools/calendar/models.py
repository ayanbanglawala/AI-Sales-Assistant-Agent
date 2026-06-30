from dataclasses import dataclass
from datetime import datetime


@dataclass
class CalendarEvent:
    """
    Represents a calendar event.

    start and end are stored as datetime objects instead
    of strings to make scheduling easier.
    """

    id: str

    subject: str

    start: datetime

    end: datetime

    location: str

    organizer: str

    is_all_day: bool

    join_url: str = ""