"""
agent_bridge.py
================
The ONLY place where Django talks to the original agent_core code.
Nothing in agent_core's logic is changed — we only call it, and persist its
results into Django models so the UI has something to render.
"""

import traceback
from pathlib import Path
from datetime import datetime, timezone as dt_timezone

from django.conf import settings
from django.utils import timezone as dj_timezone

AGENT_CORE_DIR = Path(settings.AGENT_CORE_DIR)


# ---------------------------------------------------------------------------
# Microsoft / Outlook authentication
# ---------------------------------------------------------------------------

def _auth():
    from tools.outlook.auth import auth_instance
    return auth_instance


def is_outlook_logged_in():
    try:
        return _auth().is_logged_in()
    except Exception:
        return False


def begin_ms_login(redirect_uri):
    """Returns (flow_dict, auth_url) — flow_dict must be stashed in the session."""
    flow = _auth().get_auth_code_flow(redirect_uri)
    return flow, flow["auth_uri"]


def complete_ms_login(flow, query_params):
    """query_params = request.GET (the Microsoft redirect query string)."""
    result = _auth().complete_auth_code_flow(flow, query_params)
    if "access_token" not in result:
        raise Exception(result.get("error_description", str(result)))
    return result


def get_current_ms_profile():
    """Calls Graph /me to get the signed-in user's display name + email."""
    from tools.outlook.graph import GraphClient
    graph = GraphClient()
    me = graph.get("/me", params={"$select": "displayName,mail,userPrincipalName"})
    return {
        "name": me.get("displayName", "Outlook User"),
        "email": me.get("mail") or me.get("userPrincipalName", ""),
    }


def logout_outlook():
    _auth().logout()


# ---------------------------------------------------------------------------
# Conversation / customer memory (Django-backed)
# ---------------------------------------------------------------------------

def _get_or_create_conversation(email_address, name=""):
    from core.models import Conversation
    convo, created = Conversation.objects.get_or_create(
        customer_email=email_address.lower(),
        defaults={"customer_name": name or "Unknown"},
    )
    if name and convo.customer_name in ("Unknown", "") and name != convo.customer_name:
        convo.customer_name = name
        convo.save(update_fields=["customer_name"])
    return convo


def log_activity(message, level="info", source="agent"):
    from core.models import ActivityLog
    ActivityLog.objects.create(message=message, level=level, source=source)


def record_message(convo, direction, subject, body, category=""):
    from core.models import Message
    Message.objects.create(
        conversation=convo, direction=direction, subject=subject or "",
        body=body or "", category=category or "",
    )
    convo.last_subject = subject or convo.last_subject
    convo.last_category = category or convo.last_category
    convo.message_count = convo.messages.count()
    convo.save()


# ---------------------------------------------------------------------------
# Inbox
# ---------------------------------------------------------------------------

def fetch_unread_preview(top=15):
    """Read-only: list unread emails with AI classification, WITHOUT acting on them."""
    from tools.outlook.read_mail import OutlookMailReader
    from tools.email.classifier import EmailClassifier

    reader = OutlookMailReader()
    emails = reader.get_unread_emails(top=top)
    classifier = EmailClassifier()

    out = []
    for email in emails:
        try:
            d = classifier.classify(email)
            d = d if isinstance(d, dict) else d.__dict__
        except Exception as e:
            d = {"category": "other", "priority": "medium", "summary": f"(Could not classify: {e})",
                 "requires_meeting": False, "requires_rag": False, "requires_reply": False}
        out.append({"email": email, "decision": d})
    return out


