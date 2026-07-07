from django.shortcuts import render, redirect
from django.contrib import messages

from core.models import KnowledgeDocument
from core import agent_bridge


def knowledge_home(request):
    internal_docs = KnowledgeDocument.objects.filter(doc_type="internal")
    brochure_docs = KnowledgeDocument.objects.filter(doc_type="brochure")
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
        "internal_docs": internal_docs,
        "brochure_docs": brochure_docs,
        "answer": answer, "question": question, "page": "knowledge",
    })


def upload_document(request):
    if request.method == "POST" and request.FILES.getlist("file"):
        import shutil
        from pathlib import Path
        from django.conf import settings as dj_settings

        files = request.FILES.getlist("file")
        # Which shelf does this upload belong to: internal knowledge (indexed and
        # read by the agent) or brochure (attached to replies, never indexed)?
        doc_type = request.POST.get("doc_type", "internal")
        if doc_type not in ("internal", "brochure"):
            doc_type = "internal"
        dest_dir = agent_bridge.kb_dir_for(doc_type)
        dest_dir.mkdir(parents=True, exist_ok=True)

        saved, skipped = [], []
        for f in files:
            if not f.name.lower().endswith(".pdf"):
                skipped.append(f.name)
                continue

            dest_path = dest_dir / f.name
            with open(dest_path, "wb") as out:
                for chunk in f.chunks():
                    out.write(chunk)

            # Re-uploading the same filename replaces the old DB record instead
            # of creating a duplicate / colliding row.
            KnowledgeDocument.objects.filter(filename=f.name).delete()
            KnowledgeDocument.objects.create(
                filename=f.name, file=f, size_bytes=f.size, doc_type=doc_type,
            )
            saved.append(f.name)
            agent_bridge.log_activity(
                f"{doc_type.title()} document uploaded: {f.name}", level="info", source="knowledge",
            )

        if skipped:
            messages.error(request, f"Skipped non-PDF file(s): {', '.join(skipped)}.")

        if saved:
            if doc_type == "brochure":
                # Brochures aren't indexed - nothing to rebuild.
                messages.success(
                    request,
                    f"Uploaded {len(saved)} brochure(s). These will be attached to "
                    "relevant email replies automatically.",
                )
            else:
                try:
                    result = agent_bridge.rebuild_knowledge_index()
                    messages.success(
                        request,
                        f"Uploaded {len(saved)} document(s) and rebuilt the knowledge base — "
                        f"{result['chunks']} chunks indexed from {result['documents']} page(s).",
                    )
                except Exception as e:
                    messages.error(request, f"Uploaded {len(saved)} document(s), but indexing failed: {e}")

    return redirect("knowledge:home")


def delete_document(request, pk):
    if request.method == "POST":
        try:
            agent_bridge.delete_knowledge_document(pk)
            messages.success(request, "Document deleted and knowledge base rebuilt.")
        except Exception as e:
            messages.error(request, f"Could not delete document: {e}")
    return redirect("knowledge:home")


def rebuild(request):
    if request.method == "POST":
        try:
            result = agent_bridge.rebuild_knowledge_index()
            messages.success(request, f"Knowledge base rebuilt — {result['chunks']} chunks indexed.")
        except Exception as e:
            messages.error(request, f"Rebuild failed: {e}")
    return redirect("knowledge:home")