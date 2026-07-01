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

    # The Outlook account this workspace's data (inbox, customers, calendar,
    # activity log) currently belongs to. Used to detect "a different
    # Microsoft account just signed in" so stale data from a previous
    # account never leaks into the new one.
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

    customer_email = models.EmailField(unique=True)
    customer_name = models.CharField(max_length=255, blank=True, default="Unknown")
    company_name = models.CharField(max_length=255, blank=True, default="")
    last_subject = models.CharField(max_length=500, blank=True, default="")
    last_category = models.CharField(max_length=50, blank=True, default="")
    message_count = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.customer_name} <{self.customer_email}>"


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

    requires_meeting = models.BooleanField(default=False)
    requires_rag = models.BooleanField(default=False)
    requires_reply = models.BooleanField(default=False)

    action_taken = models.CharField(max_length=50, blank=True, default="")
    answered = models.BooleanField(default=False)
    success = models.BooleanField(default=True)
    error_message = models.TextField(blank=True, default="")

    processed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-received_at"]

    def __str__(self):
        return self.subject


class CalendarEventCache(models.Model):
    """Local cache of Outlook calendar events, refreshed by the agent so the
    Calendar page can update live without re-authenticating Graph on every poll."""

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
    """Company PDFs uploaded into the RAG knowledge base."""

    filename = models.CharField(max_length=255)
    file = models.FileField(upload_to="knowledge_uploads/")
    size_bytes = models.IntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    indexed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return self.filename
