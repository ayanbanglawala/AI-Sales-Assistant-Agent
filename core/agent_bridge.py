"""
agent_bridge.py
================
The ONLY place where Django talks to the original agent_core code.
Nothing in agent_core's logic is changed - we only call it, and persist its
results into Django models so the UI has something to render.
"""

import traceback
from pathlib import Path
from datetime import datetime, timedelta, timezone as dt_timezone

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
    """Returns (flow_dict, auth_url) - flow_dict must be stashed in the session."""
    flow = _auth().get_auth_code_flow(redirect_uri)
    return flow, flow["auth_uri"]


def complete_ms_login(flow, query_params):
    """query_params = request.GET (the Microsoft redirect query string)."""
    result = _auth().complete_auth_code_flow(flow, query_params)
    if "access_token" not in result:
        raise Exception(result.get("error_description", str(result)))
    return result


def get_current_ms_profile():
    """Calls Graph /me to get the signed-in user's display name + email, and
    /me/mailboxSettings for their timezone (so the whole app can run in the
    salesperson's own timezone). Timezone falls back to Asia/Kolkata."""
    from tools.outlook.graph import GraphClient
    from core.timezones import to_iana, DEFAULT_TIMEZONE
    graph = GraphClient()
    me = graph.get("/me", params={"$select": "displayName,mail,userPrincipalName"})

    tz = DEFAULT_TIMEZONE
    try:
        mbs = graph.get("/me/mailboxSettings", params={"$select": "timeZone"})
        tz = to_iana(mbs.get("timeZone")) if mbs else DEFAULT_TIMEZONE
    except Exception as e:
        # Missing MailboxSettings.Read consent or a personal account without the
        # endpoint — keep the default rather than failing sign-in.
        log_activity(f"Could not read mailbox timezone, using {tz}: {e}", level="warning")

    return {
        "name": me.get("displayName", "Outlook User"),
        "email": me.get("mail") or me.get("userPrincipalName", ""),
        "timezone": tz,
    }


def set_agent_timezone(tz_name):
    """Persist the agent's timezone on WorkspaceSettings and refresh the JSON
    snapshot agent_core reads, so booking/availability/labels use it right away."""
    from core.models import WorkspaceSettings
    from core.timezones import to_iana

    tz = to_iana(tz_name)
    ws = WorkspaceSettings.load()
    if ws.timezone != tz:
        ws.timezone = tz
        ws.save(update_fields=["timezone"])
    try:
        write_scheduling_config()
    except Exception as e:
        log_activity(f"Could not write scheduling config after tz update: {e}", level="warning")
    return tz


def ensure_workspace_matches_account(signed_in_email):
    """
    This agent only ever represents ONE connected Outlook mailbox at a time.
    If the account that just signed in is DIFFERENT from whichever account
    this workspace's data (inbox, customers, calendar cache, activity log)
    currently belongs to, wipe that stale data first - otherwise the new
    account would see the previous account's emails, conversations and
    meetings mixed in with its own. Signing back in with the SAME account
    keeps its history intact.
    """
    from core.models import AgentRunState

    state = AgentRunState.load()
    signed_in_email = (signed_in_email or "").strip().lower()
    previous_email = (state.connected_account_email or "").strip().lower()

    if previous_email and signed_in_email and previous_email != signed_in_email:
        reset_workspace_data(reason=f"switched from {previous_email} to {signed_in_email}")

    state = AgentRunState.load()
    state.connected_account_email = signed_in_email
    state.save(update_fields=["connected_account_email"])


