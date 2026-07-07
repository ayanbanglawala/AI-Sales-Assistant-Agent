import base64
import os

from tools.outlook.graph import GraphClient


class OutlookMailSender:

    def __init__(self):
        self.graph = GraphClient()

    def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        content_type: str = "HTML",
        attachments=None,
    ):
        """Send an email via Microsoft Graph.

        Args:
            to:            recipient address
            subject:       email subject
            body:          message body. HTML by default (content_type="HTML"),
                           so the recipient sees a formatted, branded message.
            content_type:  "HTML" or "Text".
            attachments:   optional list of file paths (e.g. brochure PDFs) to
                           attach. Each is base64-encoded as a Graph fileAttachment.
        """

        endpoint = "/me/sendMail"

        message = {
            "subject": subject,
            "body": {
                "contentType": content_type,
                "content": body,
            },
            "toRecipients": [
                {"emailAddress": {"address": to}}
            ],
        }

        file_attachments = self._build_attachments(attachments)
        if file_attachments:
            message["attachments"] = file_attachments

        payload = {"message": message, "saveToSentItems": True}

        self.graph.post(endpoint=endpoint, body=payload)
        return True

    @staticmethod
    def _build_attachments(attachments):
        """Turn a list of file paths into Graph fileAttachment objects."""
        if not attachments:
            return []

        out = []
        for path in attachments:
            try:
                if not path or not os.path.exists(path):
                    continue
                with open(path, "rb") as fh:
                    encoded = base64.b64encode(fh.read()).decode("utf-8")
                out.append({
                    "@odata.type": "#microsoft.graph.fileAttachment",
                    "name": os.path.basename(path),
                    "contentType": "application/pdf",
                    "contentBytes": encoded,
                })
            except Exception:
                # A single unreadable attachment should never block the email.
                continue
        return out
