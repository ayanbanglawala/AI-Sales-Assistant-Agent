"""
generate_company_pdfs.py
========================
One-shot generator for the Nxvora demo knowledge base.

Invents a fictional multi-product SaaS company ("Nxvora") and writes two sets
of PDFs:

  agent_core/knowledge_base/internal/   ← the agent READS these (RAG-indexed)
        company_profile.pdf, products.pdf, pricing.pdf, policies.pdf, faq.pdf,
        trials.pdf

  agent_core/knowledge_base/brochures/  ← the agent ATTACHES these to replies
        Nxvora-Inbox-AI-Brochure.pdf, Nxvora-MeetingBot-Brochure.pdf,
        Nxvora-Insight-Brochure.pdf, Nxvora-Pricing-Guide.pdf

Re-runnable: it clears both folders first, then regenerates everything.

    python generate_company_pdfs.py
"""

import shutil
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable, ListItem,
)

BASE = Path(__file__).resolve().parent
KB = BASE / "agent_core" / "knowledge_base"
INTERNAL = KB / "internal"
BROCHURES = KB / "brochures"

BRAND = colors.HexColor("#E0405C")
INK = colors.HexColor("#1c2430")
MUTED = colors.HexColor("#5b6673")

# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------

def _styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle("NxTitle", parent=ss["Title"], textColor=BRAND, fontSize=24, spaceAfter=4))
    ss.add(ParagraphStyle("NxSub", parent=ss["Normal"], textColor=MUTED, fontSize=11, spaceAfter=16))
    ss.add(ParagraphStyle("NxH2", parent=ss["Heading2"], textColor=INK, fontSize=14, spaceBefore=14, spaceAfter=6))
    ss.add(ParagraphStyle("NxBody", parent=ss["Normal"], textColor=INK, fontSize=10.5, leading=15, spaceAfter=8))
    ss.add(ParagraphStyle("NxBullet", parent=ss["Normal"], textColor=INK, fontSize=10.5, leading=15))
    ss.add(ParagraphStyle("NxSmall", parent=ss["Normal"], textColor=MUTED, fontSize=8.5, leading=11))
    return ss


S = _styles()


def _doc(path, title):
    return SimpleDocTemplate(
        str(path), pagesize=A4,
        topMargin=20 * mm, bottomMargin=18 * mm, leftMargin=20 * mm, rightMargin=20 * mm,
        title=title, author="Nxvora Technologies",
    )


def H1(text, sub=None):
    out = [Paragraph(text, S["NxTitle"])]
    if sub:
        out.append(Paragraph(sub, S["NxSub"]))
    return out


def H2(text):
    return Paragraph(text, S["NxH2"])


def P(text):
    return Paragraph(text, S["NxBody"])


def BULLETS(items):
    return ListFlowable(
        [ListItem(Paragraph(i, S["NxBullet"]), leftIndent=6) for i in items],
        bulletType="bullet", bulletColor=BRAND, leftIndent=10, spaceAfter=8,
    )


def TABLE(data, col_widths=None):
    t = Table(data, colWidths=col_widths, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BRAND),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f7f9")]),
        ("TEXTCOLOR", (0, 1), (-1, -1), INK),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dfe3e8")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return t


