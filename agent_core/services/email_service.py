from django.conf import settings as dj_settings

from prompts import MEETING_CONFIRMATION_EMAIL_TEMPLATE
from tools.outlook.send_mail import OutlookMailSender
from tools.email.name_helpers import agent_display_name, sender_first_name
from tools.email.html_wrapper import wrap_html


def _company_name():
    try:
        return dj_settings.COMPANY_NAME
    except Exception:
        return "Nxvora"


class EmailService:
    """Handles sending business emails.

    Every outbound email is wrapped in the branded HTML template at send time.
    Callers keep passing PLAIN TEXT bodies (so drafts stay easy to read and
    edit in the UI); the wrapper turns that text into a formatted, on-brand
    HTML message. Optional PDF `attachments` (brochures) ride along.
    """

    def __init__(self):
        self.sender = OutlookMailSender()

    def send_meeting_confirmation(self, recipient: str, meeting_start, meeting_end, sender_name: str = ""):
        subject = "Meeting Confirmation"
        body = MEETING_CONFIRMATION_EMAIL_TEMPLATE.format(
            sender_name=sender_first_name(sender_name),
            meeting_start=meeting_start.strftime("%d %B %Y %I:%M %p"),
            meeting_end=meeting_end.strftime("%I:%M %p"),
            agent_name=agent_display_name(),
            company_name=_company_name(),
        )
        html_body = wrap_html(body, preheader="Your meeting with {} is confirmed.".format(_company_name()))
        self.sender.send_email(to=recipient, subject=subject, body=html_body, content_type="HTML")
        return True

    def send_custom_email(self, recipient: str, subject: str, body: str,
                          attachments=None, attachments_note: str = "",
                          cta_label: str = "", cta_url: str = ""):
        """Send a plain-text `body` as a branded HTML email, optionally with
        PDF attachments (brochures)."""
        html_body = wrap_html(
            body,
            preheader=subject,
            attachments_note=attachments_note,
            cta_label=cta_label,
            cta_url=cta_url,
        )
        self.sender.send_email(
            to=recipient, subject=subject, body=html_body,
            content_type="HTML", attachments=attachments,
        )
        return True
