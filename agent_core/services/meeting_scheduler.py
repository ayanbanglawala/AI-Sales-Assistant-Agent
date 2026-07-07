from datetime import datetime, timedelta
import re

from tools.calendar.availability import AvailabilityFinder
from tools.calendar.create_event import OutlookCalendarCreator
from tools.calendar.scheduling_config import load_config
from tools.email.extractor import MeetingExtractor
from tools.email.models import Email

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _build_attendee_list(extracted_attendees, sender_email):
    """
    The AI extractor pulls out attendee *names* from the email body (e.g.
    "Ayan, Muzir"), which are not valid email addresses on their own, so we
    never want to pass raw names to Microsoft Graph. We always include the
    original sender's email — that's who asked for the meeting, so that's
    who must receive the calendar invite (with the join link) and have it
    land on their own calendar.
    """
    attendees = []
    for item in extracted_attendees or []:
        if isinstance(item, str) and EMAIL_RE.match(item.strip()):
            attendees.append(item.strip())

    if sender_email and sender_email not in attendees:
        attendees.append(sender_email)

    return attendees


class MeetingScheduler:
    """
    Intelligent Meeting Scheduler.

    Workflow

    Email
        ↓
    Extract Meeting Details
        ↓
    Check Requested Slot
        ↓
    Available?
        ↓
      YES --------→ Book Requested Slot

      NO
        ↓
    Find Next Available Slot
        ↓
    Book Alternative Slot
    """

    def __init__(self):

        self.extractor = MeetingExtractor()

        self.availability = AvailabilityFinder()

        self.calendar = OutlookCalendarCreator()

    def schedule(self, email: Email):

        details = self.extractor.extract(email)

        if not details.meeting_date:

            return {
                "success": False,
                "message": "No meeting date found."
            }

        duration = details.duration_minutes or 30

        # ----------------------------------------------------
        # Requested Time Exists
        # ----------------------------------------------------

        if details.meeting_time:

            try:
                requested_start = datetime.strptime(
                    f"{details.meeting_date} {details.meeting_time}",
                    "%Y-%m-%d %H:%M"
                )
            except ValueError:
                requested_start = None

            # -------------------------------------------------------
            # PAST TIME CHECK: if the requested slot is in the past,
            # don't book anything — return a special signal so the
            # agent can send a polite "that time has already passed"
            # reply instead of creating a ghost calendar event.
            # -------------------------------------------------------
            if requested_start and requested_start < datetime.now():
                return {
                    "success": False,
                    "past_time": True,
                    "requested_start": requested_start,
                    "details": details,
                    "message": (
                        f"The requested meeting time "
                        f"({requested_start.strftime('%d %B %Y at %I:%M %p')}) "
                        f"has already passed."
                    ),
                }

            available = self.availability.is_slot_available(
                date=details.meeting_date,
                start_time=details.meeting_time,
                duration=duration,
            )

            if available and requested_start:

                start = requested_start
                end = start + timedelta(minutes=duration)

                event = self.calendar.create_event(
                    subject=email.subject,
                    start=start,
                    end=end,
                    attendees=_build_attendee_list(details.attendees, email.sender),
                    body=email.body_preview,
                    location="Online Meeting",
                )

                return {
                    "success": True,
                    "requested_slot": True,
                    "meeting_start": start,
                    "meeting_end": end,
                    "details": details,
                    "event": event,
                    "join_url": self.calendar.get_join_url(event),
                }

        # ----------------------------------------------------
        # Requested slot busy
        # OR
        # Time not provided
        # ----------------------------------------------------

        slot = self.availability.find_next_available_slot(
            date=details.meeting_date,
            duration=duration,
        )

        if slot is None:

            return {
                "success": False,
                "message": "No free slot available."
            }

        start, end = slot

        event = self.calendar.create_event(
            subject=email.subject,
            start=start,
            end=end,
            attendees=_build_attendee_list(details.attendees, email.sender),
            body=email.body_preview,
            location="Online Meeting",
        )

        return {
            "success": True,
            "requested_slot": False,
            "meeting_start": start,
            "meeting_end": end,
            "details": details,
            "event": event,
            "join_url": self.calendar.get_join_url(event),
        }

    # ==================================================================
    # Multi-turn negotiation helpers (used by the Django pipeline).
    #
    # Unlike schedule() above — which auto-books the next free slot — these
    # let the caller PROPOSE candidate slots and wait for the customer to
    # choose one, so the agent never silently books a time the customer
    # didn't pick.
    # ==================================================================

    def evaluate(self, email: Email):
        """Decide what to do with a meeting request WITHOUT booking anything.

        Returns a dict:
          {"status": "book",   "start": datetime, "duration": int, "details": ...}
              → the customer asked for a specific, valid, free time; book it.
          {"status": "propose","reason": <key>, "slots": [(s,e),...],
           "duration": int, "details": ...}
              → we could not honour the exact request (no time given, in the
                past, busy, holiday/non-working day, or outside working hours);
                offer these alternative slots instead.
          {"status": "none", "message": ...}
              → nothing actionable (no date/time could be extracted at all).
        """
        cfg = load_config()
        details = self.extractor.extract(email)
        duration = details.duration_minutes or 30

        def _propose(reason, from_date=None):
            base = from_date or datetime.now().date()
            today = datetime.now().date()
            if base < today:
                base = today
            slots = self.availability.find_next_available_slots(
                start_date=base.isoformat(),
                duration=duration,
                count=cfg.get("proposal_count", 3),
                max_days=cfg.get("slot_search_days", 14),
            )
            return {
                "status": "propose",
                "reason": reason,
                "slots": slots,
                "duration": duration,
                "details": details,
            }

        # No date AND no time at all → the customer just said "let's meet".
        if not details.meeting_date and not details.meeting_time:
            return _propose("no_time")

        # Parse the requested start when we have both date and time.
        requested_start = None
        requested_date = None
        if details.meeting_date:
            try:
                requested_date = datetime.strptime(details.meeting_date, "%Y-%m-%d").date()
            except (ValueError, TypeError):
                requested_date = None
        if details.meeting_date and details.meeting_time:
            try:
                requested_start = datetime.strptime(
                    f"{details.meeting_date} {details.meeting_time}", "%Y-%m-%d %H:%M"
                )
            except ValueError:
                requested_start = None

        # Date given but no specific time → offer slots on/after that day.
        if requested_start is None:
            return _propose("no_time", from_date=requested_date)

        # From here we have a concrete requested_start.
        if requested_start < datetime.now():
            return _propose("past", from_date=datetime.now().date())

        if not self.availability.is_working_day(requested_start.date(), cfg):
            return _propose("non_working", from_date=requested_start.date())

        work_start = datetime.combine(requested_start.date(), cfg["work_start"])
        work_end = datetime.combine(requested_start.date(), cfg["work_end"])
        if requested_start < work_start or (requested_start + timedelta(minutes=duration)) > work_end:
            return _propose("outside_hours", from_date=requested_start.date())

        if self.availability.is_slot_available(
            date=details.meeting_date, start_time=details.meeting_time,
            duration=duration, cfg=cfg,
        ):
            return {
                "status": "book",
                "start": requested_start,
                "duration": duration,
                "details": details,
            }

        # Valid working time but already booked.
        return _propose("busy", from_date=requested_start.date())

    def book_slot(self, email: Email, start: datetime, duration: int = 30,
                  attendees=None, subject: str = None):
        """Create the calendar event for a chosen slot and return its details.

        This is the single booking primitive used once a concrete, agreed slot
        is known (either an explicit valid request, or the slot the customer
        selected from our proposals)."""
        end = start + timedelta(minutes=duration)
        event = self.calendar.create_event(
            subject=subject or email.subject,
            start=start,
            end=end,
            attendees=_build_attendee_list(attendees, email.sender),
            body=email.body_preview,
            location="Online Meeting",
        )
        return {
            "success": True,
            "meeting_start": start,
            "meeting_end": end,
            "event": event,
            "join_url": self.calendar.get_join_url(event),
        }