"""LLM steps of the quotation pipeline: extract requested items and resolve
their unit prices from the company knowledge base.

The arithmetic (line totals, subtotal, tax, grand total) is intentionally NOT
done here — it is computed in Python by services/quotation_service.py so the
numbers on the quotation are always exact.
"""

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
        return chain.invoke({"subject": email.subject, "body": body})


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
