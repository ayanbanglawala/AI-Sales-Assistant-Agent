from tools.email.classifier import EmailClassifier
from tools.email.reply_generator import ReplyGenerator

from services.meeting_scheduler import MeetingScheduler
from services.email_service import EmailService
from services.rag_service import RAGService

from tools.outlook.mail_actions import OutlookMailActions


class SalesAgent:
    """
    Main AI Sales Agent.

    Responsibilities
    ----------------
    - Classify emails
    - Decide workflow
    - Schedule meetings
    - Generate replies
    - Send replies
    - Mark emails as read
    """

    def __init__(self):

        self.classifier = EmailClassifier()

        self.scheduler = MeetingScheduler()

        self.reply_generator = ReplyGenerator()

        self.email_service = EmailService()

        self.mail_actions = OutlookMailActions()

    def process_email(self, email):

        print("=" * 80)
        print("PROCESSING EMAIL")
        print("=" * 80)

        print(email.subject)
        print(email.sender)
        print()

        try:

            decision = self.classifier.classify(email)

            # Support both Pydantic object and dict
            if isinstance(decision, dict):

                requires_meeting = decision.get("requires_meeting", False)
                requires_reply = decision.get("requires_reply", False)
                requires_rag = decision.get("requires_rag", False)
                category = decision.get("category", "other")

            else:

                requires_meeting = decision.requires_meeting
                requires_reply = decision.requires_reply
                requires_rag = decision.requires_rag
                category = decision.category

            print(f"Category : {category}")

            # ----------------------------------------------------
            # Meeting Request
            # ----------------------------------------------------

            if requires_meeting:

                print("Scheduling Meeting...")

                meeting = self.scheduler.schedule(email)

                # ---- Past time: requested slot has already passed ----
                if not meeting.get("success") and meeting.get("past_time"):
                    reply = self.reply_generator.generate_past_time_reply(
                        email=email,
                        requested_time=meeting["message"],
                    )
                    self.email_service.send_custom_email(
                        recipient=email.sender,
                        subject=reply.subject,
                        body=reply.body,
                    )
                    self.mail_actions.mark_as_read(email.id)
                    return {
                        "success": True,
                        "action": "past_time_reply_sent",
                        "message": meeting["message"],
                    }

                if not meeting["success"]:
                    return {
                        "success": False,
                        "message": meeting.get("message", "Meeting scheduling failed."),
                    }

                # Generate confirmation reply

                if meeting["requested_slot"]:

                    reply = self.reply_generator.generate_meeting_confirmation(
                        email=email,
                        meeting_start=meeting["meeting_start"],
                        meeting_end=meeting["meeting_end"],
                    )

                else:

                    requested = (
                        f"{meeting['details'].meeting_date} "
                        f"{meeting['details'].meeting_time}"
                    )

                    scheduled = (
                        meeting["meeting_start"].strftime("%d %B %Y %I:%M %p")
                    )

                    reply = self.reply_generator.generate_alternative_slot_reply(
                        email=email,
                        requested=requested,
                        scheduled=scheduled,
                    )

                join_url = meeting.get("join_url")

                if join_url:
                    reply.body = (
                        f"{reply.body}\n\n"
                        "Join the meeting:\n"
                        f"{join_url}"
                    )

                self.email_service.send_custom_email(
                    recipient=email.sender,
                    subject=reply.subject,
                    body=reply.body,
                )

                self.mail_actions.mark_as_read(email.id)

                return {
                    "success": True,
                    "action": "meeting_scheduled",
                    "meeting": meeting,
                    "join_url": join_url,
                }

            # ----------------------------------------------------
            # RAG (Coming Soon)
            # ----------------------------------------------------

            elif requires_rag:

                from services.rag_service import RAGService

                rag = RAGService()

                result = rag.process(email)

                if result["success"]:

                    self.mail_actions.mark_as_read(
                        email.id
                    )

                return result

            # ----------------------------------------------------
            # General Reply
            # ----------------------------------------------------

            elif requires_reply:

                reply = self.reply_generator.generate_general_reply(
                    email=email
                )

                self.email_service.send_custom_email(
                    recipient=email.sender,
                    subject=reply.subject,
                    body=reply.body,
                )

                self.mail_actions.mark_as_read(email.id)

                return {
                    "success": True,
                    "action": "general_reply_sent",
                }

            # ----------------------------------------------------
            # No Reply Needed
            # ----------------------------------------------------

            else:

                self.mail_actions.mark_as_read(email.id)

                return {
                    "success": True,
                    "action": "marked_as_read",
                }

        except Exception as e:

            print()
            print("=" * 80)
            print("ERROR")
            print("=" * 80)
            print(e)
            print("=" * 80)

            # IMPORTANT:
            # We DO NOT mark the email as read.
            # It will stay unread and can be retried later.

            return {
                "success": False,
                "error": str(e),
            }