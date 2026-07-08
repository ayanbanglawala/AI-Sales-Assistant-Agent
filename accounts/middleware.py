from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone as dj_tz

EXEMPT_PREFIXES = ("/accounts/", "/admin/", "/static/", "/media/")


class AgentTimezoneMiddleware:
    """Activate the agent's configured timezone for the duration of each request
    so all template ``|date`` filters render in the salesperson's own timezone
    (fetched from Microsoft at login) rather than the hardcoded project default."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            import pytz
            from core.models import WorkspaceSettings
            tz_name = WorkspaceSettings.load().timezone or "Asia/Kolkata"
            dj_tz.activate(pytz.timezone(tz_name))
        except Exception:
            dj_tz.deactivate()
        try:
            return self.get_response(request)
        finally:
            dj_tz.deactivate()


class MicrosoftLoginRequiredMiddleware:
    """
    Keeps the whole product behind Microsoft sign-in. Once the user has
    signed in, the MSAL token cache (storage/ms_token_cache.bin) plus the
    Django session keep them signed in until they explicitly log out —
    no repeated logins on every request or page refresh.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path

        if any(path.startswith(p) for p in EXEMPT_PREFIXES):
            return self.get_response(request)

        if not request.session.get("ms_signed_in"):
            return redirect(reverse("accounts:login"))

        return self.get_response(request)
