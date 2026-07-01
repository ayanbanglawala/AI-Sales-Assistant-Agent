from django.conf import settings as dj_settings

from prompts import MEETING_CONFIRMATION_EMAIL_TEMPLATE
from tools.outlook.send_mail import OutlookMailSender


def _company_name():
    try:
        return dj_settings.COMPANY_NAME
    except Exception:
        return "Nxvora"


def _agent_name():
    try:
        from tools.outlook.auth import auth_instance
        acct = auth_instance.current_account()
        if acct:
            return acct.get("name") or acct.get("username") or "Sales Team"
    except Exception:
        pass
    return "Sales Team"


def _first_name(full_name: str) -> str:
    if not full_name or not full_name.strip():
        return "there"
    return full_name.strip().split()[0].capitalize()


class EmailService:
    """Handles sending business emails."""

    def __init__(self):
        self.sender = OutlookMailSender()

    def send_meeting_confirmation(self, recipient: str, meeting_start, meeting_end, sender_name: str = ""):
        subject = "Meeting Confirmation"
        body = MEETING_CONFIRMATION_EMAIL_TEMPLATE.format(
            sender_name=_first_name(sender_name),
            meeting_start=meeting_start.strftime("%d %B %Y %I:%M %p"),
            meeting_end=meeting_end.strftime("%I:%M %p"),
            agent_name=_agent_name(),
            company_name=_company_name(),
        )
        self.sender.send_email(to=recipient, subject=subject, body=body)
        return True

    def send_custom_email(self, recipient: str, subject: str, body: str):
        self.sender.send_email(to=recipient, subject=subject, body=body)
        return True
