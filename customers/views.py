from django.shortcuts import render, get_object_or_404

from core.models import Conversation


def customer_list(request):
    qs = Conversation.objects.all()
    search = request.GET.get("q")
    if search:
        qs = qs.filter(customer_email__icontains=search) | qs.filter(customer_name__icontains=search)

    return render(request, "customers/list.html", {"conversations": qs, "search": search or "", "page": "customers"})


def customer_detail(request, pk):
    convo = get_object_or_404(Conversation, pk=pk)
    messages_qs = convo.messages.all()
    emails_qs = convo.emails.all()
    return render(request, "customers/detail.html", {
        "convo": convo, "thread": messages_qs, "emails": emails_qs, "page": "customers",
    })