def reset_workspace_data(reason=""):
    """Wipes every mailbox-scoped table (NOT the knowledge base - those PDFs
    are company-wide assets, not tied to a particular Outlook account)."""
    from core.models import ProcessedEmail, Conversation, Message, CalendarEventCache, ActivityLog, AgentRunState, EmailDraft, MeetingRequest, Quotation

    ProcessedEmail.objects.all().delete()
    Message.objects.all().delete()
    Conversation.objects.all().delete()
    CalendarEventCache.objects.all().delete()
    ActivityLog.objects.all().delete()
    EmailDraft.objects.all().delete()
    MeetingRequest.objects.all().delete()
    Quotation.objects.all().delete()

    state = AgentRunState.load()
    state.is_running = False
    state.started_at = None
    state.last_cycle_at = None
    state.last_error = ""
    state.total_emails_processed = 0
    state.total_meetings_scheduled = 0
    state.total_replies_sent = 0
    state.total_drafts_pending = 0
    state.total_quotations_pending = 0
    state.save()

    log_activity(f"Workspace reset for a new Outlook account{f' ({reason})' if reason else ''}.",
                 level="warning", source="auth")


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
    the SalesAgent pipeline (reply / schedule / RAG answer). Replies below
    the AUTO_SEND_CONFIDENCE_THRESHOLD are saved as drafts for human approval
    instead of being sent immediately. All results are persisted to SQLite.
    """
    from django.conf import settings as dj_settings
    from tools.outlook.read_mail import OutlookMailReader
    from tools.email.classifier import EmailClassifier
    from services.sales_agent import SalesAgent
    from core.models import ProcessedEmail, AgentRunState, EmailDraft

    AUTO_THRESHOLD = getattr(dj_settings, "AUTO_SEND_CONFIDENCE_THRESHOLD", 0.90)

    state = AgentRunState.load()
    reader = OutlookMailReader()
    classifier = EmailClassifier()
    agent = SalesAgent()

    emails = reader.get_unread_emails(top=25)
    processed, meetings, replies, errors, drafts_created, quotations_created = 0, 0, 0, 0, 0, 0

    for email in emails:
        if ProcessedEmail.objects.filter(message_id=email.id).exists():
            continue

        try:
            decision = classifier.classify(email)
            decision = decision if isinstance(decision, dict) else decision.__dict__
        except Exception as e:
            log_activity(f"Classification failed for '{email.subject}': {e}", level="error")
            continue

        confidence = float(decision.get("confidence", 1.0))
        convo = _get_or_create_conversation(email.sender, email.sender_name)
        record_message(convo, "in", email.subject, email.body or email.body_preview, decision.get("category", "other"))

        # Track knowledge questions for CRM
        if decision.get("requires_rag"):
            convo.knowledge_questions = (convo.knowledge_questions or 0) + 1
            convo.save(update_fields=["knowledge_questions"])

        action, answered, success = "", False, True
        result = {}

        # ----------------------------------------------------------------
        # Routing logic:
        #   meeting request  → auto-schedule (time-sensitive), always auto-sent
        #   RAG/knowledge    → auto-reply if classifier confidence >= threshold,
        #                       else draft
        #   general email    → reply is generated first, then the reply
        #                       generator's OWN confidence (how safe/generic the
        #                       reply is, since there's no knowledge-base grounding)
        #                       is checked against the same threshold. High
        #                       confidence → auto-send. Low confidence (anything
        #                       with specific facts/claims/uncertainty) → draft
        #                       for human approval.
        # ----------------------------------------------------------------
        is_meeting  = decision.get("requires_meeting", False)
        is_rag      = decision.get("requires_rag", False)
        is_general  = decision.get("requires_reply", False) and not is_meeting and not is_rag

        # ----------------------------------------------------------------
        # Meeting negotiation (multi-turn). Also triggers when we are waiting
        # for THIS customer to choose from slots we already offered, even if
        # the classifier didn't tag this particular reply as a meeting request.
        # ----------------------------------------------------------------
        from core.models import MeetingRequest as _MR
        _awaiting = _MR.objects.filter(
            customer_email=email.sender.lower(), status="awaiting_selection"
        ).exists()
        if is_meeting or _awaiting:
            try:
                mres = _handle_meeting(email, convo, decision)
            except Exception as e:
                errors += 1
                log_activity(f"Meeting handling failed for '{email.subject}': {e}", level="error")
                continue
            if mres is not None:
                if mres.get("meetings"):
                    meetings += 1
                if mres.get("replies"):
                    replies += 1
                processed += 1
                convo.recalculate_lead_status()
                continue
            # Not actually about the meeting → fall back to normal routing.
            is_meeting = False

        # ----------------------------------------------------------------
        # Quotation request → build an itemised, priced quotation and hold
        # it for the salesperson to review. NEVER auto-send a quotation.
        # ----------------------------------------------------------------
        is_quotation = decision.get("requires_quotation", False) and not is_meeting
        if is_quotation:
            try:
                handled = _handle_quotation(email, convo, decision)
            except Exception as e:
                errors += 1
                log_activity(f"Quotation generation failed for '{email.subject}': {e}", level="error")
                continue
            if handled:
                quotations_created += 1
                processed += 1
                convo.recalculate_lead_status()
                continue
            # No quotable items were found (it was really a general pricing
            # question) → fall through to the knowledge-base answer path.
            is_rag = True
            is_general = False

        # For RAG we can decide draft-vs-send from the classifier confidence alone
        # (no reply needs to be generated yet). For general emails we need to
        # generate the reply first, since ITS confidence is what decides routing.
        general_reply = None
        if is_general:
            try:
                from tools.email.reply_generator import ReplyGenerator
                general_reply = ReplyGenerator().generate_general_reply(email)
                # This is the reply's own safety confidence, not the classifier's
                # category confidence - use it (falls back to classifier confidence
                # if the model didn't return one for some reason).
                confidence = float(getattr(general_reply, "confidence", confidence) or confidence)
            except Exception as e:
                errors += 1
                log_activity(f"Reply generation failed for '{email.subject}': {e}", level="error")
                continue

        should_draft = (
            (is_general and confidence < AUTO_THRESHOLD) or   # low-confidence general → draft
            (is_rag and confidence < AUTO_THRESHOLD)          # low-confidence RAG → draft
        )

        if should_draft:
            try:
                from tools.rag.answer_generator import KnowledgeAnswerGenerator
                if is_general:
                    reply = general_reply
                else:
                    from tools.email.reply_generator import ReplyGenerator
                    kb_result = KnowledgeAnswerGenerator().answer(email.body or email.body_preview)
                    reply = ReplyGenerator().generate_faq_reply(email, kb_result["answer"])

                pe = ProcessedEmail.objects.create(
                    message_id=email.id, conversation=convo,
                    subject=email.subject or "(No subject)",
                    sender_email=email.sender, sender_name=email.sender_name,
                    received_at=_parse_graph_dt(email.received_time) or dj_timezone.now(),
                    category=decision.get("category", "other"),
                    priority=decision.get("priority", "medium"),
                    summary=decision.get("summary", ""),
                    confidence=confidence,
                    requires_meeting=False,
                    requires_rag=is_rag,
                    requires_reply=True,
                    action_taken="draft_pending",
                    answered=False,
                    success=True,
                )
                EmailDraft.objects.create(
                    processed_email=pe,
                    to_address=email.sender,
                    subject=reply.subject,
                    body=reply.body,
                    confidence=confidence,
                    status="pending",
                )
                drafts_created += 1
                processed += 1
                log_activity(
                    f"Draft created for '{email.subject}' from {email.sender_name or email.sender} "
                    f"(confidence {confidence:.0%} < threshold) - awaiting your review in Drafts.",
                    level="warning",
                )
                convo.recalculate_lead_status()
            except Exception as e:
                errors += 1
                log_activity(f"Draft generation failed for '{email.subject}': {e}", level="error")
            continue

        # ----------------------------------------------------------------
        # Auto-send path: it's a meeting request, or confidence is high
        # enough (RAG or general).
        # ----------------------------------------------------------------
        try:
            if is_general and general_reply is not None:
                # Reuse the reply we already generated above (and already
                # confidence-checked) instead of asking SalesAgent to
                # classify + generate it again from scratch.
                from services.email_service import EmailService
                from tools.outlook.mail_actions import OutlookMailActions
                EmailService().send_custom_email(
                    recipient=email.sender,
                    subject=general_reply.subject,
                    body=general_reply.body,
                )
                OutlookMailActions().mark_as_read(email.id)
                result = {"success": True, "action": "general_reply_sent"}
            else:
                result = agent.process_email(email)
            success = bool(result.get("success"))
            action = result.get("action") or ("rag_reply_sent" if "answer" in result else "")
            answered = action in ("meeting_scheduled", "general_reply_sent", "rag_reply_sent", "past_time_reply_sent")

            if action == "meeting_scheduled":
                meetings += 1
                convo.meetings_count = (convo.meetings_count or 0) + 1
                convo.save(update_fields=["meetings_count"])
                join_url = result.get("join_url", "")
                if join_url:
                    kind = "Teams" if "teams.microsoft.com" in join_url else "Google Meet"
                    log_activity(f"Meeting scheduled for '{email.subject}' with a {kind} link sent to {email.sender}.",
                                 level="success")
                else:
                    log_activity(
                        f"Meeting scheduled for '{email.subject}', but no video link could be "
                        "attached - run 'python setup_google_meet.py' once from agent_core/ to "
                        "enable automatic Google Meet links.",
                        level="warning",
                    )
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
            message_id=email.id, conversation=convo,
            subject=email.subject or "(No subject)",
            sender_email=email.sender, sender_name=email.sender_name,
            received_at=_parse_graph_dt(email.received_time) or dj_timezone.now(),
            category=decision.get("category", "other"),
            priority=decision.get("priority", "medium"),
            summary=decision.get("summary", ""),
            confidence=confidence,
            requires_meeting=decision.get("requires_meeting", False),
            requires_rag=decision.get("requires_rag", False),
            requires_reply=decision.get("requires_reply", False),
            action_taken=action, answered=answered, success=success,
            error_message="" if success else str(result.get("error", result.get("message", ""))),
        )
        processed += 1
        log_activity(f"Processed '{email.subject}' from {email.sender_name or email.sender} → {action or 'reviewed'}",
                     level="success" if success else "error")
        convo.recalculate_lead_status()

    state.last_cycle_at = dj_timezone.now()
    state.total_emails_processed += processed
    state.total_meetings_scheduled += meetings
    state.total_replies_sent += replies
    state.total_drafts_pending = EmailDraft.objects.filter(status="pending").count()
    from core.models import Quotation as _Quotation
    state.total_quotations_pending = _Quotation.objects.filter(status="pending").count()
    state.save()

    try:
        sync_calendar()
    except Exception as e:
        # Never let a slow/failing calendar sync (e.g. Graph 429 or timeout)
        # block the next cycle from being scheduled on time.
        log_activity(f"Calendar sync failed during cycle: {e}", level="warning")

    return {"processed": processed, "meetings": meetings, "replies": replies,
            "errors": errors, "drafts": drafts_created, "quotations": quotations_created}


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

def _agent_tz():
    """The agent's configured timezone as a pytz tzinfo (default Asia/Kolkata)."""
    import pytz
    from core.models import WorkspaceSettings
    try:
        return pytz.timezone(WorkspaceSettings.load().timezone or "Asia/Kolkata")
    except Exception:
        return pytz.timezone("Asia/Kolkata")


