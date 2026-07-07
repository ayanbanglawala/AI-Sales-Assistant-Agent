"""Decide which of the previously offered meeting slots the customer picked.

Used by the multi-turn meeting negotiation: after the agent proposes a numbered
list of time slots and the customer replies, this maps their reply back to a slot
index (or 0 if their reply doesn't clearly choose one of the offered slots).
"""

from langchain_core.prompts import ChatPromptTemplate
from langchain_mistralai import ChatMistralAI

from config import MISTRAL_API_KEY
from prompts import SLOT_SELECT_SYSTEM_PROMPT, SLOT_SELECT_HUMAN_PROMPT
from tools.email.models import SlotChoice


class SlotSelector:
    """Map a customer's reply to one of the numbered slots we offered."""

    def __init__(self):
        llm = ChatMistralAI(
            model="mistral-small-latest",
            api_key=MISTRAL_API_KEY,
            temperature=0,
        )
        self.selector = llm.with_structured_output(SlotChoice)
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", SLOT_SELECT_SYSTEM_PROMPT),
            ("human", SLOT_SELECT_HUMAN_PROMPT),
        ])

    def select(self, reply_text: str, options: list) -> int:
        """Return the 1-based index of the chosen slot, or 0 if none/unclear.

        ``options`` is the list of human-readable slot labels, in the SAME order
        they were offered to the customer.
        """
        if not options:
            return 0
        numbered = "\n".join(f"{i}. {label}" for i, label in enumerate(options, start=1))
        try:
            chain = self.prompt | self.selector
            result = chain.invoke({"options": numbered, "reply": reply_text or ""})
            idx = int(result.choice_index or 0)
        except Exception:
            return 0
        if idx < 1 or idx > len(options):
            return 0
        return idx
