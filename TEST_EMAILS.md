# Nxvora Agent — Test Email Kit

Send each of these **from a different mailbox** to your connected agent inbox, then run the
agent (or "Check unread now"). Each test lists **what it checks** and the **expected result**
so you can tell a pass from a fail.

> ⚠️ **Timing-sensitive tests (past-time meetings):** the "past time" tests only work if the
> time you ask for is *earlier than the moment you send the email*. Pick a clock time that has
> already passed **today**. Example: if it's 3 PM now, ask for "8:00 AM today".

> Dates below use **relative words** (today / tomorrow / next Monday) so they keep working on
> any day. Replace with real dates if your mail client autocorrects them.

---

## 1. MEETING SCHEDULING

### M1 — Future meeting, specific available time → books the requested slot
**Expected:** Meeting created at the exact requested time. Confirmation email with join link. Calendar shows it.

- **Subject:** Request to schedule a product demo
- **Body:**
```
Hi,

I'd like to schedule a 30-minute product demo for tomorrow at 3:00 PM.
Could you please confirm if that time works on your end?

Looking forward to it.

Best regards,
Rahul Mehta
```

---

### M2 — PAST time today (THE BUG) → polite reply, NO ghost event, suggests a concrete future time
**Expected:** NO calendar event created. Reply says the requested time has passed and proposes a
specific wiser time (e.g. "tomorrow at 8:00 AM"). It must NOT offer a 9 AM slot that is already gone.
**Set the time to something already passed today** (here shown as 8:00 AM — change if needed).

- **Subject:** Meeting today
- **Body:**
```
Hello,

Can we do a quick call today at 8:00 AM to discuss the integration?

Thanks,
Sana Kapoor
```

---

### M3 — Late-night same-day request (after work hours) → next working day, not the past
**Expected:** No booking at 11:15 PM. Reply proposes the next working day morning (e.g. tomorrow 9:00 AM–ish).
Send this **after 6 PM** for a true after-hours test.

- **Subject:** Late night sync
- **Body:**
```
Hi team,

I got free late — can we meet tonight at 11:15 PM?

Regards,
Imran Sheikh
```

---

### M4 — Meeting with multiple attendees + clear future date/time
**Expected:** Books the slot; the sender receives the invite/join link. Extractor picks up attendee names but only emails valid addresses.

- **Subject:** Kickoff call with the team
- **Body:**
```
Hi,

We'd like to set up a kickoff call next Wednesday at 11:00 AM.
Attendees from our side: Taleb, Ayan and Muzir.

Please send the invite.

Thanks,
Taleb Ansari
```

---

### M5 — Only a date, no time → agent picks next available slot that day
**Expected:** Agent books the first free working-hours slot on that date and explains it in the reply.

- **Subject:** Available next Monday?
- **Body:**
```
Hello,

Are you available for a 30 minute discussion sometime next Monday?
I'm flexible on the time.

Best,
Priya Nair
```

---

