"""
╔══════════════════════════════════════════════════════════════╗
║            🤖  AI SALES ASSISTANT  —  Terminal              ║
╚══════════════════════════════════════════════════════════════╝

  1.  Run Agent          Auto-monitor inbox, classify every email,
                         reply via docs (RAG) or schedule meetings.

  2.  Inbox              Read & summarise unread emails right now.

  3.  Knowledge Base     Ask questions answered from company docs.

  4.  Settings           Outlook login / logout, rebuild KB, clear memory.

  0.  Exit
"""

import os, sys, time
from datetime import datetime, timedelta

# ── pretty helpers ──────────────────────────────────────────

def banner():
    print("\n" + "═"*62)
    print("  🤖  AI SALES ASSISTANT  ─  Terminal Interface")
    print("═"*62)

def hdr(t):
    print(f"\n{'─'*62}\n  {t}\n{'─'*62}")

def ok(m):   print(f"\n  ✅  {m}")
def err(m):  print(f"\n  ❌  {m}")
def inf(m):  print(f"  ℹ   {m}")

def ask(label, default=None):
    suf = f" [{default}]" if default else ""
    v = input(f"\n  → {label}{suf}: ").strip()
    return v if v else default

def yn(label):
    return input(f"\n  → {label} (y/n): ").strip().lower() == "y"

def pause():
    input("\n  Press ENTER to continue…")


# ══════════════════════════════════════════════════════════════
#  1.  RUN AGENT
#      Auto-loop: fetch unread → classify → RAG / meeting / reply
# ══════════════════════════════════════════════════════════════

def run_agent():
    hdr("RUN AGENT  —  Auto Inbox Processing")
    print("  The agent will:")
    print("  • Fetch every unread email")
    print("  • Classify it  (meeting / FAQ / general / spam)")
    print("  • Schedule a calendar event  if it's a meeting request")
    print("  • Answer from company docs   if it's a FAQ / product query")
    print("  • Send a general reply       for everything else")
    print("  • Mark each email as read once handled")
    print("\n  Press Ctrl+C at any time to stop.\n")

    interval = ask("Check interval (seconds)", "30")
    try:    interval = int(interval)
    except: interval = 30

    from services.inbox_monitor import InboxMonitor
    monitor = InboxMonitor(interval=interval)
    monitor.start()          # blocks until Ctrl+C


# ══════════════════════════════════════════════════════════════
#  2.  INBOX
#      Read emails, see AI summary + decision, act if wanted
# ══════════════════════════════════════════════════════════════

def inbox():
    hdr("INBOX")
    print("  [a] Show & summarise unread emails")
    print("  [b] Process one email right now")
    print("  [c] Send an email")
    print("  [d] View calendar / schedule a meeting")
    choice = ask("Pick").lower()

    if choice == "a":
        _inbox_read()
    elif choice == "b":
        _inbox_process_one()
    elif choice == "c":
        _inbox_send()
    elif choice == "d":
        _inbox_calendar()
    else:
        err("Unknown option.")


def _inbox_read():
    top = ask("How many unread emails to load", "10")
    try: top = int(top)
    except: top = 10

    from tools.outlook.read_mail import OutlookMailReader
    from tools.email.classifier  import EmailClassifier

    try:
        reader  = OutlookMailReader()
        emails  = reader.get_unread_emails(top=top)
    except Exception as e:
        err(str(e)); return

    if not emails:
        inf("No unread emails 🎉"); return

    print(f"\n  {len(emails)} unread email(s):\n")

    classifier = EmailClassifier()

    for i, email in enumerate(emails, 1):
        print(f"  ┌─ [{i}]  {email.subject}")
        print(f"  │   From : {email.sender}")
        print(f"  │   At   : {email.received_time}")

        # AI classify + summarise every email automatically
        try:
            d = classifier.classify(email)
            if isinstance(d, dict):
                cat, pri, summary = d["category"], d["priority"], d["summary"]
                needs_meeting = d["requires_meeting"]
                needs_rag     = d["requires_rag"]
                needs_reply   = d["requires_reply"]
            else:
                cat, pri, summary = d.category, d.priority, d.summary
                needs_meeting = d.requires_meeting
                needs_rag     = d.requires_rag
                needs_reply   = d.requires_reply

            print(f"  │   ─── AI Summary ───────────────────────────────")
            print(f"  │   {summary}")
            flags = []
            if needs_meeting: flags.append("📅 meeting")
            if needs_rag:     flags.append("📚 FAQ/docs")
            if needs_reply:   flags.append("✉️  reply")
            tag = "  │   Category: " + cat + f"  [{pri}]"
            if flags: tag += "  →  " + ", ".join(flags)
            print(tag)
        except Exception as e:
            print(f"  │   (classify error: {e})")

        print(f"  │   ID  : {email.id}")
        print(f"  └{'─'*56}")
        print()


