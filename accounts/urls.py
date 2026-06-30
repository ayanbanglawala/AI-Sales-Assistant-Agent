from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("microsoft/start/", views.ms_login_start, name="ms_login_start"),
    path("microsoft/callback/", views.ms_callback, name="ms_callback"),
    path("logout/", views.logout_view, name="logout"),
]
