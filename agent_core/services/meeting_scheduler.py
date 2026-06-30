from datetime import datetime, timedelta
import re

from tools.calendar.availability import AvailabilityFinder
from tools.calendar.create_event import OutlookCalendarCreator
from tools.email.extractor import MeetingExtractor
from tools.email.models import Email

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _build_attendee_list(extracted_attendees, sender_email):
    """
    The AI extractor pulls out attendee *names* from the email body (e.g.
    "Ayan, Muzir"), which are not valid email addresses on their own, so we
    never want to pass raw names to Microsoft Graph. We always include the
    original sender's email — that's who asked for the meeting, so that's
    who must receive the calendar invite (with the Teams link) and have it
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

            available = self.availability.is_slot_available(
                date=details.meeting_date,
                start_time=details.meeting_time,
                duration=duration,
            )

            if available:

                start = datetime.strptime(
                    f"{details.meeting_date} {details.meeting_time}",
                    "%Y-%m-%d %H:%M"
                )

                end = start + timedelta(
                    minutes=duration
                )

                event = self.calendar.create_event(
                    subject=email.subject,
                    start=start,
                    end=end,
                    attendees=_build_attendee_list(details.attendees, email.sender),
                    body=email.body_preview,
                    location="Microsoft Teams",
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
            location="Microsoft Teams",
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