### M6 — Requested slot busy → alternative slot
**Expected:** If the requested time overlaps an existing event, agent books the next free slot and sends the
"alternative time" email. (First create a calendar event that blocks the time you'll request.)

- **Subject:** Can we meet tomorrow at 11 AM
- **Body:**
```
Hi,

Please schedule a 30-min meeting tomorrow at 11:00 AM.

Thanks,
David Wong
```

---

## 2. KNOWLEDGE BASE / FAQ (answered from your PDFs)

### K1 — Product capability question → text reply grounded in KB
**Expected:** Plain, accurate answer using only your uploaded docs. If not in KB, a warm "couldn't find it" reply.

- **Subject:** Does your platform support integrations?
- **Body:**
```
Hi,

Can you tell me what integrations your platform supports and whether there's an API?

Thanks,
Neha Sharma
```

---

### K2 — Policy question (refund / cancellation)
**Expected:** Answer pulled from your policies PDF. No invented terms.

- **Subject:** Refund policy question
- **Body:**
```
Hello,

What is your refund and cancellation policy if we sign up and change our minds?

Regards,
Arjun Rao
```

---

### K3 — Simple FAQ (support / hours)
**Expected:** Short factual answer from FAQ doc.

- **Subject:** Support hours?
- **Body:**
```
Hi, what are your customer support hours and how do I reach the team? Thanks.
```

---

## 3. PRICING → HTML TABLE (LLM should choose table format)

### P1 — Ask for all plans → HTML pricing table
**Expected:** Reply comes as **HTML with a styled table** (plan, price, features), not a wall of text.

- **Subject:** What are your pricing plans?
- **Body:**
```
Hi,

Could you share all your pricing plans and what's included in each?
A clear side-by-side would be great.

Thanks,
Karan Malhotra
```

---

### P2 — Compare two plans → table
**Expected:** HTML table comparing the two named plans.

- **Subject:** Pro vs Enterprise
- **Body:**
```
Hello,

Can you compare the Pro and Enterprise plans for me — price and main differences?

Best,
Fatima Khan
```

---

## 4. FREE TRIAL / QUOTATION (hot lead + draft + table + PDF)

### T1 — Free trial request
**Expected:** Customer flagged **hot lead**. Reply explains trial details from KB. Routed to **Drafts** for your approval (not auto-sent).

- **Subject:** Do you offer a free trial?
- **Body:**
```
Hi,

We're evaluating tools for our team. Do you offer a free trial or a free product demo
before we commit? How long is it and what's included?

Thanks,
Rohit Verma
```

---

### T2 — Quotation request with quantities → quote table + PDF, draft
**Expected:** HTML **quotation table** (item, qty, unit price, total), a generated **PDF quote attached**,
customer marked **hot lead**, and the whole thing waiting in **Drafts** for approval.

- **Subject:** Request for a quotation
- **Body:**
```
Hello,

Please send a formal quotation for 25 user licenses of your Pro plan for a 12-month term.
We'd also like pricing for onboarding/training if available.

Kindly share a PDF we can forward to our finance team.

Regards,
Sunil Gupta
Procurement, Brightline Pvt Ltd
```

---

## 5. GENERAL REPLY & CONFIDENCE ROUTING

### G1 — Safe generic acknowledgement → HIGH confidence → auto-sent
**Expected:** confidence ≥ 0.9, reply **auto-sent** (does NOT go to Drafts). Appears as "Answered" in Inbox.

- **Subject:** Thank you
- **Body:**
```
Hi,

Just wanted to say thanks for the quick response earlier. Really appreciate it.

Cheers,
Meera Iyer
```

---

### G2 — Specific/ambiguous ask needing facts → LOW confidence → Draft
**Expected:** confidence < 0.9, reply saved to **Drafts** (editable subject + body) for your approval.

- **Subject:** Custom requirement
- **Body:**
```
Hi,

We have a very specific compliance requirement (SOC 2 + data residency in India) and need
to know the exact timeline and cost to enable it for 200 seats. Can you confirm precisely?

Regards,
Vikram Desai
```

---

### G3 — General company inquiry
**Expected:** Grounded, polite reply about the company (from company_profile PDF).

- **Subject:** Tell me about your company
- **Body:**
```
Hello,

I came across Nxvora and would love to learn more about what you do and who you work with.

Thanks,
Ananya Bose
```

---

## 6. CONVERSATION HISTORY (send in order, from the SAME sender)

> This verifies the agent uses **previous replies** instead of treating each email as brand-new.

### C1a — First contact
- **Subject:** Interested in learning more
- **Body:**
```
Hi,

This is Taleb. Could you tell me a bit about what your company offers?

Thanks,
Taleb
```

**Wait for the agent to reply, then send C1b from the same mailbox:**

### C1b — Follow-up that only makes sense WITH history
**Expected:** The reply references the earlier exchange naturally ("as I mentioned", continues the thread),
does NOT re-introduce itself or ask "who are you?", and answers the new question in context.

- **Subject:** Re: Interested in learning more
- **Body:**
```
Thanks for that. Following up on what you shared — which of those would suit a 10-person
startup, and can we set up a call next week to go through it?

Taleb
```

---

## 7. SUMMARIZATION (length-adaptive summaries)

### S1 — LONG email (100+ lines) → 5–10 line high-level summary
**Expected:** Inbox summary captures the **complete picture** (context, all asks, action needed) in 5–10 lines —
NOT a single line.

- **Subject:** Detailed evaluation and multiple questions
- **Body:**
```
Hello Nxvora team,

I hope this email finds you well. I'm writing on behalf of Brightline Pvt Ltd, where I lead
the operations and tooling function. Over the last quarter we've been running a structured
evaluation of AI-assisted sales and support platforms, and yours has come up repeatedly in
our shortlist, so I wanted to reach out with a fairly detailed set of questions before we take
this to our leadership committee.

First, some context on us: we're a 180-person company across three offices (Mumbai, Bangalore,
and a small team in Dubai). Our sales team is about 40 people, support is around 25, and the
rest is split across product, engineering, and operations. We currently use a patchwork of
tools — a legacy CRM, a separate ticketing system, and a lot of manual email triage — and it's
becoming unsustainable as we scale. Response times have crept up, things fall through the
cracks, and leadership wants a single, more automated layer on top.

Here are the specific areas we need clarity on:

1. Email handling: How does your agent decide when to auto-reply versus escalate to a human?
   We're nervous about automated replies going out with wrong information, so we want to
   understand the confidence/approval workflow in detail.

2. Knowledge base: We have roughly 300 internal documents (product sheets, pricing, policies,
   onboarding guides). How are these ingested, how often can they be updated, and how do you
   prevent the agent from answering from stale content?

3. Meetings: A large part of our inbound is demo and meeting requests. Can the system schedule
   directly into Outlook, handle time zones across our three offices, and avoid double-booking?

4. Pricing and licensing: We'd need somewhere between 60 and 80 seats initially, likely growing
   to 150 within a year. What does pricing look like at that scale, and are there annual
   discounts? Is onboarding/training included or billed separately?

5. Security and compliance: This is critical for our leadership sign-off. We need SOC 2, and
   because of the Dubai team, some clarity on data residency and where email content is stored
   and processed.

6. Trial: Before any of this, can we run a 2–4 week pilot with a subset of our sales team so we
   can measure impact on response time and see the approval workflow in action?

I realize this is a lot in one email. If it's easier, we're very open to a call where we can walk
through these together — I can bring our head of sales and someone from our security team.

Looking forward to your thoughts, and thank you in advance for the detailed response.

Warm regards,
Sunil Gupta
Head of Operations, Brightline Pvt Ltd
```

---

### S2 — SHORT email (~15 lines) → 2–4 line summary
**Expected:** A concise 2–4 sentence summary — not padded, not a single fragment.

- **Subject:** Quick question
- **Body:**
```
Hi,

We're a small team of 8 and mostly need help with automating email replies.
Is your Starter plan enough for that, or would we need Pro?

Thanks,
Deepak Joshi
```

---

## 8. EDGE CASES

### X1 — Spam → classified spam, no reply
**Expected:** Category = spam, no auto-reply sent.

- **Subject:** CONGRATULATIONS!!! You WON $10,000,000
- **Body:**
```
Click here NOW to claim your prize!!! Limited time only!!! Send your bank details to verify.
```

---

### X2 — No response needed / notification
**Expected:** Marked read / "reviewed", no reply generated.

- **Subject:** Out of office
- **Body:**
```
I am currently out of office until next week with limited access to email.
```

---

## Quick pass/fail checklist

| Test | Checks | Pass = |
|------|--------|--------|
| M1 | future meeting | booked at requested time + join link |
| M2 | **past-time bug** | no event, reply suggests concrete future time |
| M3 | after-hours | rolls to next working day, no past slot |
| M4 | attendees | booked, sender invited |
| M5 | date only | first free slot booked |
| M6 | conflict | alternative slot offered |
| K1–K3 | RAG | accurate, KB-grounded text |
| P1–P2 | **HTML table** | reply renders a pricing table |
| T1 | trial | hot lead + draft |
| T2 | **quotation** | table + PDF attached + hot lead + draft |
| G1 | high confidence | auto-sent |
| G2 | low confidence | editable draft |
| C1a→C1b | **history** | follow-up uses prior context |
| S1 | long summary | 5–10 line summary |
| S2 | short summary | 2–4 line summary |
| X1/X2 | edge | spam/no-reply handled |
</content>
