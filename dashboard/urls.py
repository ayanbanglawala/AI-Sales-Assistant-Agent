from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.home, name="home"),
    path("agent/toggle/", views.toggle_agent, name="toggle_agent"),
    path("api/status/", views.api_status, name="api_status"),
    path("api/notifications/", views.api_notifications, name="api_notifications"),
]
