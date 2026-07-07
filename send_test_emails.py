"""
send_test_emails.py
===================
Test harness for the Nxvora agent WITHOUT needing real mailboxes.

WHY THIS EXISTS
---------------
You cannot make a real email land in your Outlook inbox appearing to be *from*
rahul@example.com unless you actually own that address (SPF/DMARC/spam filters
block spoofed senders). So instead of sending real mail, this script feeds
synthetic Email objects straight into the agent's REAL processing pipeline
(`core.agent_bridge.process_one_cycle`). The agent classifies, routes,
schedules, generates replies, scores confidence, and persists everything to the
database EXACTLY as it would for a real inbox — so the emails show up in your
Inbox / Drafts / Analytics pages just like real ones.

It does this by temporarily swapping the inbox reader so it returns our test
emails instead of calling Microsoft Graph. No agent_core logic is modified.

TWO MODES
---------
  dry-run  (default) : SAFE. Nothing is sent, no calendar events are created,
                       no mail is marked read. The classifier + reply generator
                       + availability logic still run for real, and results are
                       saved to the DB. Outgoing actions are stubbed and printed
                       so you can SEE what *would* have happened (including the
                       time a meeting would be booked at — handy for the
                       past-time / 9 AM bug).

  --live             : Really runs the pipeline: sends replies and (for meeting
                       tests) creates real calendar events. Because the senders
                       are fake, replies are redirected to --reply-to so nothing
                       bounces. Use this to inspect real rendered output
                       (HTML tables, PDF attachments) and real calendar booking.

USAGE
-----
  # List available tests
  python send_test_emails.py --list

  # Dry-run ALL tests (safe, populates the UI, sends nothing)
  python send_test_emails.py

  # Dry-run only specific tests
  python send_test_emails.py --only M2 P1 T2 G2

  # Live run of the meeting tests, replies come to your real inbox
  python send_test_emails.py --only M1 M2 M3 --live --reply-to you@yourreal.com

  # Remove all rows created by this script from the DB
  python send_test_emails.py --clean

Run it from the project root with your virtualenv active. You must be signed in
to Outlook via the web app at least once (the token cache is reused) for any
test that touches the calendar or actually sends.
"""

import os
import sys
import time
import argparse
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# Django bootstrap — importing webui.settings also puts agent_core on sys.path
# ---------------------------------------------------------------------------
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "webui.settings")
import django  # noqa: E402
django.setup()

from tools.email.models import Email  # noqa: E402


# ---------------------------------------------------------------------------
# Dynamic time phrases so time-sensitive tests keep working on any day.
# (datetime.now() is evaluated when YOU run the script.)
# ---------------------------------------------------------------------------
_now = datetime.now()
_two_hours_ago = _now - timedelta(hours=2)
PAST_TIME_TODAY = _two_hours_ago.strftime("%I:%M %p").lstrip("0")   # e.g. "1:15 PM" — guaranteed in the past


# ---------------------------------------------------------------------------
# Test email library. Each entry: (key, sender, sender_name, subject, body).
# 'conv' groups emails into the same thread (same customer) for history tests.
# ---------------------------------------------------------------------------
def _t(key, sender, name, subject, body, conv=None):
    return {"key": key, "sender": sender, "name": name,
            "subject": subject, "body": body, "conv": conv or key}


