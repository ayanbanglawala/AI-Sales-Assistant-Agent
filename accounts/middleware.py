from django.shortcuts import redirect
from django.urls import reverse

EXEMPT_PREFIXES = ("/accounts/", "/admin/", "/static/", "/media/")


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
