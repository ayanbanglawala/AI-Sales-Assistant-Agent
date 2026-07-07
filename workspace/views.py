"""Settings page — lets the salesperson manage working hours, working days,
holidays and quotation defaults. Every save re-writes the JSON snapshot that the
Django-free agent_core scheduling logic reads, so changes take effect on the very
next agent cycle."""

from datetime import datetime

from django.shortcuts import render, redirect
from django.contrib import messages

from core.models import WorkspaceSettings, Holiday
from core import agent_bridge

WEEKDAYS = [
    (0, "Monday"), (1, "Tuesday"), (2, "Wednesday"), (3, "Thursday"),
    (4, "Friday"), (5, "Saturday"), (6, "Sunday"),
]


def _parse_time(value, fallback):
    try:
        hh, mm = str(value).split(":")[:2]
        return f"{int(hh):02d}:{int(mm):02d}"
    except (ValueError, AttributeError):
        return fallback


def settings_home(request):
    ws = WorkspaceSettings.load()

    if request.method == "POST":
        action = request.POST.get("action", "save_settings")

        if action == "add_holiday":
            raw = request.POST.get("holiday_date", "").strip()
            desc = request.POST.get("holiday_description", "").strip()
            try:
                d = datetime.strptime(raw, "%Y-%m-%d").date()
                Holiday.objects.get_or_create(date=d, defaults={"description": desc})
                messages.success(request, f"Holiday added: {d:%d %b %Y}.")
            except (ValueError, TypeError):
                messages.error(request, "Please pick a valid holiday date.")
            agent_bridge.write_scheduling_config()
            return redirect("workspace:settings")

        if action == "delete_holiday":
            hid = request.POST.get("holiday_id")
            Holiday.objects.filter(pk=hid).delete()
            messages.warning(request, "Holiday removed.")
            agent_bridge.write_scheduling_config()
            return redirect("workspace:settings")

        # --- Save the main settings form ---
        ws.work_start = _parse_time(request.POST.get("work_start"), "09:00")
        ws.work_end = _parse_time(request.POST.get("work_end"), "18:00")

        days = request.POST.getlist("working_days")
        clean_days = sorted({int(d) for d in days if d.isdigit() and 0 <= int(d) <= 6})
        ws.working_days = ",".join(str(d) for d in clean_days) if clean_days else "0,1,2,3,4"

        def _int(name, default):
            try:
                return max(0, int(request.POST.get(name, default)))
            except (ValueError, TypeError):
                return default

        ws.min_notice_minutes = _int("min_notice_minutes", 60)
        ws.slot_granularity_minutes = _int("slot_granularity_minutes", 30) or 30
        ws.proposal_count = _int("proposal_count", 3) or 3
        ws.slot_search_days = _int("slot_search_days", 14) or 14

        # Quotation defaults
        ws.currency_symbol = (request.POST.get("currency_symbol", "₹").strip() or "₹")[:8]
        ws.currency_code = (request.POST.get("currency_code", "INR").strip() or "INR")[:8]
        ws.tax_label = (request.POST.get("tax_label", "GST").strip() or "GST")[:32]
        try:
            ws.tax_rate = max(0, float(request.POST.get("tax_rate", 18)))
        except (ValueError, TypeError):
            ws.tax_rate = 18
        ws.quotation_validity_days = _int("quotation_validity_days", 15)
        ws.quotation_terms = request.POST.get("quotation_terms", "").strip()

        ws.save()
        agent_bridge.write_scheduling_config()
        messages.success(request, "Settings saved. The agent will use them on its next cycle.")
        return redirect("workspace:settings")

    selected_days = set(ws.working_days_list())
    weekday_options = [
        {"value": v, "label": label, "checked": v in selected_days}
        for v, label in WEEKDAYS
    ]

    return render(request, "workspace/settings.html", {
        "ws": ws,
        "weekday_options": weekday_options,
        "holidays": Holiday.objects.all(),
        "page": "settings",
    })
