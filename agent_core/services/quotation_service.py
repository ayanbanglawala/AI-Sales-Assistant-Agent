"""QuotationService
==================
Turns a customer's "please quote me for X and Y" email into a professional,
itemised quotation ready for the salesperson to review and approve.

Pipeline:
    1. Extract the requested items + quantities            (LLM)
    2. Retrieve company pricing context from the RAG KB    (FAISS)
    3. Resolve a unit price for each item from that context (LLM)
    4. Compute line totals / subtotal / tax / grand total   (Python — exact)
    5. Write warm intro + closing prose                     (LLM)
    6. Assemble the final plain-text body with a pipe table

The result is returned to core.agent_bridge, which stores it as a pending
Quotation for human approval. Nothing is emailed from here.
"""

import re
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings as dj_settings
from langchain_core.prompts import ChatPromptTemplate
from langchain_mistralai import ChatMistralAI

from config import MISTRAL_API_KEY
from prompts import QUOTATION_EMAIL_SYSTEM_PROMPT, QUOTATION_EMAIL_HUMAN_PROMPT
from tools.email.models import Email
from tools.email.name_helpers import agent_display_name, sender_first_name
from tools.quotation.models import QuotationEmailCopy
from tools.quotation.extractor import QuotationExtractor, PricingResolver
from tools.rag.retriever import KnowledgeRetriever


def _company_name():
    try:
        return dj_settings.COMPANY_NAME
    except Exception:
        return "Nxvora"


TWOPLACES = Decimal("0.01")


