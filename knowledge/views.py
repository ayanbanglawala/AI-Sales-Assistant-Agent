from django.shortcuts import render, redirect
from django.contrib import messages

from core.models import KnowledgeDocument
from core import agent_bridge


def knowledge_home(request):
    docs = KnowledgeDocument.objects.all()
    answer = None
    question = ""

    if request.method == "POST" and request.POST.get("form") == "ask":
        question = request.POST.get("question", "").strip()
        if question:
            try:
                result = agent_bridge.ask_knowledge_base(question)
                answer = result["answer"]
            except Exception as e:
                messages.error(request, f"Knowledge base error: {e}")

    return render(request, "knowledge/home.html", {
        "docs": docs, "answer": answer, "question": question, "page": "knowledge",
    })


def upload_document(request):
    if request.method == "POST" and request.FILES.get("file"):
        f = request.FILES["file"]
        if not f.name.lower().endswith(".pdf"):
            messages.error(request, "Only PDF files are supported.")
            return redirect("knowledge:home")

        import shutil
        from pathlib import Path
        from django.conf import settings as dj_settings

        dest_dir = Path(dj_settings.AGENT_CORE_DIR) / "knowledge_base" / "company"
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / f.name
        with open(dest_path, "wb") as out:
            for chunk in f.chunks():
                out.write(chunk)

        KnowledgeDocument.objects.create(filename=f.name, file=f, size_bytes=f.size)
        agent_bridge.log_activity(f"Document uploaded: {f.name}", level="info", source="knowledge")
        messages.success(request, f"'{f.name}' uploaded. Click 'Rebuild Knowledge Base' to index it.")

    return redirect("knowledge:home")


def rebuild(request):
    if request.method == "POST":
        try:
            result = agent_bridge.rebuild_knowledge_index()
            messages.success(request, f"Knowledge base rebuilt — {result['chunks']} chunks indexed.")
        except Exception as e:
            messages.error(request, f"Rebuild failed: {e}")
    return redirect("knowledge:home")
