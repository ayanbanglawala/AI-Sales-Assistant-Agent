from django.conf import settings
from core.models import AgentRunState


def nxvora_context(request):
    try:
        state = AgentRunState.load()
    except Exception:
        state = None

    return {
        "COMPANY_NAME": settings.COMPANY_NAME,
        "PRODUCT_NAME": settings.PRODUCT_NAME,
        "agent_state": state,
        "ms_logged_in": bool(request.session.get("ms_signed_in")),
        "ms_user_name": request.session.get("ms_user_name", ""),
        "ms_user_email": request.session.get("ms_user_email", ""),
    }
