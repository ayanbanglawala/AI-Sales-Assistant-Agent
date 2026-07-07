from datetime import datetime, timedelta, time

from tools.calendar.read_calendar import OutlookCalendarReader
from tools.calendar.scheduling_config import load_config


class AvailabilityFinder:
    """
    Handles calendar availability calculations.

    Working hours, working days and holidays are read live from the salesperson's
    scheduling configuration (``tools.calendar.scheduling_config.load_config``) so
    that changes made in the dashboard Settings page take effect immediately.
    """

    # Fallback constants (used only if config load fails); the real values come
    # from load_config().
    WORK_START = time(9, 0)
    WORK_END = time(18, 0)

    def __init__(self):
        self.calendar = OutlookCalendarReader()

    # ------------------------------------------------------------------ config
    def _config(self):
        return load_config()

    def is_working_day(self, day, cfg=None) -> bool:
        """True if ``day`` (a date) is a configured working weekday and not a holiday."""
        cfg = cfg or self._config()
        if day.weekday() not in cfg["working_days"]:
            return False
        if day in cfg["holidays"]:
            return False
        return True

    def _round_up(self, dt: datetime, minutes: int) -> datetime:
        """Round ``dt`` up to the next ``minutes`` boundary (drop seconds)."""
        if minutes <= 0:
            return dt.replace(second=0, microsecond=0)
        dt = dt.replace(second=0, microsecond=0)
        remainder = (dt.minute % minutes)
        if remainder:
            dt = dt + timedelta(minutes=(minutes - remainder))
        return dt

    # ------------------------------------------------------------------ events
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

    def get_free_slots(self, date: str, cfg=None):
        """
        Returns all free slots for a given day, honouring working hours, working
        days / holidays, and — for today — the current time plus minimum notice.

        Args:
            date (str): YYYY-MM-DD

        Returns:
            list[(datetime, datetime)]
        """

        cfg = cfg or self._config()
        day = datetime.strptime(date, "%Y-%m-%d").date()

        # No availability on non-working days / holidays.
        if not self.is_working_day(day, cfg):
            return []

        events = sorted(
            self.get_events(date),
            key=lambda x: x.start,
        )

        current = datetime.combine(day, cfg["work_start"])
        end_of_day = datetime.combine(day, cfg["work_end"])

        # For today, never offer a slot in the past: start no earlier than
        # now + minimum notice, rounded up to the slot granularity.
        now = datetime.now()
        if day == now.date():
            earliest = self._round_up(
                now + timedelta(minutes=cfg["min_notice_minutes"]),
                cfg["slot_granularity_minutes"],
            )
            if earliest > current:
                current = earliest

        # Whole day already gone (or outside working hours).
        if current >= end_of_day:
            return []

        free_slots = []

        for event in events:

            if current < event.start:
                free_slots.append((current, min(event.start, end_of_day)))

            if event.end > current:
                current = event.end

            if current >= end_of_day:
                break

        if current < end_of_day:
            free_slots.append((current, end_of_day))

        # Drop any zero/negative-length slots produced by clamping.
        return [(s, e) for (s, e) in free_slots if e > s]

    def is_slot_available(
        self,
        date: str,
        start_time: str,
        duration: int = 30,
        cfg=None,
    ):
        """
        Check whether requested slot is available AND valid (working day, within
        working hours, and not in the past).

        Args:
            date: YYYY-MM-DD
            start_time: HH:MM
            duration: minutes

        Returns:
            bool
        """

        cfg = cfg or self._config()

        start = datetime.strptime(
            f"{date} {start_time}",
            "%Y-%m-%d %H:%M",
        )
        end = start + timedelta(minutes=duration)

        # Must be a working day.
        if not self.is_working_day(start.date(), cfg):
            return False

        # Must sit within configured working hours.
        work_start = datetime.combine(start.date(), cfg["work_start"])
        work_end = datetime.combine(start.date(), cfg["work_end"])
        if start < work_start or end > work_end:
            return False

        # Must respect minimum notice (kills past / too-soon requests).
        earliest = datetime.now() + timedelta(minutes=cfg["min_notice_minutes"])
        if start < earliest:
            return False

        # Must not clash with an existing event.
        for event in self.get_events(date):
            if start < event.end and end > event.start:
                return False

        return True

    def find_next_available_slots(
        self,
        start_date: str,
        duration: int = 30,
        count: int = 3,
        max_days: int = 14,
    ):
        """
        Walk forward from ``start_date`` collecting up to ``count`` valid future
        slots, skipping non-working days / holidays and past times. Slots are
        spread across days (at most a couple per day) so the customer gets a
        genuine choice rather than three back-to-back 30-minute windows.

        Args:
            start_date: YYYY-MM-DD to begin searching from
            duration: minutes
            count: how many candidate slots to return
            max_days: how many days ahead to search

        Returns:
            list[(datetime, datetime)]
        """

        cfg = self._config()
        required = timedelta(minutes=duration)
        results = []

        try:
            base = datetime.strptime(start_date, "%Y-%m-%d").date()
        except (ValueError, TypeError):
            base = datetime.now().date()

        # Never search a date in the past.
        today = datetime.now().date()
        if base < today:
            base = today

        for offset in range(max_days):
            day = base + timedelta(days=offset)
            if not self.is_working_day(day, cfg):
                continue

            free = self.get_free_slots(day.isoformat(), cfg)
            per_day = 0
            for slot_start, slot_end in free:
                if slot_end - slot_start < required:
                    continue
                results.append((slot_start, slot_start + required))
                per_day += 1
                if per_day >= 2 or len(results) >= count:
                    break
            if len(results) >= count:
                break

        return results[:count]

    def find_next_available_slot(
        self,
        date: str,
        duration: int = 30,
    ):
        """
        Returns first available slot that can fit the duration (searches forward
        across days). Kept for the standalone agent path.

        Returns:
            (datetime, datetime) | None
        """

        slots = self.find_next_available_slots(date, duration=duration, count=1)
        return slots[0] if slots else None
