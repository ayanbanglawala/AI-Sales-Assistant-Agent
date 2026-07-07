from django.shortcuts import render
from core import agent_bridge


def analytics_home(request):
    data = agent_bridge.get_analytics()
    return render(request, "analytics/home.html", {**data, "page": "analytics"})