def _aware(dt):
    """Ensure a datetime is timezone-aware in the agent's timezone.
    Microsoft Graph returns datetimes in the timezone we request via the
    ``Prefer: outlook.timezone`` header (the agent's timezone), but they come
    back as naive Python objects after JSON parsing. Django USE_TZ=True requires
    every stored datetime to be timezone-aware. This helper converts naive ones
    cleanly using the same timezone the agent books in."""
    if dt is None:
        return dt
    from django.utils.timezone import is_aware, make_aware
    if is_aware(dt):
        return dt
    return make_aware(dt, _agent_tz())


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
                subject=ev.subject,
                start=_aware(ev.start),
                end=_aware(ev.end),
                location=ev.location,
                organizer=ev.organizer,
                is_all_day=ev.is_all_day,
                join_url=ev.join_url,
            ),
        )
    return CalendarEventCache.objects.filter(event_id__in=seen_ids).order_by("start")


def create_meeting_manually(subject, start, end, attendees, location="Online Meeting"):
    from tools.calendar.create_event import OutlookCalendarCreator
    from core.models import CalendarEventCache

    creator = OutlookCalendarCreator()
    event = creator.create_event(
        subject=subject, start=start, end=end, attendees=attendees, location=location,
    )
    join_url = creator.get_join_url(event)
    CalendarEventCache.objects.update_or_create(
        event_id=event.get("id", f"manual-{start.isoformat()}"),
        defaults=dict(
            subject=subject,
            start=_aware(start),
            end=_aware(end),
            location=location,
            organizer="",
            is_all_day=False,
            created_by_agent=False,
            join_url=join_url,
        ),
    )
    log_activity(f"Meeting '{subject}' manually scheduled for {start.strftime('%d %b %Y %H:%M')}",
                 level="success", source="user")
    return event