TESTS = [
    # ---- Meetings ----
    _t("M1", "rahul@example.com", "Rahul Mehta",
       "Request to schedule a product demo",
       "Hi,\n\nI'd like to schedule a 30-minute product demo for tomorrow at 3:00 PM.\n"
       "Could you please confirm if that time works?\n\nBest regards,\nRahul Mehta"),

    _t("M2", "sana@example.com", "Sana Kapoor",
       "Meeting today",
       f"Hello,\n\nCan we do a quick call today at {PAST_TIME_TODAY} to discuss the integration?\n\n"
       "Thanks,\nSana Kapoor  [NOTE: this time is already in the past]"),

    _t("M3", "imran@example.com", "Imran Sheikh",
       "Late night sync",
       "Hi team,\n\nI got free late — can we meet tonight at 11:15 PM?\n\nRegards,\nImran Sheikh"),

    _t("M4", "taleb@example.com", "Taleb Ansari",
       "Kickoff call with the team",
       "Hi,\n\nWe'd like to set up a kickoff call next Wednesday at 11:00 AM.\n"
       "Attendees from our side: Taleb, Ayan and Muzir.\n\nPlease send the invite.\n\nThanks,\nTaleb Ansari"),

    _t("M5", "priya@example.com", "Priya Nair",
       "Available next Monday?",
       "Hello,\n\nAre you available for a 30 minute discussion sometime next Monday?\n"
       "I'm flexible on the time.\n\nBest,\nPriya Nair"),

    # ---- Knowledge base / FAQ ----
    _t("K1", "neha@example.com", "Neha Sharma",
       "Does your platform support integrations?",
       "Hi,\n\nCan you tell me what integrations your platform supports and whether there's an API?\n\nThanks,\nNeha"),

    _t("K2", "arjun@example.com", "Arjun Rao",
       "Refund policy question",
       "Hello,\n\nWhat is your refund and cancellation policy if we change our minds?\n\nRegards,\nArjun"),

    # ---- Pricing → HTML table ----
    _t("P1", "karan@example.com", "Karan Malhotra",
       "What are your pricing plans?",
       "Hi,\n\nCould you share all your pricing plans and what's included in each?\n"
       "A clear side-by-side would be great.\n\nThanks,\nKaran"),

    _t("P2", "fatima@example.com", "Fatima Khan",
       "Pro vs Enterprise",
       "Hello,\n\nCan you compare the Pro and Enterprise plans — price and main differences?\n\nBest,\nFatima"),

    # ---- Trial / quotation ----
    _t("T1", "rohit@example.com", "Rohit Verma",
       "Do you offer a free trial?",
       "Hi,\n\nDo you offer a free trial or free demo before we commit? How long is it and what's included?\n\nThanks,\nRohit"),

    _t("T2", "sunil@example.com", "Sunil Gupta",
       "Request for a quotation",
       "Hello,\n\nPlease send a formal quotation for 25 user licenses of your Pro plan for a 12-month term.\n"
       "We'd also like pricing for onboarding/training if available.\n"
       "Kindly share a PDF we can forward to finance.\n\nRegards,\nSunil Gupta, Procurement, Brightline Pvt Ltd"),

    # ---- General + confidence routing ----
    _t("G1", "meera@example.com", "Meera Iyer",
       "Thank you",
       "Hi,\n\nJust wanted to say thanks for the quick response earlier. Really appreciate it.\n\nCheers,\nMeera"),

    _t("G2", "vikram@example.com", "Vikram Desai",
       "Custom requirement",
       "Hi,\n\nWe have a specific compliance requirement (SOC 2 + data residency in India) and need the exact\n"
       "timeline and cost to enable it for 200 seats. Can you confirm precisely?\n\nRegards,\nVikram"),

    # ---- Conversation history (same sender + thread, sent in order) ----
    _t("C1a", "history-test@example.com", "Taleb",
       "Interested in learning more",
       "Hi,\n\nThis is Taleb. Could you tell me a bit about what your company offers?\n\nThanks,\nTaleb",
       conv="history-thread"),

    _t("C1b", "history-test@example.com", "Taleb",
       "Re: Interested in learning more",
       "Thanks for that. Following up on what you shared — which of those would suit a 10-person startup,\n"
       "and can we set up a call next week to go through it?\n\nTaleb",
       conv="history-thread"),

    # ---- Summarization (length-adaptive) ----
    _t("S1", "longmail@example.com", "Sunil Gupta",
       "Detailed evaluation and multiple questions",
       "Hello Nxvora team,\n\n"
       "I hope this email finds you well. I'm writing on behalf of Brightline Pvt Ltd, where I lead the\n"
       "operations and tooling function. Over the last quarter we've been evaluating AI-assisted sales and\n"
       "support platforms, and yours keeps coming up on our shortlist, so I have a detailed set of questions\n"
       "before we take this to our leadership committee.\n\n"
       "Context on us: we're a 180-person company across three offices (Mumbai, Bangalore, and a small team\n"
       "in Dubai). Sales is ~40 people, support ~25, the rest in product, engineering and operations. We use\n"
       "a patchwork of tools today — a legacy CRM, separate ticketing, and lots of manual email triage — and\n"
       "it's becoming unsustainable as we scale.\n\n"
       "Specific questions:\n"
       "1. Email handling: how does the agent decide auto-reply vs escalate to a human? We're nervous about\n"
       "   wrong info going out automatically, so we want the confidence/approval workflow in detail.\n"
       "2. Knowledge base: we have ~300 internal documents. How are they ingested, how often updated, and how\n"
       "   do you prevent stale answers?\n"
       "3. Meetings: a lot of our inbound is demo requests. Can it schedule into Outlook, handle time zones\n"
       "   across three offices, and avoid double-booking?\n"
       "4. Pricing: we'd need 60-80 seats initially, growing to ~150 within a year. What does pricing look\n"
       "   like at that scale, annual discounts, and is onboarding included or billed separately?\n"
       "5. Security: SOC 2 is required, plus data residency clarity because of the Dubai team.\n"
       "6. Trial: before all this, can we run a 2-4 week pilot with a subset of our sales team?\n\n"
       "I know this is a lot. We're very open to a call where we walk through these together; I can bring our\n"
       "head of sales and someone from security.\n\n"
       "Looking forward to your thoughts, and thank you in advance.\n\n"
       "Warm regards,\nSunil Gupta\nHead of Operations, Brightline Pvt Ltd"),

    _t("S2", "deepak@example.com", "Deepak Joshi",
       "Quick question",
       "Hi,\n\nWe're a small team of 8 and mostly need help automating email replies.\n"
       "Is your Starter plan enough, or would we need Pro?\n\nThanks,\nDeepak"),

    # ---- Edge cases ----
    _t("X1", "spam@example.com", "Prize Bot",
       "CONGRATULATIONS!!! You WON $10,000,000",
       "Click here NOW to claim your prize!!! Send your bank details to verify. Limited time only!!!"),

    _t("X2", "ooo@example.com", "Auto Reply",
       "Out of office",
       "I am currently out of office until next week with limited access to email."),
]

