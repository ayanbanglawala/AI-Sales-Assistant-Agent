from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.paginator import Paginator

from core.models import EmailDraft
from core import agent_bridge


def draft_list(request):
    qs = EmailDraft.objects.all()
    status = request.GET.get("status", "pending")
    if status:
        qs = qs.filter(status=status)
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))
    pending_count = EmailDraft.objects.filter(status="pending").count()
    return render(request, "drafts/list.html", {
        "page_obj": page_obj,
        "current_status": status,
        "pending_count": pending_count,
        "page": "inbox",
    })


def draft_review(request, pk):
    draft = get_object_or_404(EmailDraft, pk=pk)
    if request.method == "POST":
        action = request.POST.get("action")
        notes = request.POST.get("notes", "")
        # Allow editing the body before approving
        edited_body = request.POST.get("body", "").strip()
        if edited_body and edited_body != draft.body:
            draft.body = edited_body
            draft.save(update_fields=["body"])

        if action == "approve":
            try:
                agent_bridge.approve_draft(pk, notes)
                messages.success(request, f"Draft approved and sent to {draft.to_address}.")
            except Exception as e:
                messages.error(request, f"Could not send: {e}")
        elif action == "reject":
            agent_bridge.reject_draft(pk, notes)
            messages.warning(request, "Draft rejected.")
        return redirect("drafts:list")

    return render(request, "drafts/review.html", {"draft": draft, "page": "inbox"})