def _inbox_process_one():
    """Manually trigger the full agent pipeline on one email."""
    _inbox_read()   # show emails so user can copy an ID

    eid = ask("Paste email ID to process (or ENTER to skip)")
    if not eid: return

    from tools.outlook.graph    import GraphClient
    from tools.email.parser     import EmailParser
    from services.sales_agent   import SalesAgent

    try:
        graph = GraphClient()
        raw   = graph.get(f"/me/messages/{eid}", params={
            "$select": ("id,subject,from,receivedDateTime,"
                        "body,bodyPreview,hasAttachments,"
                        "importance,isRead,conversationId")
        })
        email = EmailParser.parse(raw)
        print(f"\n  Processing: {email.subject}  ({email.sender})")
        result = SalesAgent().process_email(email)
        print(f"\n  Result: {result}")
        ok("Done.")
    except Exception as e:
        err(str(e))


def _inbox_send():
    to      = ask("Recipient email")
    subject = ask("Subject")
    print("\n  → Body  (type END on a new line to finish):")
    lines = []
    while True:
        line = input("      ")
        if line.strip().upper() == "END": break
        lines.append(line)
    body = "\n".join(lines)

    if not to or not subject or not body:
        err("All fields are required."); return
    if not yn(f"Send to {to}?"): inf("Cancelled."); return

    from services.email_service import EmailService
    try:
        EmailService().send_custom_email(recipient=to, subject=subject, body=body)
        ok(f"Email sent to {to}.")
    except Exception as e:
        err(str(e))


def _inbox_calendar():
    hdr("CALENDAR")
    print("  [a] View upcoming events")
    print("  [b] Check if a slot is free")
    print("  [c] Find next free slot")
    print("  [d] Create a meeting manually")
    c = ask("Pick").lower()

    from tools.calendar.read_calendar  import OutlookCalendarReader
    from tools.calendar.availability   import AvailabilityFinder
    from tools.calendar.create_event   import OutlookCalendarCreator

    if c == "a":
        try:
            events = OutlookCalendarReader().get_upcoming_events(top=20)
            if not events: inf("No upcoming events."); return
            print()
            for i, ev in enumerate(events, 1):
                print(f"  [{i}] {ev.subject}")
                print(f"       {ev.start.strftime('%d %b %Y  %H:%M')}  →  {ev.end.strftime('%H:%M')}")
                if ev.location: print(f"       📍 {ev.location}")
                print()
        except Exception as e: err(str(e))

    elif c == "b":
        date = ask("Date (YYYY-MM-DD)")
        time = ask("Start time (HH:MM)")
        dur  = ask("Duration (minutes)", "30")
        try:
            avail = AvailabilityFinder().is_slot_available(date, time, int(dur))
            ok(f"Slot is {'AVAILABLE ✅' if avail else 'BUSY ❌'}.")
        except Exception as e: err(str(e))

    elif c == "c":
        date = ask("Date (YYYY-MM-DD)")
        dur  = ask("Duration (minutes)", "30")
        try:
            slot = AvailabilityFinder().find_next_available_slot(date, int(dur))
            if slot:
                s, e = slot
                ok(f"Next free: {s.strftime('%d %b %Y  %H:%M')} → {e.strftime('%H:%M')}")
            else:
                inf("No free slot found for that date.")
        except Exception as e: err(str(e))

    elif c == "d":
        subj = ask("Meeting subject")
        date = ask("Date (YYYY-MM-DD)")
        t    = ask("Start time (HH:MM, 24h)")
        dur  = ask("Duration (minutes)", "30")
        loc  = ask("Location", "Microsoft Teams")
        att  = ask("Attendee emails (comma-separated, or ENTER to skip)", "")
        attendees = [a.strip() for a in att.split(",") if a.strip()] if att else []
        try:
            start = datetime.strptime(f"{date} {t}", "%Y-%m-%d %H:%M")
            end   = start + timedelta(minutes=int(dur))
            ev    = OutlookCalendarCreator().create_event(
                        subject=subj, start=start, end=end,
                        attendees=attendees, location=loc)
            ok(f"Meeting created! ID: {ev.get('id','N/A')}")
        except Exception as e: err(str(e))
    else:
        err("Unknown option.")


# ══════════════════════════════════════════════════════════════
#  3.  KNOWLEDGE BASE
#      Chat with company docs (products, pricing, FAQ, policies)
# ══════════════════════════════════════════════════════════════

