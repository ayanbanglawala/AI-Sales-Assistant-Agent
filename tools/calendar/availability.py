from datetime import datetime, timedelta, time

from tools.calendar.read_calendar import OutlookCalendarReader


class AvailabilityFinder:
    """
    Handles calendar availability calculations.
    """

    WORK_START = time(9, 0)
    WORK_END = time(18, 0)

    def __init__(self):
        self.calendar = OutlookCalendarReader()

    def get_events(self, date: str):
        """
        Returns all events for a given date.

        Args:
            date (str): YYYY-MM-DD

        Returns:
            list[CalendarEvent]
        """

        events = self.calendar.get_upcoming_events()

        return [
            event
            for event in events
            if event.start.date().isoformat() == date
        ]

    def get_free_slots(self, date: str):
        """
        Returns all free slots for a given day.

        Args:
            date (str): YYYY-MM-DD

        Returns:
            list[(datetime, datetime)]
        """

        events = sorted(
            self.get_events(date),
            key=lambda x: x.start,
        )

        day = datetime.strptime(date, "%Y-%m-%d").date()

        current = datetime.combine(day, self.WORK_START)

        end_of_day = datetime.combine(day, self.WORK_END)

        free_slots = []

        for event in events:

            if current < event.start:
                free_slots.append((current, event.start))

            if event.end > current:
                current = event.end

        if current < end_of_day:
            free_slots.append((current, end_of_day))

        return free_slots

    def is_slot_available(
        self,
        date: str,
        start_time: str,
        duration: int = 30,
    ):
        """
        Check whether requested slot is available.

        Args:
            date: YYYY-MM-DD
            start_time: HH:MM
            duration: minutes

        Returns:
            bool
        """

        start = datetime.strptime(
            f"{date} {start_time}",
            "%Y-%m-%d %H:%M",
        )

        end = start + timedelta(minutes=duration)

        events = self.get_events(date)

        for event in events:

            if start < event.end and end > event.start:
                return False

        return True

    def find_next_available_slot(
        self,
        date: str,
        duration: int = 30,
    ):
        """
        Returns first available slot that can fit the duration.

        Args:
            date: YYYY-MM-DD
            duration: minutes

        Returns:
            (datetime, datetime) | None
        """

        free_slots = self.get_free_slots(date)

        required = timedelta(minutes=duration)

        for start, end in free_slots:

            if end - start >= required:
                return (
                    start,
                    start + required,
                )

        return None