import json

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.paginator import Paginator

from core.models import Quotation
from core import agent_bridge


def quotation_list(request):
    qs = Quotation.objects.all()
    status = request.GET.get("status", "pending")
    if status:
        qs = qs.filter(status=status)
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))
    pending_count = Quotation.objects.filter(status="pending").count()
    return render(request, "quotations/list.html", {
        "page_obj": page_obj,
        "current_status": status,
        "pending_count": pending_count,
        "page": "quotations",
    })


def quotation_review(request, pk):
    quotation = get_object_or_404(Quotation, pk=pk)
    if request.method == "POST":
        action = request.POST.get("action")
        notes = request.POST.get("notes", "")

        # Allow the salesperson to edit the covering email text before approving.
        edited_subject = request.POST.get("subject", "").strip()
        if edited_subject and edited_subject != quotation.subject:
            quotation.subject = edited_subject
            quotation.save(update_fields=["subject"])

        edited_body = request.POST.get("body", "").strip()
        if edited_body:
            quotation.body = edited_body

        # Editable pricing table: the salesperson may have changed quantities
        # or unit prices in the table UI. Never trust client-side arithmetic
        # for money — recompute everything server-side from the raw
        # description/quantity/unit_price the browser sent, then rewrite the
        # pipe-table inside the body so the sent email always matches exactly.
        raw_items = request.POST.get("line_items_json", "").strip()
        if raw_items:
            from services.quotation_service import compute_totals, rebuild_body_table, extract_tax_label
            try:
                parsed = json.loads(raw_items)
            except (ValueError, TypeError):
                parsed = None
            if isinstance(parsed, list) and parsed:
                items, subtotal, tax_amount, total = compute_totals(parsed, quotation.tax_rate)
                tax_label = extract_tax_label(quotation.body)
                quotation.line_items = items
                quotation.subtotal = subtotal
                quotation.tax_amount = tax_amount
                quotation.total = total
                quotation.body = rebuild_body_table(
                    quotation.body, items, quotation.currency_symbol,
                    subtotal, quotation.tax_rate, tax_amount, total,
                    tax_label=tax_label,
                )

        quotation.save(update_fields=[
            "body", "line_items", "subtotal", "tax_amount", "total",
        ])

        if action == "approve":
            try:
                agent_bridge.approve_quotation(pk, notes)
                messages.success(request, f"Quotation approved and sent to {quotation.to_address}.")
            except Exception as e:
                messages.error(request, f"Could not send: {e}")
        elif action == "reject":
            agent_bridge.reject_quotation(pk, notes)
            messages.warning(request, "Quotation rejected.")
        return redirect("quotations:list")

    return render(request, "quotations/review.html", {
        "quotation": quotation,
        "page": "quotations",
    })
