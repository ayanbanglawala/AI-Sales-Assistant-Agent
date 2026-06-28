from dataclasses import dataclass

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