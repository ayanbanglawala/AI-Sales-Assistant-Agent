from django.contrib import admin
from core.models import (
    AgentRunState, Conversation, Message, ProcessedEmail,
    CalendarEventCache, ActivityLog, KnowledgeDocument,
)

admin.site.register(AgentRunState)
admin.site.register(Conversation)
admin.site.register(Message)
admin.site.register(ProcessedEmail)
admin.site.register(CalendarEventCache)
admin.site.register(ActivityLog)
admin.site.register(KnowledgeDocument)
