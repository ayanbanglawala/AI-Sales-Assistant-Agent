from django.shortcuts import render
from django.core.paginator import Paginator

from core.models import ActivityLog


def activity_list(request):
    qs = ActivityLog.objects.all()
    level = request.GET.get("level")
    if level:
        qs = qs.filter(level=level)

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "activity/list.html", {
        "page_obj": page_obj, "current_level": level or "", "page": "activity",
    })