TESTS_BY_KEY = {t["key"]: t for t in TESTS}


# ---------------------------------------------------------------------------
def build_email_objects(selected, run_prefix):
    """Turn selected test dicts into agent_core Email objects."""
    stamp = _now.strftime("%Y-%m-%dT%H:%M:%S") + "Z"
    emails = []
    for t in selected:
        body = t["body"]
        emails.append(Email(
            id=f"{run_prefix}{t['key']}",
            subject=t["subject"],
            sender=t["sender"],
            sender_name=t["name"],
            body=body,
            body_preview=body[:255],
            received_time=stamp,
            importance="normal",
            has_attachments=False,
            is_read=False,
            conversation_id=f"{run_prefix}{t['conv']}",
        ))
    return emails


# ---------------------------------------------------------------------------
def install_dry_run_stubs(captured):
    """Replace every OUTGOING side-effect with a safe capture, so a dry run
    computes everything but touches nothing external."""
    from services.email_service import EmailService
    from tools.outlook.mail_actions import OutlookMailActions
    from tools.calendar.create_event import OutlookCalendarCreator
    from core import agent_bridge

    def fake_send(self, recipient, subject, body):
        captured["sent"].append({"to": recipient, "subject": subject, "body": body})
        print(f"\n   [DRY-RUN] WOULD SEND EMAIL")
        print(f"     to      : {recipient}")
        print(f"     subject : {subject}")
        preview = (body or "").strip().replace("\n", "\n               ")
        print(f"     body    : {preview[:600]}")
        return True

    def fake_create_event(self, subject, start, end, attendees, body="", location="Online Meeting"):
        captured["events"].append({"subject": subject, "start": start, "end": end, "attendees": attendees})
        print(f"\n   [DRY-RUN] WOULD CREATE CALENDAR EVENT")
        print(f"     subject   : {subject}")
        print(f"     start     : {start}   <-- check this time is NOT in the past")
        print(f"     end       : {end}")
        print(f"     attendees : {attendees}")
        return {"id": f"dryrun-event-{len(captured['events'])}", "onlineMeeting": {"joinUrl": ""}}

    EmailService.send_custom_email = fake_send
    EmailService.send_meeting_confirmation = lambda self, *a, **k: True
    OutlookMailActions.mark_as_read = lambda self, message_id: True
    OutlookCalendarCreator.create_event = fake_create_event
    OutlookCalendarCreator.get_join_url = lambda self, event: ""
    agent_bridge.sync_calendar = lambda *a, **k: []   # don't touch the real calendar cache


def install_live_redirect(reply_to):
    """In live mode, really send — but redirect every reply to a real address
    so mail to the fake @example.com senders doesn't bounce."""
    from services.email_service import EmailService
    original = EmailService.send_custom_email

    def redirected(self, recipient, subject, body):
        print(f"\n   [LIVE] sending reply (was to {recipient}) -> {reply_to}")
        return original(self, reply_to, subject, body)

    EmailService.send_custom_email = redirected


def install_reader(emails):
    """Make process_one_cycle read OUR emails instead of hitting Graph."""
    from tools.outlook.read_mail import OutlookMailReader
    OutlookMailReader.get_unread_emails = lambda self, top=25: emails


