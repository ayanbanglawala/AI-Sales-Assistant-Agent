import os, django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "webui.settings")
django.setup()

from core.models import ProcessedEmail, EmailDraft, AgentRunState
from tools.outlook.read_mail import OutlookMailReader

pe = ProcessedEmail.objects.all()
print("TOTAL ProcessedEmail rows:", pe.count())
print("By action_taken:")
from django.db.models import Count
for row in pe.values("action_taken").annotate(n=Count("id")).order_by("-n"):
    print("   ", row["action_taken"] or "(empty)", "->", row["n"])
print("answered=True:", pe.filter(answered=True).count(), " answered=False:", pe.filter(answered=False).count())
print("Pending drafts:", EmailDraft.objects.filter(status="pending").count())

print("\n--- Are the 14 unread already in ProcessedEmail? ---")
emails = OutlookMailReader().get_unread_emails(top=25)
for e in emails:
    exists = ProcessedEmail.objects.filter(message_id=e.id).exists()
    row = ProcessedEmail.objects.filter(message_id=e.id).first()
    print(f"  unread={repr(e.subject)[:35]:37} in_db={exists}  action={row.action_taken if row else '-'}")
