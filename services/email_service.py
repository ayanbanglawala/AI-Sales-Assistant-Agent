from tools.outlook.send_mail import OutlookMailSender


class EmailService:
    """
    Handles sending business emails.
    """

    def __init__(self):
        self.sender = OutlookMailSender()

    def send_meeting_confirmation(
        self,
        recipient: str,
        meeting_start,
        meeting_end,
    ):

        subject = "Meeting Confirmation"

        body = f"""
Hello,

Thank you for your email.

Your meeting has been scheduled successfully.

Meeting Time:
{meeting_start.strftime('%d %B %Y %I:%M %p')}
to
{meeting_end.strftime('%I:%M %p')}

Looking forward to speaking with you.

Regards,
Sales Team
"""

        self.sender.send_email(
            to=recipient,
            subject=subject,
            body=body,
        )

        return True

    def send_custom_email(
        self,
        recipient: str,
        subject: str,
        body: str,
    ):

        self.sender.send_email(
            to=recipient,
            subject=subject,
            body=body,
        )

        return True