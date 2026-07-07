from tools.email.reply_generator import ReplyGenerator
from tools.rag.answer_generator import KnowledgeAnswerGenerator
from services.email_service import EmailService


class RAGService:
    """
    Handles all knowledge-based email responses.

    Workflow

    Email
        ↓
    Retrieve Knowledge
        ↓
    Generate Answer
        ↓
    Generate Email Reply
        ↓
    Send Email
    """

    def __init__(self):

        self.answer_generator = KnowledgeAnswerGenerator()

        self.reply_generator = ReplyGenerator()

        self.email_service = EmailService()

    def process(self, email):

        question = email.body.strip()

        if not question:
            question = email.body_preview

        # -------------------------
        # Get answer from RAG
        # -------------------------

        rag_result = self.answer_generator.answer(
            question
        )

        # -------------------------
        # Generate professional email
        # -------------------------

        reply = self.reply_generator.generate_faq_reply(
            email=email,
            answer=rag_result["answer"],
        )

        # -------------------------
        # Attach relevant brochure(s)
        # -------------------------
        # Knowledge questions are usually about a product or pricing, so this is
        # the right moment to attach the matching brochure collateral.
        attachments, note = self._match_brochures(question, reply.body)

        # -------------------------
        # Send email
        # -------------------------

        self.email_service.send_custom_email(
            recipient=email.sender,
            subject=reply.subject,
            body=reply.body,
            attachments=attachments,
            attachments_note=note,
        )

        return {
            "success": True,
            "question": rag_result["question"],
            "answer": rag_result["answer"],
            "attachments": [a for a in attachments],
        }

    @staticmethod
    def _match_brochures(question, reply_body):
        """Return (list_of_paths, human_note). Best-effort: never raises."""
        try:
            from core import agent_bridge
            import os
            paths = agent_bridge.match_brochures(f"{question}\n{reply_body}")
            if not paths:
                return [], ""
            names = [os.path.splitext(os.path.basename(p))[0].replace("-", " ") for p in paths]
            note = "Attached for your reference: " + ", ".join(names) + "."
            return paths, note
        except Exception:
            return [], ""