# ---------------------------------------------------------------------------
# Scheduling settings snapshot (working hours / days / holidays)
# ---------------------------------------------------------------------------
# agent_core stays Django-free, so it can't read the WorkspaceSettings table
# directly. Instead we serialise the settings the availability logic needs into
# a small JSON file that tools/calendar/scheduling_config.py reads.

def scheduling_config_path():
    return AGENT_CORE_DIR / "storage" / "scheduling_config.json"


def write_scheduling_config():
    """Snapshot WorkspaceSettings + Holiday rows to the JSON file agent_core reads."""
    import json
    from core.models import WorkspaceSettings, Holiday

    ws = WorkspaceSettings.load()
    holidays = [h.date.isoformat() for h in Holiday.objects.all()]

    def _hhmm(value, fallback):
        """WorkspaceSettings time fields may be a datetime.time (loaded from DB)
        or a plain 'HH:MM' string (in-memory default before a save)."""
        if hasattr(value, "strftime"):
            return value.strftime("%H:%M")
        try:
            hh, mm = str(value).split(":")[:2]
            return f"{int(hh):02d}:{int(mm):02d}"
        except (ValueError, AttributeError):
            return fallback

    data = {
        "work_start": _hhmm(ws.work_start, "09:00"),
        "work_end": _hhmm(ws.work_end, "18:00"),
        "working_days": ws.working_days_list(),
        "holidays": holidays,
        "min_notice_minutes": ws.min_notice_minutes,
        "slot_granularity_minutes": ws.slot_granularity_minutes,
        "proposal_count": ws.proposal_count,
        "slot_search_days": ws.slot_search_days,
        "timezone": ws.timezone or "Asia/Kolkata",
    }

    path = scheduling_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
    return data


def ensure_scheduling_config():
    """Write the config file once if it does not yet exist (first run)."""
    if not scheduling_config_path().exists():
        try:
            write_scheduling_config()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Draft approval workflow
# ---------------------------------------------------------------------------

def approve_draft(draft_id, notes=""):
    """Approve a pending draft and send it immediately."""
    from core.models import EmailDraft
    from django.utils import timezone as tz
    from services.email_service import EmailService

    draft = EmailDraft.objects.get(pk=draft_id)
    EmailService().send_custom_email(draft.to_address, draft.subject, draft.body)
    draft.status = "sent"
    draft.notes = notes
    draft.reviewed_at = tz.now()
    draft.save()
    draft.processed_email.answered = True
    draft.processed_email.action_taken = "draft_approved_sent"
    draft.processed_email.save(update_fields=["answered", "action_taken"])
    log_activity(f"Draft approved and sent to {draft.to_address}: '{draft.subject}'", level="success", source="user")
    # Update pending count
    from core.models import AgentRunState as _ARS; state = _ARS.load()
    state.total_drafts_pending = EmailDraft.objects.filter(status="pending").count()
    state.save(update_fields=["total_drafts_pending"])


def reject_draft(draft_id, notes=""):
    """Reject a pending draft - marks as rejected, no email sent."""
    from core.models import EmailDraft
    from django.utils import timezone as tz

    draft = EmailDraft.objects.get(pk=draft_id)
    draft.status = "rejected"
    draft.notes = notes
    draft.reviewed_at = tz.now()
    draft.save()
    draft.processed_email.action_taken = "draft_rejected"
    draft.processed_email.save(update_fields=["action_taken"])
    log_activity(f"Draft rejected for '{draft.subject}'", level="warning", source="user")
    from core.models import AgentRunState as _ARS; state = _ARS.load()
    state.total_drafts_pending = EmailDraft.objects.filter(status="pending").count()
    state.save(update_fields=["total_drafts_pending"])


# ---------------------------------------------------------------------------
# Quotation workflow  (generate → hold for review → approve/send or reject)
# ---------------------------------------------------------------------------
# A quotation is NEVER emailed automatically. The agent builds an itemised,
# priced quotation from the customer's request + the company knowledge base and
# stores it as a pending Quotation. The salesperson reviews (and may edit) it on
# the Quotations page, then approves it to send or rejects it.

def _workspace_pricing():
    """Read the salesperson's quotation settings (currency / tax / validity /
    terms) so the quotation numbers match the company's configuration."""
    from core.models import WorkspaceSettings
    ws = WorkspaceSettings.load()
    return {
        "currency_symbol": ws.currency_symbol,
        "tax_label": ws.tax_label,
        "tax_rate": ws.tax_rate,
        "validity_days": ws.quotation_validity_days,
        "terms": ws.quotation_terms,
    }


def _refresh_quotation_count():
    from core.models import AgentRunState, Quotation
    state = AgentRunState.load()
    state.total_quotations_pending = Quotation.objects.filter(status="pending").count()
    state.save(update_fields=["total_quotations_pending"])


