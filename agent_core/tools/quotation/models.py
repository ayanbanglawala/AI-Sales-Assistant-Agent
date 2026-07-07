"""Pydantic models for the quotation pipeline (structured LLM outputs)."""

from typing import List
from pydantic import BaseModel, Field


class RequestedItem(BaseModel):
    """A single product/service the customer wants quoted."""
    product: str
    quantity: int = 1


class RequestedItems(BaseModel):
    items: List[RequestedItem] = Field(default_factory=list)


class PricedItem(BaseModel):
    """A requested item with a unit price resolved from the knowledge base."""
    description: str
    quantity: int = 1
    unit_price: float = 0.0
    found: bool = False


class PricedItems(BaseModel):
    items: List[PricedItem] = Field(default_factory=list)


class QuotationEmailCopy(BaseModel):
    """The personalised prose the model writes around the priced table."""
    subject: str
    intro: str
    closing: str
