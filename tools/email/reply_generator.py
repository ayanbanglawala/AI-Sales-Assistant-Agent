from langchain_core.prompts import ChatPromptTemplate
from langchain_mistralai import ChatMistralAI

from config import MISTRAL_API_KEY
from tools.email.models import Email, EmailReply


class ReplyGenerator:
    """
    Generates professional email replies.
    """

    def __init__(self):

        llm = ChatMistralAI(
            model="mistral-small-latest",
            api_key=MISTRAL_API_KEY,
            temperature=0.3,
        )

        self.generator = llm.with_structured_output(
            EmailReply
        )

    def generate_meeting_confirmation(
        self,
        email: Email,
        meeting_start,
        meeting_end,
    ):

        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
You are a professional sales assistant.

Write a polite meeting confirmation email.

Rules:

- Keep it short.
- Thank the sender.
- Confirm the meeting date.
- Confirm the meeting time.
- Mention that you are looking forward to the meeting.
- Return subject and body.
                    """,
                ),
                (
                    "human",
                    """
Original Subject:
{subject}

Customer Email:
{body}

Meeting Start:
{start}

Meeting End:
{end}
                    """,
                ),
            ]
        )

        chain = prompt | self.generator

        return chain.invoke(
            {
                "subject": email.subject,
                "body": email.body or email.body_preview,
                "start": meeting_start.strftime("%d %B %Y %I:%M %p"),
                "end": meeting_end.strftime("%d %B %Y %I:%M %p"),
            }
        )

    def generate_alternative_slot_reply(
        self,
        email: Email,
        requested,
        scheduled,
    ):

        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
Write a professional email.

The requested meeting time was unavailable.

Politely explain that another available slot has been scheduled.

Return subject and body only.
                    """,
                ),
                (
                    "human",
                    """
Customer Email:

{body}

Requested:

{requested}

Scheduled:

{scheduled}
                    """,
                ),
            ]
        )

        chain = prompt | self.generator

        return chain.invoke(
            {
                "body": email.body or email.body_preview,
                "requested": requested,
                "scheduled": scheduled,
            }
        )

    def generate_faq_reply(
        self,
        email: Email,
        answer: str,
    ):

        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
Write a professional email answering the customer's question.

Use ONLY the provided answer.

Do not invent information.

Return subject and body.
                    """,
                ),
                (
                    "human",
                    """
Customer Email:

{body}

Answer:

{answer}
                    """,
                ),
            ]
        )

        chain = prompt | self.generator

        return chain.invoke(
            {
                "body": email.body or email.body_preview,
                "answer": answer,
            }
        )

    def generate_general_reply(
        self,
        email: Email,
    ):

        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
Write a short professional response to the customer's email.

Return subject and body.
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

        chain = prompt | self.generator

        return chain.invoke(
            {
                "subject": email.subject,
                "body": email.body or email.body_preview,
            }
        )