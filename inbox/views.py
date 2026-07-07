from django.shortcuts import render, redirect
from django.contrib import messages
from django.core.paginator import Paginator

from core.models import ProcessedEmail
from core import agent_bridge


def inbox_list(request):
    qs = ProcessedEmail.objects.select_related("draft").all()

    category = request.GET.get("category")
    if category:
        qs = qs.filter(category=category)

    answered = request.GET.get("answered")
    if answered == "yes":
        qs = qs.filter(answered=True)
    elif answered == "no":
        qs = qs.filter(answered=False)

    search = request.GET.get("q")
    if search:
        qs = qs.filter(subject__icontains=search)

    paginator = Paginator(qs, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "categories": ProcessedEmail.CATEGORY_CHOICES,
        "current_category": category or "",
        "current_answered": answered or "",
        "search": search or "",
        "page": "inbox",
    }
    return render(request, "inbox/list.html", context)


def refresh_preview(request):
    """Pulls unread mail straight from Outlook + classifies it live,
    without running the full send/schedule pipeline — a quick look-ahead."""
    try:
        preview = agent_bridge.fetch_unread_preview(top=15)
        error = None
    except Exception as e:
        preview = []
        error = str(e)

    context = {"preview": preview, "error": error, "page": "inbox"}
    return render(request, "inbox/preview.html", context)


def compose(request):
    if request.method == "POST":
        to = request.POST.get("to", "").strip()
        subject = request.POST.get("subject", "").strip()
        body = request.POST.get("body", "").strip()
        if not (to and subject and body):
            messages.error(request, "Recipient, subject and body are all required.")
        else:
            try:
                agent_bridge.send_custom_email(to, subject, body)
                messages.success(request, f"Email sent to {to}.")
                return redirect("inbox:list")
            except Exception as e:
                messages.error(request, f"Could not send email: {e}")

    return render(request, "inbox/compose.html", {"page": "inbox"})


def email_detail(request, pk):
    from django.shortcuts import get_object_or_404
    email = get_object_or_404(ProcessedEmail.objects.select_related("draft"), pk=pk)
    return render(request, "inbox/detail.html", {"email": email, "page": "inbox"})