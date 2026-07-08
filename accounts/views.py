from django.shortcuts import render, redirect
from django.urls import reverse
from django.contrib import messages
from django.conf import settings

from core import agent_bridge


def _redirect_uri(request):
    return request.build_absolute_uri(reverse("accounts:ms_callback"))


def login_view(request):
    # Already signed in (and token still valid)? Skip straight to dashboard.
    if request.session.get("ms_signed_in") and agent_bridge.is_outlook_logged_in():
        return redirect("dashboard:home")
    return render(request, "accounts/login.html")


def ms_login_start(request):
    try:
        flow, auth_url = agent_bridge.begin_ms_login(_redirect_uri(request))
    except Exception as e:
        messages.error(request, f"Could not start Microsoft sign-in: {e}")
        return redirect("accounts:login")

    request.session["ms_auth_flow"] = flow
    return redirect(auth_url)


def ms_callback(request):
    flow = request.session.get("ms_auth_flow")
    if not flow:
        messages.error(request, "Your sign-in session expired. Please try again.")
        return redirect("accounts:login")

    try:
        agent_bridge.complete_ms_login(flow, request.GET)
        profile = agent_bridge.get_current_ms_profile()
    except Exception as e:
        messages.error(
            request,
            "Microsoft sign-in failed: "
            f"{e}. If this mentions 'client_secret', double-check the Azure App "
            "Registration redirect URI is added under 'Mobile and desktop applications', "
            "NOT under 'Web' — see README.md.",
        )
        return redirect("accounts:login")

    request.session.pop("ms_auth_flow", None)
    request.session["ms_signed_in"] = True
    request.session["ms_user_name"] = profile["name"]
    request.session["ms_user_email"] = profile["email"]

    agent_bridge.ensure_workspace_matches_account(profile["email"])

    # Adopt the salesperson's own timezone for booking, availability & display.
    try:
        agent_bridge.set_agent_timezone(profile.get("timezone"))
    except Exception:
        pass

    agent_bridge.log_activity(f"{profile['name']} signed in via Microsoft.", level="success", source="auth")
    messages.success(request, f"Welcome, {profile['name'].split(' ')[0]}!")
    return redirect("dashboard:home")


def logout_view(request):
    from core.agent_runner import runner
    if runner.is_running:
        runner.stop()
    agent_bridge.logout_outlook()
    agent_bridge.log_activity(f"{request.session.get('ms_user_name', 'User')} signed out.", level="warning", source="auth")
    request.session.flush()
    messages.info(request, "You have been signed out.")
    return redirect("accounts:login")