def FOOTER(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(20 * mm, 12 * mm,
                      "Nxvora Technologies Pvt. Ltd.  •  hello@nxvora.com  •  www.nxvora.com")
    canvas.drawRightString(190 * mm, 12 * mm, f"Page {doc.page}")
    canvas.setStrokeColor(colors.HexColor("#e5e8ec"))
    canvas.line(20 * mm, 15 * mm, 190 * mm, 15 * mm)
    canvas.restoreState()


def build(path, story):
    doc = _doc(path, path.stem)
    doc.build(story, onFirstPage=FOOTER, onLaterPages=FOOTER)
    print(f"  [ok] {path.relative_to(BASE)}")


# ===========================================================================
# THE COMPANY  (single source of truth — reused across the docs)
# ===========================================================================

COMPANY_TAGLINE = "The AI workspace that runs your customer conversations end to end."

PRODUCTS = [
    {
        "name": "Nxvora Inbox AI",
        "code": "INBOX",
        "oneliner": "An AI teammate that reads, classifies, and replies to your sales inbox.",
        "desc": "Nxvora Inbox AI connects to Outlook or Gmail and triages every incoming "
                "message. It summarises threads, detects intent (sales, support, meeting, "
                "spam), drafts on-brand replies, and answers product and pricing questions "
                "from your own knowledge base. High-confidence replies send automatically; "
                "anything uncertain waits in a review queue.",
        "features": [
            "Automatic email classification and priority scoring",
            "AI-drafted replies grounded in your uploaded documents",
            "Confidence-based auto-send with a human approval queue",
            "Knowledge base Q&A over your PDFs (RAG)",
            "Full audit trail of every action the agent takes",
        ],
    },
    {
        "name": "Nxvora MeetingBot",
        "code": "MEET",
        "oneliner": "Books, reschedules, and confirms meetings straight from email.",
        "desc": "MeetingBot reads scheduling requests in plain language, checks your live "
                "calendar availability, books the slot, and emails a confirmation with a "
                "Teams or Google Meet link. It handles time-zone conversion, proposes "
                "alternative slots when you're busy, and politely declines past-dated times.",
        "features": [
            "Natural-language meeting extraction from email",
            "Live Outlook / Google Calendar availability checks",
            "Automatic Teams or Google Meet link generation",
            "Time-zone aware scheduling and alternative-slot proposals",
            "Confirmation emails sent automatically",
        ],
    },
    {
        "name": "Nxvora Insight",
        "code": "INSIGHT",
        "oneliner": "Analytics and CRM signals across every customer conversation.",
        "desc": "Insight turns your inbox activity into a lightweight CRM. It threads every "
                "message by customer, scores leads hot / warm / cold from engagement, tracks "
                "response times and knowledge questions asked, and surfaces your top accounts "
                "on a single dashboard.",
        "features": [
            "Customer-centric conversation threading",
            "Automatic hot / warm / cold lead scoring",
            "Response-time and resolution analytics",
            "Top-customer and knowledge-gap reporting",
            "Exportable activity and audit logs",
        ],
    },
]

PLANS = [
    # name, price/mo (billed yearly), users, key limits
    ["Starter", "$29 / user / mo", "1 – 3 users",
     "500 AI emails/mo, Inbox AI only, 1 mailbox, community support"],
    ["Professional", "$79 / user / mo", "up to 25 users",
     "5,000 AI emails/mo, Inbox AI + MeetingBot, 5 mailboxes, priority email support"],
    ["Business", "$129 / user / mo", "up to 100 users",
     "25,000 AI emails/mo, all products incl. Insight, 20 mailboxes, SSO, chat support"],
    ["Enterprise", "Custom (contact sales)", "unlimited",
     "Unlimited volume, dedicated infra, custom models, SLA, named CSM, on-prem option"],
]

TRIAL_DAYS = 14


# ===========================================================================
# INTERNAL DOCS
# ===========================================================================

def doc_company_profile():
    story = []
    story += H1("Nxvora", COMPANY_TAGLINE)
    story += [H2("Who we are"), P(
        "Nxvora Technologies is a B2B software company founded in 2023, headquartered in "
        "Bengaluru with a remote team across India, the UAE, and the UK. We build AI "
        "products that let small and mid-sized sales teams handle customer conversations "
        "at the speed of a much larger company — without hiring a larger company."
    )]
    story += [H2("Our mission"), P(
        "Every growing business drowns in email. Our mission is to give each team an AI "
        "teammate that reads, understands, and acts on customer conversations so that no "
        "lead waits, no meeting is missed, and no question goes unanswered."
    )]
    story += [H2("The product family")]
    story += [P(f"<b>{p['name']}</b> — {p['oneliner']}") for p in PRODUCTS]
    story += [H2("By the numbers"), BULLETS([
        "Founded 2023 · 40+ employees · privately funded",
        "Trusted by 300+ sales and support teams across 18 countries",
        "Processes 4M+ customer emails every month",
        "SOC 2 Type II certified · GDPR compliant · data hosted in EU and India regions",
    ])]
    story += [H2("Contact"), P(
        "Sales: sales@nxvora.com &nbsp; | &nbsp; Support: support@nxvora.com &nbsp; | &nbsp; "
        "Web: www.nxvora.com"
    )]
    build(INTERNAL / "company_profile.pdf", story)


def doc_products():
    story = []
    story += H1("Product Catalogue", "Everything Nxvora offers, in one place.")
    for p in PRODUCTS:
        story += [H2(p["name"])]
        story += [P(f"<i>{p['oneliner']}</i>")]
        story += [P(p["desc"])]
        story += [P("<b>Key capabilities:</b>")]
        story += [BULLETS(p["features"])]
        story += [Spacer(1, 4)]
    story += [H2("Bundles"), P(
        "The Nxvora Suite bundles all three products (Inbox AI, MeetingBot, and Insight) "
        "and is included from the Business plan upward. Starter and Professional customers "
        "can add any product a la carte."
    )]
    build(INTERNAL / "products.pdf", story)


def doc_pricing():
    story = []
    story += H1("Pricing", "Simple per-seat pricing. Billed monthly or yearly (2 months free on yearly).")
    data = [["Plan", "Price", "Team size", "What's included"]]
    data += PLANS
    story += [TABLE(data, col_widths=[26 * mm, 33 * mm, 27 * mm, 84 * mm])]
    story += [Spacer(1, 6)]
    story += [H2("Add-ons"), BULLETS([
        "Additional mailbox: $10 / mailbox / month",
        "Extra AI email volume: $20 per additional 1,000 emails",
        "Nxvora Insight (on Starter/Professional): $25 / user / month",
        "Premium onboarding & data migration: one-time $499",
    ])]
    story += [H2("Discounts"), BULLETS([
        "Annual billing: 2 months free (roughly 17% off)",
        "Registered non-profits and educational institutions: 30% off any plan",
        "Early-stage startups (< 2 years, < 10 staff): 50% off for the first year",
    ])]
    story += [H2("Billing terms"), P(
        "All prices are in USD and exclude local taxes. Plans are charged per active seat. "
        "You can upgrade at any time (prorated immediately); downgrades take effect at the "
        "next billing cycle. There are no setup fees on Starter, Professional, or Business."
    )]
    build(INTERNAL / "pricing.pdf", story)


def doc_trials():
    story = []
    story += H1("Free Trials", f"Try any Nxvora product free for {TRIAL_DAYS} days — no credit card required.")
    story += [H2("How the trial works"), BULLETS([
        f"Every new account gets a full {TRIAL_DAYS}-day free trial of the Professional plan.",
        "No credit card is required to start. You are never charged automatically.",
        "During the trial you get the full Professional feature set and up to 1,000 AI emails.",
        "You can invite up to 5 teammates during the trial at no cost.",
        "Upgrade at any point to keep your data; nothing is deleted mid-trial.",
    ])]
    story += [H2("When the trial ends"), P(
        f"At the end of {TRIAL_DAYS} days your workspace switches to a limited free tier "
        "(100 AI emails per month, Inbox AI only). Your data, settings, and knowledge base "
        "are preserved. Pick any paid plan whenever you're ready — upgrading is instant."
    )]
    story += [H2("Extending a trial"), P(
        "Need more time to evaluate? Sales can extend a trial by a further 14 days on "
        "request for teams running an active pilot. Email sales@nxvora.com with your "
        "workspace name and we'll enable it the same day."
    )]
    story += [H2("Trial to paid — what carries over"), BULLETS([
        "All processed emails, drafts, and conversation history",
        "Your uploaded knowledge base and brochures",
        "Calendar connections and scheduling rules",
        "Team members and their roles",
    ])]
    build(INTERNAL / "trials.pdf", story)


def doc_policies():
    story = []
    story += H1("Company Policies", "Refunds, data, security, and support commitments.")
    story += [H2("Refund policy"), P(
        "We offer a 30-day money-back guarantee on your first paid invoice. If Nxvora "
        "isn't right for you, email billing@nxvora.com within 30 days of your first charge "
        "for a full refund. Renewal invoices are non-refundable, but you may cancel any "
        "time to stop future billing."
    )]
    story += [H2("Cancellation"), P(
        "You can cancel from Settings → Billing at any time. Your plan stays active until "
        "the end of the current billing period; we do not charge cancellation fees."
    )]
    story += [H2("Data & privacy"), BULLETS([
        "Your email content is used only to provide the service to you — never sold or "
        "shared, and never used to train shared models.",
        "Data is encrypted in transit (TLS 1.2+) and at rest (AES-256).",
        "You can request full export or deletion of your data at any time.",
        "GDPR compliant; EU and India data-residency options available.",
    ])]
    story += [H2("Security"), BULLETS([
        "SOC 2 Type II certified.",
        "SSO / SAML available on Business and Enterprise plans.",
        "Role-based access control and full audit logging.",
        "Independent penetration tests conducted annually.",
    ])]
    story += [H2("Support & SLA"), TABLE([
        ["Plan", "Support channel", "First-response target"],
        ["Starter", "Community + email", "2 business days"],
        ["Professional", "Priority email", "1 business day"],
        ["Business", "Email + chat", "4 business hours"],
        ["Enterprise", "Dedicated CSM + phone", "1 business hour (24/7)"],
    ], col_widths=[30 * mm, 60 * mm, 60 * mm])]
    story += [H2("Uptime"), P(
        "Nxvora targets 99.9% monthly uptime. Enterprise customers receive a contractual "
        "SLA with service credits. Live status is published at status.nxvora.com."
    )]
    build(INTERNAL / "policies.pdf", story)


def doc_faq():
    qas = [
        ("What is Nxvora?",
         "Nxvora is an AI workspace for sales and support teams. It reads your inbox, "
         "replies to customers, books meetings, and gives you CRM-style analytics — across "
         "three products: Inbox AI, MeetingBot, and Insight."),
        ("Do you offer a free trial?",
         f"Yes. Every account starts with a {TRIAL_DAYS}-day free trial of the Professional "
         "plan, with no credit card required."),
        ("How much does Nxvora cost?",
         "Plans start at $29 per user per month (Starter) and go up to $129 per user per "
         "month (Business), with custom Enterprise pricing. Yearly billing gives two months "
         "free."),
        ("Which email providers do you support?",
         "Microsoft Outlook / Microsoft 365 and Google Workspace (Gmail). Personal Outlook "
         "and Gmail accounts work too."),
        ("Can the AI answer questions about our own products?",
         "Yes. Upload your PDFs to the knowledge base and Inbox AI answers customer "
         "questions using only your documents, so replies stay accurate and on-brand."),
        ("Is my data safe?",
         "Yes. We are SOC 2 Type II certified and GDPR compliant. Your data is encrypted "
         "in transit and at rest, is never sold, and is never used to train shared models."),
        ("Can I cancel anytime?",
         "Yes, from Settings → Billing. Your plan runs until the end of the current period "
         "and there are no cancellation fees. First invoices carry a 30-day money-back "
         "guarantee."),
        ("Do you support single sign-on (SSO)?",
         "Yes, SSO / SAML is available on the Business and Enterprise plans."),
    ]
    story = []
    story += H1("Frequently Asked Questions", "Quick answers to the questions we hear most.")
    for q, a in qas:
        story += [P(f"<b>{q}</b>"), P(a), Spacer(1, 2)]
    build(INTERNAL / "faq.pdf", story)


# ===========================================================================
# BROCHURES  (shareable — attached to replies)
# ===========================================================================

def brochure_product(p):
    story = []
    story += H1(p["name"], p["oneliner"])
    story += [P(p["desc"])]
    story += [H2("What you get")]
    story += [BULLETS(p["features"])]
    story += [H2("Why teams choose it"), P(
        "Nxvora deploys in minutes, learns from your own documents, and keeps a human in "
        "the loop for anything it isn't sure about. You stay in control while the busywork "
        "disappears."
    )]
    story += [H2("Get started"), P(
        f"Start a free {TRIAL_DAYS}-day trial at www.nxvora.com or reply to this email and "
        "our team will set you up. No credit card required."
    )]
    fname = f"Nxvora-{p['name'].replace('Nxvora ', '').replace(' ', '-')}-Brochure.pdf"
    build(BROCHURES / fname, story)


def brochure_pricing_guide():
    story = []
    story += H1("Nxvora Pricing Guide", "Find the plan that fits your team.")
    data = [["Plan", "Price", "Team size", "Highlights"]]
    data += PLANS
    story += [TABLE(data, col_widths=[26 * mm, 33 * mm, 27 * mm, 84 * mm])]
    story += [Spacer(1, 6)]
    story += [P(f"Every plan starts with a free {TRIAL_DAYS}-day trial — no credit card "
                "required. Yearly billing includes two months free.")]
    story += [H2("Popular add-ons"), BULLETS([
        "Extra mailboxes — $10 / mailbox / month",
        "Additional AI email volume — $20 per 1,000 emails",
        "Premium onboarding & migration — one-time $499",
    ])]
    story += [H2("Special pricing"), BULLETS([
        "Non-profits & education: 30% off",
        "Early-stage startups: 50% off for year one",
    ])]
    story += [H2("Talk to us"), P(
        "Not sure which plan is right? Reply to this email or write to sales@nxvora.com and "
        "we'll help you choose — and set up a free trial the same day."
    )]
    build(BROCHURES / "Nxvora-Pricing-Guide.pdf", story)


# ===========================================================================
# MAIN
# ===========================================================================

def reset_dirs():
    # Remove the whole old knowledge_base/company folder and any stale index.
    old_company = KB / "company"
    if old_company.exists():
        shutil.rmtree(old_company)
        print(f"  [del] removed old {old_company.relative_to(BASE)}")
    for d in (INTERNAL, BROCHURES):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)


def main():
    print("=" * 70)
    print("Generating Nxvora company PDFs")
    print("=" * 70)
    reset_dirs()

    print("\nInternal knowledge (RAG-indexed):")
    doc_company_profile()
    doc_products()
    doc_pricing()
    doc_trials()
    doc_policies()
    doc_faq()

    print("\nBrochures (attached to replies):")
    for p in PRODUCTS:
        brochure_product(p)
    brochure_pricing_guide()

    print("\n" + "=" * 70)
    print("Done. Now run:  python manage.py rebuild_kb   (or rebuild from the UI)")
    print("=" * 70)


if __name__ == "__main__":
    main()
