"""LLM steps of the quotation pipeline: extract requested items and resolve
their unit prices from the company knowledge base.

The arithmetic (line totals, subtotal, tax, grand total) is intentionally NOT
done here — it is computed in Python by services/quotation_service.py so the
numbers on the quotation are always exact.
"""

import re

from django.conf import settings as dj_settings
from langchain_core.prompts import ChatPromptTemplate
from langchain_mistralai import ChatMistralAI

from config import MISTRAL_API_KEY
from prompts import (
    QUOTATION_EXTRACT_SYSTEM_PROMPT,
    QUOTATION_EXTRACT_HUMAN_PROMPT,
    QUOTATION_PRICING_SYSTEM_PROMPT,
    QUOTATION_PRICING_HUMAN_PROMPT,
)
from tools.email.models import Email
from tools.quotation.models import RequestedItems, PricedItems


def _company_name():
    try:
        return dj_settings.COMPANY_NAME
    except Exception:
        return "Nxvora"


# Countable nouns that usually follow an explicit quantity in a quote request,
# e.g. "60 users", "for 25 licenses", "quantity of 40". Used as a deterministic
# safety net when the LLM defaults a clear quantity back to 1.
_QTY_UNIT_RE = re.compile(
    r"\b(\d{1,6})\s*"
    r"(users?|licen[sc]es?|seats?|units?|copies|employees|people|persons?|"
    r"pcs?|pieces?|nos?|accounts?|subscriptions?|devices?|laptops?)\b",
    re.IGNORECASE,
)
_QTY_LABEL_RE = re.compile(
    r"\b(?:qty|quantity|count|number)\s*(?:of|:|=)?\s*(\d{1,6})\b",
    re.IGNORECASE,
)


def _guess_quantity(text: str) -> int | None:
    """Return the largest explicit quantity found in ``text`` via simple patterns,
    or None if nothing convincing is present. Deterministic backstop for the LLM."""
    if not text:
        return None
    numbers = []
    for m in _QTY_UNIT_RE.finditer(text):
        numbers.append(int(m.group(1)))
    for m in _QTY_LABEL_RE.finditer(text):
        numbers.append(int(m.group(1)))
    candidates = [n for n in numbers if n > 1]
    return max(candidates) if candidates else None


class QuotationExtractor:
    """Extract the products/services + quantities the customer wants quoted."""

    def __init__(self):
        llm = ChatMistralAI(
            model="mistral-small-latest",
            api_key=MISTRAL_API_KEY,
            temperature=0,
        )
        self.extractor = llm.with_structured_output(RequestedItems)
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", QUOTATION_EXTRACT_SYSTEM_PROMPT),
            ("human", QUOTATION_EXTRACT_HUMAN_PROMPT),
        ])

    def extract(self, email: Email) -> RequestedItems:
        body = (email.body or "").strip() or email.body_preview
        chain = self.prompt | self.extractor
        result = chain.invoke({"subject": email.subject, "body": body})

        # Safety net: if the model defaulted an item's quantity to 1, try to
        # recover an explicit quantity from the email text. Only applied when a
        # single quantity is present so we don't misattribute it across items.
        text = f"{email.subject or ''}\n{body or ''}"
        guessed = _guess_quantity(text)
        if guessed and guessed > 1:
            ones = [it for it in result.items if int(it.quantity or 1) == 1]
            if len(ones) == 1:
                ones[0].quantity = guessed
        return result


class PricingResolver:
    """Map requested items to unit prices grounded in the company knowledge base."""

    def __init__(self):
        llm = ChatMistralAI(
            model="mistral-small-latest",
            api_key=MISTRAL_API_KEY,
            temperature=0,
        )
        self.resolver = llm.with_structured_output(PricedItems)
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", QUOTATION_PRICING_SYSTEM_PROMPT),
            ("human", QUOTATION_PRICING_HUMAN_PROMPT),
        ])

    def resolve(self, requested: RequestedItems, context: str) -> PricedItems:
        items_text = "\n".join(
            f"- {it.product} : {it.quantity}" for it in requested.items
        )
        chain = self.prompt | self.resolver
        return chain.invoke({
            "company_name": _company_name(),
            "context": context or "(no pricing information retrieved)",
            "items": items_text or "(none)",
        })
