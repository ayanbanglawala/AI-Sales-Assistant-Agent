from django.conf import settings as dj_settings
from langchain_core.prompts import ChatPromptTemplate
from langchain_mistralai import ChatMistralAI

from config import MISTRAL_API_KEY
from prompts import (
    REPLY_MEETING_SYSTEM_PROMPT,
    REPLY_MEETING_HUMAN_PROMPT,
    REPLY_ALT_SLOT_SYSTEM_PROMPT,
    REPLY_ALT_SLOT_HUMAN_PROMPT,
    REPLY_FAQ_SYSTEM_PROMPT,
    REPLY_FAQ_HUMAN_PROMPT,
    REPLY_GENERAL_SYSTEM_PROMPT,
    REPLY_GENERAL_HUMAN_PROMPT,
)
from tools.email.models import Email, EmailReply


def _company_name():
    try:
        return dj_settings.COMPANY_NAME
    except Exception:
        return "Nxvora"


def _agent_name():
    """Best effort: reads the signed-in user's display name from the MSAL
    token cache so the AI signs emails with the real user's name."""
    try:
        from tools.outlook.auth import auth_instance
        acct = auth_instance.current_account()
        if acct:
            return acct.get("name") or acct.get("username") or "Sales Team"
    except Exception:
        pass
    return "Sales Team"


def _first_name(full_name: str) -> str:
    """Returns the first word of a full name, capitalised, defaulting to
    'there' if the name is blank (so emails read 'Hi there,' not 'Hi ,'."""
    if not full_name or not full_name.strip():
        return "there"
    return full_name.strip().split()[0].capitalize()


class ReplyGenerator:
    """Generates professional, plain-text email replies."""

    def __init__(self):
        llm = ChatMistralAI(
            model="mistral-small-latest",
            api_key=MISTRAL_API_KEY,
            temperature=0.3,
        )
        self.generator = llm.with_structured_output(EmailReply)

    def _base_vars(self, sender_name: str = "") -> dict:
        return {
            "agent_name": _agent_name(),
            "company_name": _company_name(),
            "sender_name": _first_name(sender_name),
        }

    def generate_meeting_confirmation(self, email: Email, meeting_start, meeting_end):
        prompt = ChatPromptTemplate.from_messages([
            ("system", REPLY_MEETING_SYSTEM_PROMPT),
            ("human",  REPLY_MEETING_HUMAN_PROMPT),
        ])
        chain = prompt | self.generator
        return chain.invoke({
            **self._base_vars(email.sender_name),
            "subject": email.subject,
            "body":    email.body or email.body_preview,
            "start":   meeting_start.strftime("%d %B %Y %I:%M %p"),
            "end":     meeting_end.strftime("%d %B %Y %I:%M %p"),
        })

    def generate_alternative_slot_reply(self, email: Email, requested, scheduled):
        prompt = ChatPromptTemplate.from_messages([
            ("system", REPLY_ALT_SLOT_SYSTEM_PROMPT),
            ("human",  REPLY_ALT_SLOT_HUMAN_PROMPT),
        ])
        chain = prompt | self.generator
        return chain.invoke({
            **self._base_vars(email.sender_name),
            "body":      email.body or email.body_preview,
            "requested": requested,
            "scheduled": scheduled,
        })

    def generate_faq_reply(self, email: Email, answer: str):
        prompt = ChatPromptTemplate.from_messages([
            ("system", REPLY_FAQ_SYSTEM_PROMPT),
            ("human",  REPLY_FAQ_HUMAN_PROMPT),
        ])
        chain = prompt | self.generator
        return chain.invoke({
            **self._base_vars(email.sender_name),
            "body":   email.body or email.body_preview,
            "answer": answer,
        })

    def generate_general_reply(self, email: Email):
        prompt = ChatPromptTemplate.from_messages([
            ("system", REPLY_GENERAL_SYSTEM_PROMPT),
            ("human",  REPLY_GENERAL_HUMAN_PROMPT),
        ])
        chain = prompt | self.generator
        return chain.invoke({
            **self._base_vars(email.sender_name),
            "subject": email.subject,
            "body":    email.body or email.body_preview,
        })
