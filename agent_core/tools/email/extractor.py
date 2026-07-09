import re

from langchain_core.prompts import ChatPromptTemplate
from langchain_mistralai import ChatMistralAI

from config import MISTRAL_API_KEY
from prompts import EXTRACTOR_SYSTEM_PROMPT, EXTRACTOR_HUMAN_PROMPT
from tools.calendar.scheduling_config import agent_now
from tools.email.models import Email, MeetingDetails


# Matches things like "12:15 PM", "12.15pm", "9 am", "5PM" anywhere in the
# email text, so we can cross-check the LLM's 24-hour conversion against what
# the customer actually typed. LLMs occasionally flip 12 PM/12 AM (or drop the
# +12 for a plain PM time) even when the prompt spells the rule out, and that
# single mistake is enough to make a perfectly future time look "in the past".
_AMPM_RE = re.compile(
    r"\b(1[0-2]|0?[1-9])(?:[:.](\d{2}))?\s*([AaPp])\.?[Mm]\.?\b"
)


def _reconcile_ampm(details, raw_text: str):
    """If the email text contains an explicit AM/PM time and the LLM's 24-hour
    `meeting_time` doesn't match that meridiem, fix it (+/-12h) instead of
    silently trusting a possibly-wrong conversion."""
    if not details or not details.meeting_time or not raw_text:
        return details

    try:
        hh, mm = details.meeting_time.split(":")
        hh, mm = int(hh), int(mm)
    except (ValueError, AttributeError):
        return details

    matches = _AMPM_RE.findall(raw_text)
    if len(matches) != 1:
        return details

    hour_str, min_str, meridiem = matches[0]
    hour12 = int(hour_str)
    minute = int(min_str) if min_str else 0
    meridiem = meridiem.lower()

    if meridiem == "p":
        expected_hh = 12 if hour12 == 12 else hour12 + 12
    else:
        expected_hh = 0 if hour12 == 12 else hour12

    if expected_hh != hh and minute == mm:
        details.meeting_time = f"{expected_hh:02d}:{mm:02d}"

    return details


class MeetingExtractor:
    """
    Extract structured meeting information from emails.
    """

    def __init__(self):

        self.llm = ChatMistralAI(
            model="mistral-small-latest",
            api_key=MISTRAL_API_KEY,
            temperature=0,
        )

        self.extractor = self.llm.with_structured_output(
            MeetingDetails
        )

        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", EXTRACTOR_SYSTEM_PROMPT),
                ("human", EXTRACTOR_HUMAN_PROMPT),
            ]
        )

    def extract(self, email: Email) -> MeetingDetails:

        body = email.body.strip()

        if not body:
            body = email.body_preview

        today = agent_now().strftime("%Y-%m-%d")

        chain = self.prompt | self.extractor

        details = chain.invoke(
            {
                "today": today,
                "subject": email.subject,
                "body": body,
            }
        )

        # Deterministic safety net: never trust the LLM's AM/PM conversion
        # blindly when the customer typed an explicit AM/PM time — this is
        # what previously caused valid future times (e.g. "12:15 PM") to be
        # mis-read as already-passed early-morning times.
        return _reconcile_ampm(details, f"{email.subject}\n{body}")
