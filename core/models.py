from django.db import models
from django.utils import timezone


class AgentRunState(models.Model):
    """Singleton row tracking whether the background agent loop is active."""

    is_running = models.BooleanField(default=False)
    started_at = models.DateTimeField(null=True, blank=True)
    last_cycle_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")
    total_emails_processed = models.IntegerField(default=0)
    total_meetings_scheduled = models.IntegerField(default=0)
    total_replies_sent = models.IntegerField(default=0)
    total_drafts_pending = models.IntegerField(default=0)
    total_quotations_pending = models.IntegerField(default=0)
    total_knowledge_questions = models.IntegerField(default=0)
    connected_account_email = models.EmailField(blank=True, default="")

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)


class Conversation(models.Model):
    """One conversation thread per customer email address."""

    LEAD_STATUS_CHOICES = [
        ("hot",  "Hot Lead"),
        ("warm", "Warm Lead"),
        ("cold", "Cold Lead"),
        ("new",  "New"),
    ]

    customer_email = models.EmailField(unique=True)
    customer_name = models.CharField(max_length=255, blank=True, default="Unknown")
    company_name = models.CharField(max_length=255, blank=True, default="")
    last_subject = models.CharField(max_length=500, blank=True, default="")
    last_category = models.CharField(max_length=50, blank=True, default="")
    message_count = models.IntegerField(default=0)
    meetings_count = models.IntegerField(default=0)
    knowledge_questions = models.IntegerField(default=0)
    lead_status = models.CharField(max_length=10, choices=LEAD_STATUS_CHOICES, default="new")
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.customer_name} <{self.customer_email}>"

    def recalculate_lead_status(self):
        """Auto-set lead status based on engagement metrics."""
        score = 0
        score += min(self.message_count, 10) * 2
        score += min(self.meetings_count, 5) * 5
        score += min(self.knowledge_questions, 5) * 3
        if score >= 20:
            self.lead_status = "hot"
        elif score >= 8:
            self.lead_status = "warm"
        elif score >= 1:
            self.lead_status = "cold"
        else:
            self.lead_status = "new"
        self.save(update_fields=["lead_status"])


class Message(models.Model):
    """A single inbound or outbound message within a conversation."""

    DIRECTION_CHOICES = [("in", "Incoming"), ("out", "Outgoing")]

    conversation = models.ForeignKey(Conversation, related_name="messages", on_delete=models.CASCADE)
    direction = models.CharField(max_length=3, choices=DIRECTION_CHOICES)
    subject = models.CharField(max_length=500, blank=True, default="")
    body = models.TextField(blank=True, default="")
    category = models.CharField(max_length=50, blank=True, default="")
    timestamp = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["timestamp"]


class ProcessedEmail(models.Model):
    """Every email the agent has looked at — drives the Inbox page."""

    CATEGORY_CHOICES = [
        ("meeting_request", "Meeting Request"),
        ("sales_inquiry", "Sales Inquiry"),
        ("quotation", "Quotation Request"),
        ("faq", "FAQ"),
        ("follow_up", "Follow Up"),
        ("spam", "Spam"),
        ("other", "Other"),
    ]
    PRIORITY_CHOICES = [("high", "High"), ("medium", "Medium"), ("low", "Low")]

    message_id = models.CharField(max_length=512, unique=True)
    conversation = models.ForeignKey(Conversation, related_name="emails", on_delete=models.SET_NULL, null=True, blank=True)

    subject = models.CharField(max_length=500, blank=True, default="(No subject)")
    sender_email = models.EmailField(blank=True, default="")
    sender_name = models.CharField(max_length=255, blank=True, default="")
    received_at = models.DateTimeField(default=timezone.now)

    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default="other")
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="medium")
    summary = models.TextField(blank=True, default="")
    confidence = models.FloatField(default=0.0)

    requires_meeting = models.BooleanField(default=False)
    requires_rag = models.BooleanField(default=False)
    requires_reply = models.BooleanField(default=False)
    requires_quotation = models.BooleanField(default=False)

    action_taken = models.CharField(max_length=50, blank=True, default="")
    answered = models.BooleanField(default=False)
    success = models.BooleanField(default=True)
    error_message = models.TextField(blank=True, default="")
    processed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-received_at"]

    def __str__(self):
        return self.subject


class EmailDraft(models.Model):
    """AI-generated reply saved for human approval when confidence is below threshold."""

    STATUS_CHOICES = [
        ("pending",  "Pending Approval"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("sent",     "Sent"),
    ]

    processed_email = models.OneToOneField(
        ProcessedEmail, related_name="draft", on_delete=models.CASCADE,
    )
    to_address = models.EmailField()
    subject = models.CharField(max_length=500)
    body = models.TextField()
    confidence = models.FloatField(default=0.0)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Draft: {self.subject} ({self.status})"


class CalendarEventCache(models.Model):
    """Local cache of Outlook calendar events."""

    event_id = models.CharField(max_length=512, unique=True)
    subject = models.CharField(max_length=500, blank=True, default="")
    start = models.DateTimeField()
    end = models.DateTimeField()
    location = models.CharField(max_length=255, blank=True, default="")
    organizer = models.CharField(max_length=255, blank=True, default="")
    join_url = models.URLField(max_length=1000, blank=True, default="")
    is_all_day = models.BooleanField(default=False)
    created_by_agent = models.BooleanField(default=False)
    reminder_sent = models.BooleanField(default=False)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start"]


class ActivityLog(models.Model):
    """Audit trail / agent logs feed."""

    LEVEL_CHOICES = [("info", "Info"), ("success", "Success"), ("warning", "Warning"), ("error", "Error")]

    timestamp = models.DateTimeField(default=timezone.now)
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES, default="info")
    source = models.CharField(max_length=100, blank=True, default="agent")
    message = models.TextField()

    class Meta:
        ordering = ["-timestamp"]


