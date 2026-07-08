from django.conf import settings
from core.models import AgentRunState, WorkspaceSettings


def _tz_info():
    """Return (iana_name, short_label) for the agent's timezone, e.g.
    ("Asia/Kolkata", "IST"). Falls back gracefully."""
    import pytz
    from datetime import datetime
    tz_name = "Asia/Kolkata"
    try:
        tz_name = WorkspaceSettings.load().timezone or "Asia/Kolkata"
    except Exception:
        pass
    try:
        now = datetime.now(pytz.timezone(tz_name))
        abbr = now.strftime("%Z")
        if abbr and not abbr.startswith(("+", "-")) and not abbr[0].isdigit():
            return tz_name, abbr
        offset = now.utcoffset()
        if offset is not None:
            mins = int(offset.total_seconds() // 60)
            sign = "+" if mins >= 0 else "-"
            hh, mm = divmod(abs(mins), 60)
            return tz_name, f"GMT{sign}{hh}" + (f":{mm:02d}" if mm else "")
    except Exception:
        pass
    return tz_name, ""


def nxvora_context(request):
    try:
        state = AgentRunState.load()
    except Exception:
        state = None

    tz_name, tz_label = _tz_info()

    return {
        "COMPANY_NAME": settings.COMPANY_NAME,
        "PRODUCT_NAME": settings.PRODUCT_NAME,
        "agent_state": state,
        "ms_logged_in": bool(request.session.get("ms_signed_in")),
        "ms_user_name": request.session.get("ms_user_name", ""),
        "ms_user_email": request.session.get("ms_user_email", ""),
        "agent_tz_name": tz_name,
        "agent_tz_label": tz_label,
    }
