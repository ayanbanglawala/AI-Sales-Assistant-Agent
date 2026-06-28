from tools.email.models import Email


class EmailParser:

    @staticmethod
    def parse(raw_email):

        return Email(
            id=raw_email.get("id", ""),
            subject=raw_email.get("subject", ""),

            sender=raw_email.get("from", {})
                             .get("emailAddress", {})
                             .get("address", ""),

            sender_name=raw_email.get("from", {})
                                  .get("emailAddress", {})
                                  .get("name", ""),

            body=raw_email.get("body", {})
                          .get("content", ""),

            body_preview=raw_email.get("bodyPreview", ""),

            received_time=raw_email.get("receivedDateTime", ""),

            importance=raw_email.get("importance", "normal"),

            has_attachments=raw_email.get("hasAttachments", False),

            is_read=raw_email.get("isRead", False),

            conversation_id=raw_email.get("conversationId", ""),
        )