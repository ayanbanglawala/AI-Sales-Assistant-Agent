from datetime import timedelta

from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.conf import settings

from core.models import AgentRunState, ProcessedEmail, ActivityLog, CalendarEventCache, Conversation
from core import agent_bridge
from core.agent_runner import runner


def home(request):
    state = AgentRunState.load()
    today = timezone.now().date()

    recent_emails = ProcessedEmail.objects.all()[:6]
    recent_activity = ActivityLog.objects.all()[:8]

    try:
        upcoming_events = list(agent_bridge.sync_calendar(top=20)[:5])
        calendar_error = None
    except Exception as e:
        upcoming_events = list(CalendarEventCache.objects.filter(start__gte=timezone.now()).order_by("start")[:5])
        calendar_error = str(e)

    now = timezone.now()
    for ev in upcoming_events:
        ev.can_join = bool(ev.join_url) and (ev.start - now <= timedelta(minutes=10)) and (now <= ev.end)

    kpis = {
        "emails_today": ProcessedEmail.objects.filter(received_at__date=today).count(),
        "meetings_total": state.total_meetings_scheduled,
        "replies_total": state.total_replies_sent,
        "active_conversations": Conversation.objects.count(),
    }

    context = {
        "state": state,
        "kpis": kpis,
        "recent_emails": recent_emails,
        "recent_activity": recent_activity,
        "upcoming_events": upcoming_events,
        "calendar_error": calendar_error,
        "page": "dashboard",
    }
    return render(request, "dashboard/home.html", context)


def toggle_agent(request):
    if request.method != "POST":
        return redirect("dashboard:home")

    action = request.POST.get("action")
    if action == "start":
        if runner.start():
            messages.success(request, "Agent started — monitoring your inbox in the background.")
        else:
            messages.info(request, "Agent is already running.")
    elif action == "stop":
        runner.stop()
        messages.warning(request, "Agent stopped.")

    return redirect(request.POST.get("next") or "dashboard:home")


def api_status(request):
    state = AgentRunState.load()
    return JsonResponse({
        "is_running": runner.is_running,
        "last_cycle_at": state.last_cycle_at.isoformat() if state.last_cycle_at else None,
        "total_emails_processed": state.total_emails_processed,
        "total_meetings_scheduled": state.total_meetings_scheduled,
        "total_replies_sent": state.total_replies_sent,
        "last_error": state.last_error,
    })


def api_notifications(request):
    """Meetings starting within MEETING_REMINDER_MINUTES that haven't been
    pushed to the browser yet."""
    now = timezone.now()
    window_end = now + timedelta(minutes=settings.MEETING_REMINDER_MINUTES)

    due = CalendarEventCache.objects.filter(
        start__gte=now, start__lte=window_end, reminder_sent=False,
    ).order_by("start")

    payload = []
    for ev in due:
        payload.append({
            "id": ev.id,
            "subject": ev.subject,
            "start": ev.start.isoformat(),
            "minutes_until": int((ev.start - now).total_seconds() // 60),
            "location": ev.location,
        })
        ev.reminder_sent = True
        ev.save(update_fields=["reminder_sent"])

    return JsonResponse({"notifications": payload})