def knowledge_base():
    hdr("KNOWLEDGE BASE  —  Ask anything about the company")
    print("  Answers come from: products, pricing, FAQ, policies, company profile.")
    print("  Type 'quit' to return to the main menu.\n")

    try:
        from tools.rag.answer_generator import KnowledgeAnswerGenerator
        gen = KnowledgeAnswerGenerator()
    except Exception as e:
        err(f"Could not load knowledge base: {e}")
        inf("Go to Settings → Rebuild Knowledge Base and try again.")
        return

    while True:
        q = ask("Your question")
        if not q or q.lower() in ("quit", "exit", "q", ""):
            break
        try:
            result = gen.answer(q)
            print("\n  ── Answer " + "─"*50)
            for line in result["answer"].split("\n"):
                print(f"  {line}")
            print("  " + "─"*58)
        except Exception as e:
            err(str(e))


# ══════════════════════════════════════════════════════════════
#  4.  SETTINGS
#      Auth, rebuild KB, memory management
# ══════════════════════════════════════════════════════════════

def settings():
    hdr("SETTINGS")
    print("  [a] Login to Outlook")
    print("  [b] Logout from Outlook")
    print("  [c] Rebuild Knowledge Base  (re-index PDFs)")
    print("  [d] View conversation memory")
    print("  [e] Clear memory for a customer")
    print("  [f] Clear ALL memory")
    c = ask("Pick").lower()

    if c == "a":
        try:
            from tools.outlook.auth import OutlookAuth
            OutlookAuth().get_access_token()
            ok("Logged in to Outlook.")
        except Exception as e: err(str(e))

    elif c == "b":
        cache = "storage/ms_token_cache.bin"
        if os.path.exists(cache):
            os.remove(cache)
            ok("Logged out. Token cleared.")
        else:
            inf("No token found.")

    elif c == "c":
        if not yn("Re-index all PDFs in knowledge_base/?"): inf("Cancelled."); return
        try:
            from tools.rag.loader       import KnowledgeLoader
            from tools.rag.splitter     import KnowledgeSplitter
            from tools.rag.vector_store import KnowledgeVectorStore
            docs   = KnowledgeLoader().load_documents()
            chunks = KnowledgeSplitter().split(docs)
            vs     = KnowledgeVectorStore()
            vs.create(chunks)
            vs.save()
            ok("Knowledge base rebuilt.")
        except Exception as e: err(str(e))

    elif c == "d":
        from tools.memory.conversation_memory import ConversationMemory
        data = ConversationMemory()._load()
        if not data: inf("No conversations stored."); return
        print(f"\n  {len(data)} customer(s) in memory:\n")
        for addr, d in data.items():
            print(f"  • {addr}  ({d.get('customer','?')})  "
                  f"— {len(d.get('history',[]))} interaction(s)  "
                  f"— last: {d.get('last_updated','')}")

    elif c == "e":
        addr = ask("Customer email to clear")
        if addr:
            from tools.memory.conversation_memory import ConversationMemory
            ConversationMemory().clear_customer(addr)
            ok(f"Memory cleared for {addr}.")

    elif c == "f":
        if yn("⚠️  Delete ALL conversation memory?"):
            from tools.memory.conversation_memory import ConversationMemory
            ConversationMemory().clear_all()
            ok("All memory wiped.")
        else:
            inf("Cancelled.")
    else:
        err("Unknown option.")


# ══════════════════════════════════════════════════════════════
#  MAIN LOOP
# ══════════════════════════════════════════════════════════════

MENU = [
    ("1", "Run Agent       — auto-monitor, classify, reply, schedule", run_agent),
    ("2", "Inbox           — read emails, send, calendar",             inbox),
    ("3", "Knowledge Base  — ask company docs (RAG)",                  knowledge_base),
    ("4", "Settings        — auth, rebuild KB, memory",                settings),
    ("0", "Exit",                                                       None),
]

def show_menu():
    print()
    print("  ┌" + "─"*58 + "┐")
    for key, label, _ in MENU:
        print(f"  │  [{key}]  {label:<52}│")
    print("  └" + "─"*58 + "┘")

def main():
    root = os.path.dirname(os.path.abspath(__file__))
    if root not in sys.path:
        sys.path.insert(0, root)

    banner()

    while True:
        show_menu()
        choice = input("\n  Enter option: ").strip()

        for key, _, func in MENU:
            if choice == key:
                if func is None:
                    print("\n  👋  Goodbye!\n"); sys.exit(0)
                try:
                    func()
                except KeyboardInterrupt:
                    print("\n\n  Stopped.")
                except Exception as e:
                    err(f"Unexpected error: {e}")
                pause()
                break
        else:
            err("Invalid option.")

if __name__ == "__main__":
    main()