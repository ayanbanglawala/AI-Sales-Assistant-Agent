from django.urls import path
from . import views

app_name = "calendarapp"

urlpatterns = [
    path("", views.calendar_view, name="calendar"),
    path("api/events/", views.events_api, name="events_api"),
    path("new/", views.create_meeting, name="create"),
]