def _money(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def _fmt(symbol: str, amount: Decimal) -> str:
    return f"{symbol}{amount:,.2f}"


def compute_totals(line_items, tax_rate):
    """Given raw line items [{description, quantity, unit_price, found}], compute
    each line_total plus subtotal / tax / grand total. Pure Python — exact.

    Returns (normalised_line_items, subtotal, tax_amount, total) as Decimals.
    """
    tax_rate = Decimal(str(tax_rate or 0))
    items = []
    subtotal = Decimal("0")
    for it in line_items:
        qty = int(it.get("quantity") or 1)
        unit = _money(it.get("unit_price"))
        line_total = _money(unit * qty)
        subtotal += line_total
        items.append({
            "description": it.get("description", "Item"),
            "quantity": qty,
            "unit_price": float(unit),
            "line_total": float(line_total),
            "found": bool(it.get("found", unit > 0)),
        })
    subtotal = _money(subtotal)
    tax_amount = _money(subtotal * tax_rate / Decimal("100"))
    total = _money(subtotal + tax_amount)
    return items, subtotal, tax_amount, total


def render_quotation_body(*, intro, closing, signature, line_items, symbol,
                          subtotal, tax_rate, tax_label, tax_amount, total,
                          validity_days=None, terms=""):
    """Assemble the plain-text quotation body (pipe table renders as HTML). Pure."""
    subtotal = _money(subtotal)
    tax_amount = _money(tax_amount)
    total = _money(total)
    tax_rate = Decimal(str(tax_rate or 0))

    lines = []
    if intro:
        lines.append(intro)
        lines.append("")

    lines.append("| Item | Quantity | Unit Price | Amount |")
    lines.append("| --- | --- | --- | --- |")
    for li in line_items:
        found = bool(li.get("found", (li.get("unit_price") or 0) > 0))
        unit = _fmt(symbol, _money(li.get("unit_price"))) if found else "On request"
        amount = _fmt(symbol, _money(li.get("line_total"))) if found else "On request"
        lines.append(f"| {li.get('description', 'Item')} | {li.get('quantity', 1)} | {unit} | {amount} |")
    lines.append(f"| Subtotal |  |  | {_fmt(symbol, subtotal)} |")
    if tax_rate and tax_rate != 0:
        lines.append(f"| {tax_label or 'Tax'} ({tax_rate:g}%) |  |  | {_fmt(symbol, tax_amount)} |")
    lines.append(f"| Total |  |  | {_fmt(symbol, total)} |")
    lines.append("")

    if validity_days:
        lines.append(f"This quotation is valid for {validity_days} days from the date of this email.")

    missing = [li.get("description", "Item") for li in line_items
               if not bool(li.get("found", (li.get("unit_price") or 0) > 0))]
    if missing:
        lines.append("Pricing for the following will be confirmed shortly: " + ", ".join(missing) + ".")

    if (terms or "").strip():
        lines.append(terms.strip())

    lines.append("")
    if closing:
        lines.append(closing)
        lines.append("")
    if signature:
        lines.append(signature)

    return "\n".join(lines)


def _table_lines(line_items, symbol, subtotal, tax_rate, tax_amount, total, tax_label="Tax"):
    """Build the pipe-table lines (header + rows + totals) for a quotation,
    from already-normalised (Decimal-safe) numbers. Pure — no side effects."""
    lines = ["| Item | Quantity | Unit Price | Amount |", "| --- | --- | --- | --- |"]
    for li in line_items:
        found = bool(li.get("found", (li.get("unit_price") or 0) > 0))
        unit = _fmt(symbol, _money(li.get("unit_price"))) if found else "On request"
        amount = _fmt(symbol, _money(li.get("line_total"))) if found else "On request"
        lines.append(f"| {li.get('description', 'Item')} | {li.get('quantity', 1)} | {unit} | {amount} |")
    lines.append(f"| Subtotal |  |  | {_fmt(symbol, subtotal)} |")
    tax_rate = Decimal(str(tax_rate or 0))
    if tax_rate and tax_rate != 0:
        lines.append(f"| {tax_label or 'Tax'} ({tax_rate:g}%) |  |  | {_fmt(symbol, tax_amount)} |")
    lines.append(f"| Total |  |  | {_fmt(symbol, total)} |")
    return lines


_TAX_ROW_RE = re.compile(r"^\|\s*(?!Subtotal\b|Total\b)([^|(]+?)\s*\([\d.]+%\)\s*\|")


def extract_tax_label(body_text, default="Tax"):
    """Best-effort recovery of the tax row's label (e.g. 'GST', 'VAT') from an
    existing quotation body, so editing quantities/prices doesn't silently
    rename the tax line."""
    for line in (body_text or "").replace("\r\n", "\n").split("\n"):
        m = _TAX_ROW_RE.match(line.strip())
        if m:
            return m.group(1).strip()
    return default


def rebuild_body_table(body_text, line_items, symbol, subtotal, tax_rate, tax_amount, total, tax_label="Tax"):
    """Replace the (first) pipe-table segment inside `body_text` with a freshly
    rendered one built from authoritative, server-recomputed numbers.

    This is what lets the salesperson edit quantities/prices in the UI: the
    surrounding prose the customer/salesperson wrote is left completely alone,
    only the table block itself — which is fully derived data — gets
    regenerated, so the numbers in the sent email can never drift from the
    stored Quotation record. Uses the same "run of consecutive pipe lines"
    detection as the HTML wrapper that renders the final email.
    """
    text = (body_text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")

    new_table = _table_lines(line_items, symbol, subtotal, tax_rate, tax_amount, total, tax_label)

    # Find the first run of >=2 consecutive lines containing "|".
    start = end = None
    i = 0
    while i < len(lines):
        if "|" in lines[i] and lines[i].strip():
            j = i
            while j < len(lines) and "|" in lines[j] and lines[j].strip():
                j += 1
            if j - i >= 2:
                start, end = i, j
                break
            i = j
        else:
            i += 1

    if start is None:
        # No existing table found (e.g. body was cleared) — append one.
        if lines and lines[-1].strip():
            lines.append("")
        lines.extend(new_table)
        return "\n".join(lines)

    return "\n".join(lines[:start] + new_table + lines[end:])


DEFAULT_PRICING = {
    "currency_symbol": "₹",
    "tax_label": "GST",
    "tax_rate": Decimal("18"),
    "validity_days": 15,
    "terms": "",
}


class QuotationService:
    def __init__(self):
        self.extractor = QuotationExtractor()
        self.resolver = PricingResolver()
        llm = ChatMistralAI(
            model="mistral-small-latest",
            api_key=MISTRAL_API_KEY,
            temperature=0.3,
        )
        self.copy_gen = llm.with_structured_output(QuotationEmailCopy)
        self.copy_prompt = ChatPromptTemplate.from_messages([
            ("system", QUOTATION_EMAIL_SYSTEM_PROMPT),
            ("human", QUOTATION_EMAIL_HUMAN_PROMPT),
        ])

    def build(self, email: Email, pricing: dict = None) -> dict:
        pricing = {**DEFAULT_PRICING, **(pricing or {})}
        symbol = pricing["currency_symbol"]
        tax_rate = Decimal(str(pricing["tax_rate"] or 0))

        # 1) Extract requested items
        requested = self.extractor.extract(email)
        if not requested.items:
            return {"success": False, "message": "No quotable items found in the email."}

        # 2) Retrieve pricing context from the knowledge base
        product_terms = ", ".join(it.product for it in requested.items)
        query = f"pricing and cost for: {product_terms}"
        try:
            context = KnowledgeRetriever().get_context(query, k=6)
        except Exception:
            context = ""

        # 3) Resolve unit prices (grounded in context)
        priced = self.resolver.resolve(requested, context)

        # 4) Compute the numbers in Python (never trust the LLM for arithmetic).
        #    Quantity is taken from the EXTRACTOR output by index — the pricing
        #    step (PricedItem.quantity defaults to 1) frequently drops the real
        #    quantity, so we never rely on it when we have the requested value.
        requested_items = list(requested.items)
        line_items = []
        subtotal = Decimal("0")
        for idx, it in enumerate(priced.items):
            if idx < len(requested_items):
                qty = int(requested_items[idx].quantity or it.quantity or 1)
            else:
                qty = int(it.quantity or 1)
            unit = _money(it.unit_price)
            line_total = _money(unit * qty)
            subtotal += line_total
            line_items.append({
                "description": it.description,
                "quantity": qty,
                "unit_price": float(unit),
                "line_total": float(line_total),
                "found": bool(it.found),
            })

        subtotal = _money(subtotal)
        tax_amount = _money(subtotal * tax_rate / Decimal("100"))
        total = _money(subtotal + tax_amount)

        # 5) Personalised intro + closing copy
        subject, intro, closing = self._email_copy(email)

        # 6) Assemble the plain-text body (pipe table renders as branded HTML)
        body = self._assemble_body(
            email=email, intro=intro, closing=closing,
            line_items=line_items, symbol=symbol,
            subtotal=subtotal, tax_rate=tax_rate, tax_amount=tax_amount,
            total=total, pricing=pricing,
        )

        missing = [li["description"] for li in line_items if not li["found"]]

        return {
            "success": True,
            "subject": subject,
            "body": body,
            "line_items": line_items,
            "currency_symbol": symbol,
            "subtotal": float(subtotal),
            "tax_rate": float(tax_rate),
            "tax_amount": float(tax_amount),
            "total": float(total),
            "missing_prices": missing,
        }

    # ------------------------------------------------------------------ helpers
    def _email_copy(self, email: Email):
        company = _company_name()
        first = sender_first_name(email.sender_name)
        try:
            chain = self.copy_prompt | self.copy_gen
            copy = chain.invoke({
                "agent_name": agent_display_name(),
                "company_name": company,
                "sender_name": first,
                "body": email.body or email.body_preview,
            })
            subject = copy.subject.strip() or f"Your quotation from {company}"
            intro = copy.intro.strip()
            closing = copy.closing.strip()
        except Exception:
            subject = f"Your quotation from {company}"
            intro = (
                f"Hello {first},\n\n"
                f"Thank you for your interest in {company}. "
                "Please find your requested quotation below."
            )
            closing = (
                "Please reply to this email to confirm your order or if you would "
                "like any changes. We would be glad to help."
            )
        return subject, intro, closing

    def _assemble_body(self, *, email, intro, closing, line_items, symbol,
                       subtotal, tax_rate, tax_amount, total, pricing):
        company = _company_name()

        lines = []
        lines.append(intro)
        lines.append("")  # blank line before table

        # Itemised table + totals rows (one continuous pipe table).
        lines.append("| Item | Quantity | Unit Price | Amount |")
        lines.append("| --- | --- | --- | --- |")
        for li in line_items:
            unit = _fmt(symbol, _money(li["unit_price"])) if li["found"] else "On request"
            amount = _fmt(symbol, _money(li["line_total"])) if li["found"] else "On request"
            lines.append(f"| {li['description']} | {li['quantity']} | {unit} | {amount} |")
        lines.append(f"| Subtotal |  |  | {_fmt(symbol, subtotal)} |")
        if tax_rate and tax_rate != 0:
            tax_label = pricing.get("tax_label") or "Tax"
            lines.append(f"| {tax_label} ({tax_rate:g}%) |  |  | {_fmt(symbol, tax_amount)} |")
        lines.append(f"| Total |  |  | {_fmt(symbol, total)} |")
        lines.append("")

        validity = pricing.get("validity_days")
        if validity:
            lines.append(f"This quotation is valid for {validity} days from the date of this email.")

        # Note any items we could not price.
        missing = [li["description"] for li in line_items if not li["found"]]
        if missing:
            lines.append(
                "Pricing for the following will be confirmed shortly: "
                + ", ".join(missing) + "."
            )

        terms = (pricing.get("terms") or "").strip()
        if terms:
            lines.append(terms)

        lines.append("")
        lines.append(closing)
        lines.append("")
        lines.append(f"{agent_display_name()}, {company}")

        return "\n".join(lines)