class KnowledgeDocument(models.Model):
    """Company PDFs. Two kinds:

    - internal  : indexed into the RAG vector store; the agent READS these to
                  answer product / pricing / policy questions. Never sent out.
    - brochure  : open, shareable collateral (product one-pagers, pricing guide)
                  that the agent ATTACHES to outbound email replies. NOT indexed.
    """

    DOC_TYPE_CHOICES = [
        ("internal", "Internal Knowledge (agent answers from these)"),
        ("brochure", "Brochure / Attachment (sent with replies)"),
    ]

    filename = models.CharField(max_length=255)
    file = models.FileField(upload_to="knowledge_uploads/")
    doc_type = models.CharField(max_length=10, choices=DOC_TYPE_CHOICES, default="internal")
    size_bytes = models.IntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    indexed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"{self.filename} ({self.doc_type})"


class WorkspaceSettings(models.Model):
    """Singleton (pk=1) holding salesperson-configurable scheduling & quotation settings.

    The scheduling half (working hours/days) is mirrored into a JSON snapshot at
    ``agent_core/storage/scheduling_config.json`` by
    ``core.agent_bridge.write_scheduling_config`` so the Django-free ``agent_core``
    availability logic can read it without importing Django.
    """

    # --- Scheduling ---
    work_start = models.TimeField(default="09:00")
    work_end = models.TimeField(default="18:00")
    # CSV of weekday ints, Monday=0 .. Sunday=6. Default Mon-Fri.
    working_days = models.CharField(max_length=20, default="0,1,2,3,4")
    min_notice_minutes = models.IntegerField(default=60)
    slot_granularity_minutes = models.IntegerField(default=30)
    proposal_count = models.IntegerField(default=3)
    slot_search_days = models.IntegerField(default=14)
    # IANA timezone name (e.g. "Asia/Kolkata"). Auto-detected from Microsoft at
    # login; used for booking, availability, display and customer-facing labels.
    timezone = models.CharField(max_length=64, default="Asia/Kolkata")

    # --- Quotation ---
    currency_symbol = models.CharField(max_length=8, default="₹")
    currency_code = models.CharField(max_length=8, default="INR")
    tax_label = models.CharField(max_length=32, default="GST")
    tax_rate = models.DecimalField(max_digits=6, decimal_places=2, default=18)
    quotation_validity_days = models.IntegerField(default=15)
    quotation_terms = models.TextField(
        blank=True,
        default="Prices are valid for the quotation period stated above. "
                "Taxes are included as shown. Delivery timelines confirmed on order.",
    )

    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def working_days_list(self):
        """Return the configured working weekdays as a list of ints (Mon=0)."""
        days = []
        for part in (self.working_days or "").split(","):
            part = part.strip()
            if part.isdigit():
                days.append(int(part))
        return days

    def __str__(self):
        return "Workspace Settings"


class Holiday(models.Model):
    """A single non-working date the agent must never propose for meetings."""

    date = models.DateField(unique=True)
    description = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return f"{self.date} — {self.description}" if self.description else str(self.date)


class MeetingRequest(models.Model):
    """Tracks the multi-turn state of a meeting negotiation with one customer.

    Created when the agent proposes candidate slots and is waiting for the
    customer to pick one; updated to ``scheduled`` once a slot is booked.
    """

    STATUS_CHOICES = [
        ("awaiting_selection", "Awaiting Selection"),
        ("scheduled", "Scheduled"),
        ("cancelled", "Cancelled"),
        ("expired", "Expired"),
    ]

    conversation = models.ForeignKey(
        Conversation, related_name="meeting_requests",
        on_delete=models.SET_NULL, null=True, blank=True,
    )
    customer_email = models.EmailField(db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="awaiting_selection")
    proposed_slots = models.JSONField(default=list, blank=True)  # list of ISO datetime strings
    purpose = models.CharField(max_length=500, blank=True, default="")
    duration_minutes = models.IntegerField(default=30)
    requested_start = models.DateTimeField(null=True, blank=True)
    scheduled_event_id = models.CharField(max_length=512, blank=True, default="")
    scheduled_start = models.DateTimeField(null=True, blank=True)
    join_url = models.URLField(max_length=1000, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"MeetingRequest {self.customer_email} ({self.status})"


class Quotation(models.Model):
    """AI-generated quotation held for salesperson review before it is emailed."""

    STATUS_CHOICES = [
        ("pending",  "Pending Approval"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("sent",     "Sent"),
    ]

    processed_email = models.OneToOneField(
        ProcessedEmail, related_name="quotation", on_delete=models.CASCADE,
    )
    conversation = models.ForeignKey(
        Conversation, related_name="quotations",
        on_delete=models.SET_NULL, null=True, blank=True,
    )
    to_address = models.EmailField()
    customer_name = models.CharField(max_length=255, blank=True, default="")
    subject = models.CharField(max_length=500)
    body = models.TextField()  # editable email text (may contain a pipe-table)
    line_items = models.JSONField(default=list, blank=True)  # [{description, quantity, unit_price, line_total}]
    currency_symbol = models.CharField(max_length=8, default="₹")
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax_rate = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Quotation: {self.subject} ({self.status})"