def _handle_quotation(email, convo, decision):
    """Build a quotation for a pricing request and store it PENDING for review.

    Returns True if a quotation was created, False if the email contained no
    quotable line items (caller then falls back to a normal pricing answer).
    Nothing is emailed here.
    """
    from core.models import ProcessedEmail, Quotation
    from services.quotation_service import QuotationService
    from tools.outlook.mail_actions import OutlookMailActions

    result = QuotationService().build(email, pricing=_workspace_pricing())
    if not result.get("success"):
        return False

    pe = ProcessedEmail.objects.create(
        message_id=email.id, conversation=convo,
        subject=email.subject or "(No subject)",
        sender_email=email.sender, sender_name=email.sender_name,
        received_at=_parse_graph_dt(email.received_time) or dj_timezone.now(),
        category="quotation",
        priority=decision.get("priority", "medium"),
        summary=decision.get("summary", ""),
        confidence=float(decision.get("confidence", 1.0)),
        requires_quotation=True,
        requires_reply=True,
        action_taken="quotation_pending",
        answered=False,
        success=True,
    )

    Quotation.objects.create(
        processed_email=pe,
        conversation=convo,
        to_address=email.sender,
        customer_name=email.sender_name or "",
        subject=result["subject"],
        body=result["body"],
        line_items=result["line_items"],
        currency_symbol=result["currency_symbol"],
        subtotal=result["subtotal"],
        tax_rate=result["tax_rate"],
        tax_amount=result["tax_amount"],
        total=result["total"],
        status="pending",
    )

    # The agent has now handled this email (a quotation is waiting for review),
    # so clear it from the unread inbox — same behaviour as the meeting and
    # general-reply branches.
    try:
        OutlookMailActions().mark_as_read(email.id)
    except Exception:
        pass

    missing = result.get("missing_prices") or []
    note = (" Some items still need pricing: " + ", ".join(missing) + ".") if missing else ""
    log_activity(
        f"Quotation drafted for '{email.subject}' from {email.sender_name or email.sender} "
        f"— total {result['currency_symbol']}{result['total']:,.2f}, awaiting your review.{note}",
        level="warning", source="quotation",
    )
    _refresh_quotation_count()
    return True


def approve_quotation(quotation_id, notes=""):
    """Approve a pending quotation and email it to the customer."""
    from core.models import Quotation
    from django.utils import timezone as tz
    from services.email_service import EmailService

    q = Quotation.objects.get(pk=quotation_id)
    EmailService().send_custom_email(q.to_address, q.subject, q.body)
    q.status = "sent"
    q.notes = notes
    q.reviewed_at = tz.now()
    q.save()

    q.processed_email.answered = True
    q.processed_email.action_taken = "quotation_approved_sent"
    q.processed_email.save(update_fields=["answered", "action_taken"])

    if q.conversation:
        record_message(q.conversation, "out", f"RE: {q.subject}", q.body, "quotation")

    log_activity(f"Quotation approved and sent to {q.to_address}: '{q.subject}'",
                 level="success", source="user")
    _refresh_quotation_count()


def reject_quotation(quotation_id, notes=""):
    """Reject a pending quotation - marks it rejected, no email sent."""
    from core.models import Quotation
    from django.utils import timezone as tz

    q = Quotation.objects.get(pk=quotation_id)
    q.status = "rejected"
    q.notes = notes
    q.reviewed_at = tz.now()
    q.save()
    q.processed_email.action_taken = "quotation_rejected"
    q.processed_email.save(update_fields=["action_taken"])
    log_activity(f"Quotation rejected for '{q.subject}'", level="warning", source="user")
    _refresh_quotation_count()


# ---------------------------------------------------------------------------
# Meeting negotiation (multi-turn)
# ---------------------------------------------------------------------------
# Instead of silently auto-booking the next free slot, the agent:
#   1. When the requested time is missing / in the past / already booked / on a
#      holiday or non-working day / outside working hours → PROPOSES a few
#      available slots and records a MeetingRequest (awaiting_selection).
#   2. When the customer replies choosing one of those slots → BOOKS it, sends
#      the confirmation + join link, and updates the calendar.
#   3. When the customer names a specific, valid, free time up front → books it
#      directly.

_MEETING_REASON_TEXT = {
    "no_time": "you did not mention a specific time",
    "past": "the time you suggested has already passed",
    "busy": "the time you requested is already booked",
    "non_working": "the day you suggested falls outside our working days",
    "outside_hours": "the time you suggested is outside our working hours",
}


def _format_slot(dt):
    """Human-readable slot label with the agent's timezone, e.g.
    'Monday, 07 Jul 2026 at 09:00 AM IST'."""
    from tools.calendar.scheduling_config import agent_tz_label
    label = agent_tz_label()
    base = dt.strftime("%A, %d %b %Y at %I:%M %p")
    return f"{base} {label}".rstrip()


def _parse_iso_naive(iso):
    try:
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        return dt
    except Exception:
        return None


def _create_meeting_processed_email(email, convo, decision, action):
    from core.models import ProcessedEmail
    return ProcessedEmail.objects.create(
        message_id=email.id, conversation=convo,
        subject=email.subject or "(No subject)",
        sender_email=email.sender, sender_name=email.sender_name,
        received_at=_parse_graph_dt(email.received_time) or dj_timezone.now(),
        category="meeting_request",
        priority=decision.get("priority", "medium"),
        summary=decision.get("summary", ""),
        confidence=float(decision.get("confidence", 1.0)),
        requires_meeting=True,
        requires_reply=True,
        action_taken=action,
        answered=True,
        success=True,
    )


