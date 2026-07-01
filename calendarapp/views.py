from datetime import datetime

from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone

from core.models import CalendarEventCache
from core import agent_bridge


def calendar_view(request):
    try:
        agent_bridge.sync_calendar(top=50)
        error = None
    except Exception as e:
        error = str(e)

    events = CalendarEventCache.objects.filter(start__gte=timezone.now() - timezone.timedelta(days=1)).order_by("start")
    return render(request, "calendarapp/calendar.html", {"events": events, "error": error, "page": "calendar"})


def events_api(request):
    """Polled by the calendar page every few seconds for live updates,
    without a full page reload."""
    events = CalendarEventCache.objects.filter(
        start__gte=timezone.now() - timezone.timedelta(days=1)
    ).order_by("start")

    data = [{
        "id": e.id,
        "subject": e.subject,
        "start": e.start.isoformat(),
        "end": e.end.isoformat(),
        "location": e.location,
        "organizer": e.organizer,
        "created_by_agent": e.created_by_agent,
        "is_all_day": e.is_all_day,
        "join_url": e.join_url,
    } for e in events]

    return JsonResponse({"events": data})


def create_meeting(request):
    if request.method == "POST":
        subject = request.POST.get("subject", "").strip()
        date = request.POST.get("date")
        time_ = request.POST.get("time")
        duration = int(request.POST.get("duration") or 30)
        location = request.POST.get("location") or "Online Meeting"
        attendees_raw = request.POST.get("attendees", "")
        attendees = [a.strip() for a in attendees_raw.split(",") if a.strip()]

        try:
            start = datetime.strptime(f"{date} {time_}", "%Y-%m-%d %H:%M")
            import pytz
            start = pytz.timezone("Asia/Kolkata").localize(start)
            end = start + timezone.timedelta(minutes=duration)
            agent_bridge.create_meeting_manually(subject, start, end, attendees, location)
            messages.success(request, f"Meeting '{subject}' scheduled.")
            return redirect("calendarapp:calendar")
        except Exception as e:
            messages.error(request, f"Could not create meeting: {e}")

    return render(request, "calendarapp/create.html", {"page": "calendar"})
