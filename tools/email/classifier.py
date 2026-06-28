from langchain_core.prompts import ChatPromptTemplate
from langchain_mistralai import ChatMistralAI

from config import MISTRAL_API_KEY
from tools.email.models import Email, EmailDecision


class EmailClassifier:

    def __init__(self):

        llm = ChatMistralAI(
            model="mistral-small-latest",
            api_key=MISTRAL_API_KEY,
            temperature=0,
        )

        self.classifier = llm.with_structured_output(EmailDecision)

        self.prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
You are an AI Sales Assistant.

Your task is to classify sales emails.

Possible categories:

- meeting_request
- sales_inquiry
- faq
- follow_up
- spam
- other

Rules:

1. If customer wants to schedule a meeting
→ requires_meeting=True

2. If email asks company/product/policy questions
→ requires_rag=True

3. If sender expects response
→ requires_reply=True

Always provide:

- category
- priority
- summary
- requires_reply
- requires_meeting
- requires_rag
- confidence
                    """,
                ),
                (
                    "human",
                    """
Subject:
{subject}

Body:
{body}
                    """,
                ),
            ]
        )

    def classify(self, email: Email) -> EmailDecision:

        chain = self.prompt | self.classifier

        body = email.body.strip()

        if not body:
            body = email.body_preview

        email_text = f"""
        Subject:
        {email.subject}

        Body:
        {body}
        """

        return chain.invoke(
            {
                "subject": email.subject,
                "body": email_text,
            }
        )