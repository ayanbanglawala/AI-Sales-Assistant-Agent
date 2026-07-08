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
from tools.email.name_helpers import agent_display_name, sender_first_name


def _company_name():
    try:
        return dj_settings.COMPANY_NAME
    except Exception:
        return "Nxvora"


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
            "agent_name": agent_display_name(),
            "company_name": _company_name(),
            "sender_name": sender_first_name(sender_name),
        }

    def generate_meeting_confirmation(self, email: Email, meeting_start, meeting_end):
        from tools.calendar.scheduling_config import agent_tz_label
        tz = agent_tz_label()
        prompt = ChatPromptTemplate.from_messages([
            ("system", REPLY_MEETING_SYSTEM_PROMPT),
            ("human",  REPLY_MEETING_HUMAN_PROMPT),
        ])
        chain = prompt | self.generator
        return chain.invoke({
            **self._base_vars(email.sender_name),
            "subject": email.subject,
            "body":    email.body or email.body_preview,
            "start":   f"{meeting_start.strftime('%d %B %Y %I:%M %p')} {tz}".rstrip(),
            "end":     f"{meeting_end.strftime('%d %B %Y %I:%M %p')} {tz}".rstrip(),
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


    def generate_past_time_reply(self, email, requested_time: str):
        from prompts import REPLY_PAST_TIME_SYSTEM_PROMPT, REPLY_PAST_TIME_HUMAN_PROMPT
        prompt = ChatPromptTemplate.from_messages([
            ("system", REPLY_PAST_TIME_SYSTEM_PROMPT),
            ("human",  REPLY_PAST_TIME_HUMAN_PROMPT),
        ])
        chain = prompt | self.generator
        return chain.invoke({
            **self._base_vars(email.sender_name),
            "body":           email.body or email.body_preview,
            "requested_time": requested_time,
        })

    def generate_slot_proposal(self, email: Email, reason: str, options: str):
        """Offer the customer a short list of available time slots and ask them
        to reply choosing one. ``reason`` explains why we're proposing (no time
        given / requested time passed / busy / holiday / outside hours);
        ``options`` is the pre-formatted, one-per-line list of offered slots."""
        from prompts import REPLY_PROPOSE_SLOTS_SYSTEM_PROMPT, REPLY_PROPOSE_SLOTS_HUMAN_PROMPT
        prompt = ChatPromptTemplate.from_messages([
            ("system", REPLY_PROPOSE_SLOTS_SYSTEM_PROMPT),
            ("human",  REPLY_PROPOSE_SLOTS_HUMAN_PROMPT),
        ])
        chain = prompt | self.generator
        return chain.invoke({
            **self._base_vars(email.sender_name),
            "body":    email.body or email.body_preview,
            "reason":  reason,
            "options": options,
        })