def process_one_cycle():
    """
    Core of the background agent. Fetches unread mail, classifies, and runs
    the SalesAgent pipeline (reply / schedule / RAG answer) exactly like the
    terminal app's InboxMonitor — but persists everything into SQLite.
    Returns a dict summary for logging.
    """
    from tools.outlook.read_mail import OutlookMailReader
    from tools.email.classifier import EmailClassifier
    from services.sales_agent import SalesAgent
    from core.models import ProcessedEmail, AgentRunState

    state = AgentRunState.load()
    reader = OutlookMailReader()
    classifier = EmailClassifier()
    agent = SalesAgent()

    emails = reader.get_unread_emails(top=25)
    processed, meetings, replies, errors = 0, 0, 0, 0

    for email in emails:
        if ProcessedEmail.objects.filter(message_id=email.id).exists():
            continue

        try:
            decision = classifier.classify(email)
            decision = decision if isinstance(decision, dict) else decision.__dict__
        except Exception as e:
            log_activity(f"Classification failed for '{email.subject}': {e}", level="error")
            continue

        convo = _get_or_create_conversation(email.sender, email.sender_name)
        record_message(convo, "in", email.subject, email.body or email.body_preview, decision.get("category", "other"))

        try:
            result = agent.process_email(email)
            success = bool(result.get("success"))
            action = result.get("action") or ("rag_reply_sent" if "answer" in result else "")
            answered = action in ("meeting_scheduled", "general_reply_sent", "rag_reply_sent")

            if action == "meeting_scheduled":
                meetings += 1
            if answered:
                replies += 1
                record_message(convo, "out", f"RE: {email.subject}",
                                result.get("answer", "Reply sent automatically by the AI agent."),
                                decision.get("category", "other"))

        except Exception as e:
            success, action, answered = False, "error", False
            result = {"error": str(e)}
            errors += 1
            log_activity(f"Failed to process '{email.subject}' from {email.sender}: {e}", level="error")

        ProcessedEmail.objects.create(
            message_id=email.id,
            conversation=convo,
            subject=email.subject or "(No subject)",
            sender_email=email.sender,
            sender_name=email.sender_name,
            received_at=_parse_graph_dt(email.received_time) or dj_timezone.now(),
            category=decision.get("category", "other"),
            priority=decision.get("priority", "medium"),
            summary=decision.get("summary", ""),
            requires_meeting=decision.get("requires_meeting", False),
            requires_rag=decision.get("requires_rag", False),
            requires_reply=decision.get("requires_reply", False),
            action_taken=action,
            answered=answered,
            success=success,
            error_message="" if success else str(result.get("error", result.get("message", ""))),
        )
        processed += 1
        log_activity(f"Processed '{email.subject}' from {email.sender_name or email.sender} → {action or 'reviewed'}",
                     level="success" if success else "error")

    state.last_cycle_at = dj_timezone.now()
    state.total_emails_processed += processed
    state.total_meetings_scheduled += meetings
    state.total_replies_sent += replies
    state.save()

    sync_calendar()

    return {"processed": processed, "meetings": meetings, "replies": replies, "errors": errors}


def _parse_graph_dt(value):
    if not value:
        return None
    try:
        v = str(value)
        if "." in v:
            base, frac = v.split(".")
            v = f"{base}.{frac[:6]}"
        if v.endswith("Z"):
            v = v[:-1] + "+00:00"
        dt = datetime.fromisoformat(v)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=dt_timezone.utc)
        return dt
    except Exception:
        return None


def send_custom_email(to, subject, body):
    from services.email_service import EmailService
    EmailService().send_custom_email(recipient=to, subject=subject, body=body)
    log_activity(f"Manual email sent to {to}: '{subject}'", level="success", source="user")


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------

def sync_calendar(top=50):
    from tools.calendar.read_calendar import OutlookCalendarReader
    from core.models import CalendarEventCache

    events = OutlookCalendarReader().get_upcoming_events(top=top)
    seen_ids = []
    for ev in events:
        seen_ids.append(ev.id)
        CalendarEventCache.objects.update_or_create(
            event_id=ev.id,
            defaults=dict(
                subject=ev.subject, start=ev.start, end=ev.end,
                location=ev.location, organizer=ev.organizer, is_all_day=ev.is_all_day,
                join_url=ev.join_url,
            ),
        )
    return CalendarEventCache.objects.filter(event_id__in=seen_ids).order_by("start")


def create_meeting_manually(subject, start, end, attendees, location="Microsoft Teams"):
    from tools.calendar.create_event import OutlookCalendarCreator
    from core.models import CalendarEventCache

    creator = OutlookCalendarCreator()
    event = creator.create_event(
        subject=subject, start=start, end=end, attendees=attendees, location=location,
    )
    join_url = creator.get_join_url(event)
    CalendarEventCache.objects.update_or_create(
        event_id=event.get("id", f"manual-{start.isoformat()}"),
        defaults=dict(subject=subject, start=start, end=end, location=location,
                      organizer="", is_all_day=False, created_by_agent=False, join_url=join_url),
    )
    log_activity(f"Meeting '{subject}' manually scheduled for {start.strftime('%d %b %Y %H:%M')}",
                 level="success", source="user")
    return event


# ---------------------------------------------------------------------------
# Knowledge base
# ---------------------------------------------------------------------------

def rebuild_knowledge_index():
    from tools.rag.loader import KnowledgeLoader
    from tools.rag.splitter import KnowledgeSplitter
    from tools.rag.vector_store import KnowledgeVectorStore

    kb_path = AGENT_CORE_DIR / "knowledge_base"
    vs_path = AGENT_CORE_DIR / "vector_store"

    docs = KnowledgeLoader(knowledge_path=str(kb_path)).load_documents()
    chunks = KnowledgeSplitter().split(docs)
    vs = KnowledgeVectorStore(db_path=str(vs_path))
    vs.create(chunks)
    vs.save()

    from core.models import KnowledgeDocument
    KnowledgeDocument.objects.update(indexed=True)
    log_activity(f"Knowledge base rebuilt — {len(chunks)} chunks indexed from {len(docs)} pages.",
                 level="success", source="knowledge")
    return {"documents": len(docs), "chunks": len(chunks)}


def ask_knowledge_base(question):
    from tools.rag.answer_generator import KnowledgeAnswerGenerator
    gen = KnowledgeAnswerGenerator()
    return gen.answer(question)
