from django.urls import path
from . import views

app_name = "inbox"

urlpatterns = [
    path("", views.inbox_list, name="list"),
    path("preview/", views.refresh_preview, name="preview"),
    path("compose/", views.compose, name="compose"),
    path("<int:pk>/", views.email_detail, name="detail"),
]
