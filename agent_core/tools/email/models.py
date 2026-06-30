from dataclasses import dataclass
from typing import Optional
from pydantic import BaseModel, Field

@dataclass
class Email:

    id: str
    subject: str
    sender: str
    sender_name: str
    body: str
    body_preview: str
    received_time: str
    importance: str
    has_attachments: bool
    is_read: bool
    conversation_id: str


@dataclass
class EmailDecision:

    category: str
    priority: str
    summary: str

    requires_reply: bool
    requires_meeting: bool
    requires_rag: bool

    confidence: float

class MeetingDetails(BaseModel):
    meeting_date: Optional[str] = None
    meeting_time: Optional[str] = None
    duration_minutes: int = 30
    company_name: Optional[str] = None
    person_name: Optional[str] = None
    attendees: list[str] = Field(default_factory=list)
    purpose: Optional[str] = None
    confidence: float

class EmailReply(BaseModel):
    subject: str
    body: str