def _finalize_booking(email, convo, decision, booking, open_mr):
    """Send confirmation + join link, cache the event, mark the MeetingRequest
    scheduled, and record everything."""
    from core.models import MeetingRequest, CalendarEventCache
    from tools.email.reply_generator import ReplyGenerator
    from services.email_service import EmailService
    from tools.outlook.mail_actions import OutlookMailActions

    start = booking["meeting_start"]
    end = booking["meeting_end"]
    join_url = booking.get("join_url") or ""
    event = booking.get("event") or {}

    reply = ReplyGenerator().generate_meeting_confirmation(email, start, end)
    if join_url:
        reply.body = f"{reply.body}\n\nJoin the meeting:\n{join_url}"
    EmailService().send_custom_email(email.sender, reply.subject, reply.body)
    try:
        OutlookMailActions().mark_as_read(email.id)
    except Exception:
        pass

    try:
        CalendarEventCache.objects.update_or_create(
            event_id=event.get("id", f"agent-{start.isoformat()}"),
            defaults=dict(
                subject=email.subject, start=_aware(start), end=_aware(end),
                location="Online Meeting", organizer="", is_all_day=False,
                created_by_agent=True, join_url=join_url,
            ),
        )
    except Exception as e:
        # The event WAS created in Outlook (create_event succeeded); only the
        # local cache upsert failed. Log it and pull a fresh sync so the event
        # still shows up on the dashboard calendar instead of silently vanishing.
        log_activity(f"Meeting cached-write failed, re-syncing calendar: {e}", level="warning")
        try:
            sync_calendar()
        except Exception:
            pass

    mr = open_mr or MeetingRequest(customer_email=email.sender.lower())
    mr.conversation = convo
    mr.status = "scheduled"
    mr.scheduled_event_id = event.get("id", "")
    mr.scheduled_start = _aware(start)
    mr.join_url = join_url
    mr.duration_minutes = int((end - start).total_seconds() // 60) or 30
    mr.save()

    _create_meeting_processed_email(email, convo, decision, "meeting_scheduled")
    convo.meetings_count = (convo.meetings_count or 0) + 1
    convo.save(update_fields=["meetings_count"])
    record_message(convo, "out", f"RE: {email.subject}", reply.body, "meeting_request")

    kind = "Teams" if "teams.microsoft.com" in join_url else ("Google Meet" if join_url else "")
    if join_url:
        log_activity(
            f"Meeting booked for {email.sender_name or email.sender} on "
            f"{_format_slot(start)} — {kind} link sent.",
            level="success", source="agent",
        )
    else:
        log_activity(
            f"Meeting booked for {email.sender_name or email.sender} on "
            f"{_format_slot(start)}, but no video link could be attached.",
            level="warning", source="agent",
        )
    return {"action": "meeting_scheduled", "success": True, "meetings": 1, "replies": 1,
            "join_url": join_url}


def _propose_and_wait(email, convo, decision, scheduler, reason, slots=None,
                      duration=30, from_mr=None):
    """Offer available slots and record a MeetingRequest awaiting the customer's
    choice. Sends the proposal email."""
    from core.models import MeetingRequest
    from tools.email.reply_generator import ReplyGenerator
    from services.email_service import EmailService
    from tools.outlook.mail_actions import OutlookMailActions
    from tools.calendar.scheduling_config import load_config

    if slots is None:
        from tools.calendar.scheduling_config import agent_now
        cfg = load_config()
        slots = scheduler.availability.find_next_available_slots(
            start_date=agent_now().date().isoformat(),
            duration=duration,
            count=cfg.get("proposal_count", 3),
            max_days=cfg.get("slot_search_days", 14),
        )

    reason_text = _MEETING_REASON_TEXT.get(reason, "we would like to find a suitable time")

    if not slots:
        # Nothing free in the search window — ask them to suggest a time.
        from tools.email.name_helpers import sender_first_name
        subject = f"RE: {email.subject}" if email.subject else "Scheduling our meeting"
        body = (
            f"Hello {sender_first_name(email.sender_name)},\n\n"
            f"Thank you for your email. I would love to set up a meeting; however "
            f"{reason_text}, and I could not find an open slot in the next couple of "
            "weeks. Could you let me know a day and time that works well for you? I will "
            "do my best to accommodate it and send you a calendar invite with the joining "
            "link right away.\n\n"
            "Looking forward to speaking with you."
        )
        EmailService().send_custom_email(email.sender, subject, body)
        try:
            OutlookMailActions().mark_as_read(email.id)
        except Exception:
            pass
        _create_meeting_processed_email(email, convo, decision, "meeting_awaiting_time")
        record_message(convo, "out", subject, body, "meeting_request")
        log_activity(f"Asked {email.sender_name or email.sender} to suggest a meeting time "
                     "(no free slots available).", level="warning", source="agent")
        return {"action": "meeting_awaiting_time", "success": True, "meetings": 0, "replies": 1}

    options = "\n".join(_format_slot(s) for (s, e) in slots)
    reply = ReplyGenerator().generate_slot_proposal(email, reason_text, options)
    EmailService().send_custom_email(email.sender, reply.subject, reply.body)
    try:
        OutlookMailActions().mark_as_read(email.id)
    except Exception:
        pass

    mr = from_mr or MeetingRequest(customer_email=email.sender.lower())
    mr.conversation = convo
    mr.status = "awaiting_selection"
    mr.proposed_slots = [s.isoformat() for (s, e) in slots]
    mr.duration_minutes = duration
    mr.save()

    _create_meeting_processed_email(email, convo, decision, "meeting_slots_proposed")
    record_message(convo, "out", reply.subject, reply.body, "meeting_request")
    log_activity(
        f"Proposed {len(slots)} meeting slot(s) to {email.sender_name or email.sender} "
        f"({reason_text}) — awaiting their choice.",
        level="info", source="agent",
    )
    return {"action": "meeting_slots_proposed", "success": True, "meetings": 0, "replies": 1}


def _handle_meeting(email, convo, decision):
    """Drive the multi-turn meeting flow for one inbound email.

    Returns a summary dict, or None if the email turned out NOT to be about the
    meeting (so the caller can fall back to normal routing)."""
    from core.models import MeetingRequest
    from services.meeting_scheduler import MeetingScheduler
    from tools.email.slot_selection import SlotSelector

    is_meeting_flag = decision.get("requires_meeting", False)
    scheduler = MeetingScheduler()
    body_text = email.body or email.body_preview

    open_mr = (MeetingRequest.objects
               .filter(customer_email=email.sender.lower(), status="awaiting_selection")
               .order_by("-updated_at").first())

    # --- 1) We're waiting for the customer to pick one of the offered slots. ---
    if open_mr and open_mr.proposed_slots:
        labels = []
        starts = []
        for iso in open_mr.proposed_slots:
            dt = _parse_iso_naive(iso)
            if dt:
                starts.append(dt)
                labels.append(_format_slot(dt))

        idx = SlotSelector().select(body_text, labels) if labels else 0
        duration = open_mr.duration_minutes or 30

        if idx:
            chosen_start = starts[idx - 1]
            # Re-check the chosen slot is still free at booking time.
            still_free = scheduler.availability.is_slot_available(
                date=chosen_start.strftime("%Y-%m-%d"),
                start_time=chosen_start.strftime("%H:%M"),
                duration=duration,
            )
            if still_free:
                booking = scheduler.book_slot(email, chosen_start, duration)
                return _finalize_booking(email, convo, decision, booking, open_mr)
            # Their pick gets taken in the meantime → propose afresh.
            return _propose_and_wait(email, convo, decision, scheduler,
                                     reason="busy", duration=duration, from_mr=open_mr)

        # No clear pick. Did they instead name a brand-new time?
        outcome = scheduler.evaluate(email)
        if outcome["status"] == "book":
            booking = scheduler.book_slot(email, outcome["start"], outcome["duration"])
            return _finalize_booking(email, convo, decision, booking, open_mr)
        if outcome["status"] == "propose" and outcome["reason"] != "no_time":
            return _propose_and_wait(email, convo, decision, scheduler,
                                     reason=outcome["reason"], slots=outcome["slots"],
                                     duration=outcome["duration"], from_mr=open_mr)
        # Reply neither picks a slot nor names a new time. If they still clearly
        # want a meeting, re-offer; otherwise it's an unrelated email → fall back.
        if is_meeting_flag:
            return _propose_and_wait(email, convo, decision, scheduler,
                                     reason="no_time", duration=duration, from_mr=open_mr)
        return None

    # --- 2) Fresh evaluation (only reached when the classifier flagged it). ---
    outcome = scheduler.evaluate(email)
    if outcome["status"] == "book":
        booking = scheduler.book_slot(email, outcome["start"], outcome["duration"])
        return _finalize_booking(email, convo, decision, booking, None)
    if outcome["status"] == "propose":
        return _propose_and_wait(email, convo, decision, scheduler,
                                 reason=outcome["reason"], slots=outcome["slots"],
                                 duration=outcome["duration"], from_mr=None)
    return None


def delete_knowledge_document(doc_id):
    """Delete a PDF from the knowledge base folder and the DB, then rebuild the index."""
    import os
    from pathlib import Path
    from django.conf import settings as dj_settings
    from core.models import KnowledgeDocument

    doc = KnowledgeDocument.objects.get(pk=doc_id)
    was_internal = doc.doc_type != "brochure"
    # Remove the physical file from its category folder (internal/ or brochures/).
    kb_path = kb_dir_for(doc.doc_type) / doc.filename
    if kb_path.exists():
        os.remove(str(kb_path))
    # Remove the uploaded media file if it exists
    try:
        if doc.file and os.path.exists(doc.file.path):
            os.remove(doc.file.path)
    except Exception:
        pass
    doc.delete()
    log_activity(f"Document deleted: {doc.filename}", level="warning", source="knowledge")
    # Only internal docs live in the vector index, so only rebuild for those.
    if was_internal:
        try:
            rebuild_knowledge_index()
        except Exception as e:
            log_activity(f"Index rebuild after deletion failed: {e}", level="error", source="knowledge")


def get_analytics():
    """Returns all data needed for the Analytics / enhanced Dashboard view."""
    from datetime import timedelta
    from django.utils import timezone as tz
    from core.models import ProcessedEmail, CalendarEventCache, Conversation, EmailDraft, AgentRunState

    now = tz.now()
    today = now.date()

    today_emails = ProcessedEmail.objects.filter(received_at__date=today)
    today_meetings = CalendarEventCache.objects.filter(start__date=today)
    total_emails = ProcessedEmail.objects.count()
    total_answered = ProcessedEmail.objects.filter(answered=True).count()
    pending_drafts = EmailDraft.objects.filter(status="pending").count()
    from django.db.models import Sum as _Sum
    knowledge_questions = Conversation.objects.aggregate(total=_Sum("knowledge_questions"))["total"] or 0

    # Average response time: time between received_at and processed_at
    from django.db.models import Avg, ExpressionWrapper, F, fields
    avg_response = ProcessedEmail.objects.annotate(
        response_time=ExpressionWrapper(F("processed_at") - F("received_at"), output_field=fields.DurationField())
    ).aggregate(avg=Avg("response_time"))["avg"]
    avg_response_minutes = round(avg_response.total_seconds() / 60, 1) if avg_response else 0

    success_rate = round((total_answered / total_emails * 100), 1) if total_emails else 0

    top_customers = Conversation.objects.order_by("-message_count")[:5]
    hot_leads = Conversation.objects.filter(lead_status="hot").order_by("-updated_at")[:5]

    # Category breakdown for chart
    from django.db.models import Count
    categories = list(ProcessedEmail.objects.values("category").annotate(count=Count("id")).order_by("-count"))

    state = AgentRunState.load()

    return {
        "emails_today": today_emails.count(),
        "meetings_today": today_meetings.count(),
        "replies_today": today_emails.filter(answered=True).count(),
        "avg_response_minutes": avg_response_minutes,
        "success_rate": success_rate,
        "knowledge_questions": knowledge_questions,
        "pending_drafts": pending_drafts,
        "top_customers": top_customers,
        "hot_leads": hot_leads,
        "categories": categories,
        "state": state,
    }


# ---------------------------------------------------------------------------
# Knowledge base folder layout
# ---------------------------------------------------------------------------
# knowledge_base/
#   internal/   ← ONLY these PDFs are indexed into FAISS; the agent READS them
#                 to answer product / pricing / policy questions.
#   brochures/  ← shareable collateral the agent ATTACHES to replies. NOT indexed.
#
# Legacy installs kept everything in knowledge_base/company/. If that folder
# still exists and internal/ is empty, we fall back to it so nothing breaks.

def internal_kb_dir():
    return AGENT_CORE_DIR / "knowledge_base" / "internal"


def brochures_dir():
    return AGENT_CORE_DIR / "knowledge_base" / "brochures"


def kb_dir_for(doc_type):
    return brochures_dir() if doc_type == "brochure" else internal_kb_dir()


def rebuild_knowledge_index():
    """Rebuild the FAISS index from the INTERNAL docs only. Brochures are never
    indexed - they are attachments, not answer material."""
    from tools.rag.loader import KnowledgeLoader
    from tools.rag.splitter import KnowledgeSplitter
    from tools.rag.vector_store import KnowledgeVectorStore

    kb_path = internal_kb_dir()
    # Backward-compat: fall back to the old flat folder if internal/ has no PDFs.
    if not kb_path.exists() or not any(kb_path.glob("*.pdf")):
        legacy = AGENT_CORE_DIR / "knowledge_base" / "company"
        if legacy.exists() and any(legacy.glob("*.pdf")):
            kb_path = legacy
    kb_path.mkdir(parents=True, exist_ok=True)
    vs_path = AGENT_CORE_DIR / "vector_store"

    docs = KnowledgeLoader(knowledge_path=str(kb_path)).load_documents()
    chunks = KnowledgeSplitter().split(docs)
    vs = KnowledgeVectorStore(db_path=str(vs_path))
    vs.create(chunks)
    vs.save()

    from core.models import KnowledgeDocument
    # Only internal docs are "indexed"; brochures stay indexed=False by design.
    KnowledgeDocument.objects.filter(doc_type="internal").update(indexed=True)
    log_activity(f"Knowledge base rebuilt - {len(chunks)} chunks indexed from {len(docs)} pages.",
                 level="success", source="knowledge")
    return {"documents": len(docs), "chunks": len(chunks)}


def ask_knowledge_base(question):
    from tools.rag.answer_generator import KnowledgeAnswerGenerator
    gen = KnowledgeAnswerGenerator()
    return gen.answer(question)


# ---------------------------------------------------------------------------
# Brochures  (open collateral the agent attaches to outbound replies)
# ---------------------------------------------------------------------------

def list_brochures():
    """Every brochure on disk, as [{path, name}]. Reads from the brochures/
    folder so it works even before any DB record exists."""
    d = brochures_dir()
    if not d.exists():
        return []
    return [{"path": str(p), "name": p.name} for p in sorted(d.glob("*.pdf"))]


def match_brochures(text, max_files=2):
    """Pick the brochure(s) most relevant to the customer's message.

    Simple, dependency-free keyword scoring against each brochure's filename /
    product keywords. Returns a list of absolute file paths (possibly empty).
    Pricing questions always pull in the pricing guide.
    """
    brochures = list_brochures()
    if not brochures:
        return []

    text_l = (text or "").lower()

    # product / topic keywords → the brochure filename fragment that serves it
    KEYWORDS = {
        "inbox": ["inbox", "email", "reply", "triage", "classify", "auto-reply", "autoreply"],
        "meetingbot": ["meeting", "schedul", "calendar", "book", "appointment", "meetingbot"],
        "insight": ["insight", "analytic", "report", "crm", "lead", "dashboard"],
        "pricing": ["price", "pricing", "cost", "plan", "quote", "how much", "subscription", "trial", "discount"],
    }

    scored = []
    for b in brochures:
        name_l = b["name"].lower()
        score = 0
        for topic, words in KEYWORDS.items():
            if topic in name_l or (topic == "inbox" and "inbox-ai" in name_l):
                score += sum(2 for w in words if w in text_l)
        # A direct product-name hit in the message is a strong signal.
        if "meet" in name_l and any(w in text_l for w in KEYWORDS["meetingbot"]):
            score += 1
        scored.append((score, b["path"], b["name"]))

    # Always include the pricing guide when the message is price-ish.
    price_asked = any(w in text_l for w in KEYWORDS["pricing"])

    scored.sort(key=lambda x: x[0], reverse=True)
    chosen = [path for score, path, name in scored if score > 0][:max_files]

    if price_asked:
        for score, path, name in scored:
            if "pricing" in name.lower() and path not in chosen:
                chosen.insert(0, path)
                break
        chosen = chosen[:max_files]

    return chosen