# ---------------------------------------------------------------------------
def report(run_prefix):
    """Print what the pipeline persisted for this run."""
    from core.models import ProcessedEmail

    rows = ProcessedEmail.objects.filter(message_id__startswith=run_prefix).order_by("message_id")
    print("\n" + "=" * 78)
    print("RESULTS  (as persisted to the database / visible in the Inbox & Drafts UI)")
    print("=" * 78)
    for pe in rows:
        key = pe.message_id.replace(run_prefix, "")
        draft = getattr(pe, "draft", None)
        routed = "DRAFT (needs approval)" if draft else (pe.action_taken or "reviewed")
        print(f"\n[{key}] {pe.subject}")
        print(f"   from       : {pe.sender_name} <{pe.sender_email}>")
        print(f"   category   : {pe.get_category_display()}   priority: {pe.get_priority_display()}"
              f"   confidence: {pe.confidence:.2f}")
        print(f"   routed to  : {routed}")
        summary = (pe.summary or "").strip().replace("\n", "\n                ")
        print(f"   summary    : {summary or '(none)'}")
        if draft:
            print(f"   draft conf : {draft.confidence:.2f}   status: {draft.get_status_display()}")
    if not rows:
        print("\n   (no rows — did processing fail? check the errors above)")
    print("\n" + "=" * 78)
    print("Open the app and visit /inbox/ , /drafts/ and /analytics/ to see these.")
    print("Run  python send_test_emails.py --clean  to remove them again.")
    print("=" * 78)


def clean():
    """Delete everything this script ever created (marker: TEST- ids / @example.com)."""
    from core.models import ProcessedEmail, Conversation, Message, EmailDraft
    n1 = ProcessedEmail.objects.filter(message_id__startswith="TEST-").delete()
    convos = Conversation.objects.filter(customer_email__endswith="@example.com")
    n2 = Message.objects.filter(conversation__in=convos).delete()
    n3 = convos.delete()
    n4 = EmailDraft.objects.filter(to_address__endswith="@example.com").delete()
    print(f"Cleaned test data:\n  processed emails: {n1}\n  messages: {n2}\n  conversations: {n3}\n  drafts: {n4}")


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Send synthetic test emails through the Nxvora agent pipeline.")
    ap.add_argument("--list", action="store_true", help="List available tests and exit.")
    ap.add_argument("--only", nargs="+", metavar="KEY", help="Run only these test keys (e.g. M2 P1 T2).")
    ap.add_argument("--live", action="store_true", help="Really send/create (default is a safe dry run).")
    ap.add_argument("--reply-to", metavar="EMAIL", help="Real address to receive replies in --live mode.")
    ap.add_argument("--clean", action="store_true", help="Delete all test rows created by this script.")
    args = ap.parse_args()

    if args.clean:
        clean()
        return

    if args.list:
        print("Available tests:\n")
        for t in TESTS:
            print(f"  {t['key']:5s}  {t['subject']}")
        print(f"\n({len(TESTS)} tests) — run all, or a subset with --only KEY KEY ...")
        return

    # Which tests
    if args.only:
        unknown = [k for k in args.only if k not in TESTS_BY_KEY]
        if unknown:
            print(f"Unknown test key(s): {', '.join(unknown)}. Use --list to see valid keys.")
            sys.exit(1)
        selected = [TESTS_BY_KEY[k] for k in args.only]
    else:
        selected = TESTS

    if args.live and not args.reply_to:
        print("Refusing to run --live without --reply-to: replies would bounce to fake @example.com addresses.")
        print("Re-run like:  python send_test_emails.py --live --reply-to you@yourreal.com")
        sys.exit(1)

    run_prefix = f"TEST-{int(time.time())}-"
    emails = build_email_objects(selected, run_prefix)
    captured = {"sent": [], "events": []}

    mode = "LIVE" if args.live else "DRY-RUN"
    print("=" * 78)
    print(f"Nxvora test harness — {mode} — {len(emails)} email(s)")
    if args.live:
        print(f"Replies will be redirected to: {args.reply_to}")
        print("WARNING: meeting tests will create REAL calendar events.")
    else:
        print("Safe mode: nothing will be sent; no calendar events created.")
    print("=" * 78)

    install_reader(emails)
    if args.live:
        install_live_redirect(args.reply_to)
    else:
        install_dry_run_stubs(captured)

    from core import agent_bridge
    summary = agent_bridge.process_one_cycle()
    print(f"\nCycle summary: {summary}")

    report(run_prefix)


if __name__ == "__main__":
    main()
