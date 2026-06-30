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
        # Send email
        # -------------------------

        self.email_service.send_custom_email(
            recipient=email.sender,
            subject=reply.subject,
            body=reply.body,
        )

        return {
            "success": True,
            "question": rag_result["question"],
            "answer": rag_result["answer"],
        }