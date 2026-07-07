"""
sync_kb  -  reconcile the KnowledgeDocument table with the PDFs on disk.

Scans knowledge_base/internal/ and knowledge_base/brochures/, creates/updates a
KnowledgeDocument row for every PDF (tagged with the right doc_type), removes rows
whose files are gone, then rebuilds the FAISS index from the internal docs.

Run after generate_company_pdfs.py, or any time you add PDFs by hand:

    python manage.py sync_kb
"""

from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand

from core import agent_bridge
from core.models import KnowledgeDocument


class Command(BaseCommand):
    help = "Sync KnowledgeDocument rows with PDFs on disk and rebuild the index."

    def handle(self, *args, **options):
        folders = {
            "internal": agent_bridge.internal_kb_dir(),
            "brochure": agent_bridge.brochures_dir(),
        }

        seen = set()
        for doc_type, folder in folders.items():
            folder.mkdir(parents=True, exist_ok=True)
            for pdf in sorted(folder.glob("*.pdf")):
                seen.add(pdf.name)
                doc, created = KnowledgeDocument.objects.get_or_create(
                    filename=pdf.name,
                    defaults={"doc_type": doc_type, "size_bytes": pdf.stat().st_size},
                )
                # Keep type/size in sync on re-runs.
                changed = False
                if doc.doc_type != doc_type:
                    doc.doc_type = doc_type
                    changed = True
                if doc.size_bytes != pdf.stat().st_size:
                    doc.size_bytes = pdf.stat().st_size
                    changed = True
                if not doc.file:
                    with pdf.open("rb") as fh:
                        doc.file.save(pdf.name, File(fh), save=False)
                    changed = True
                if changed or created:
                    doc.save()
                self.stdout.write(f"  {'+' if created else '~'} {doc_type:8} {pdf.name}")

        # Drop DB rows whose files no longer exist on disk.
        removed = KnowledgeDocument.objects.exclude(filename__in=seen)
        for doc in removed:
            self.stdout.write(f"  - removed stale row: {doc.filename}")
        removed.delete()

        self.stdout.write("Rebuilding FAISS index from internal docs...")
        result = agent_bridge.rebuild_knowledge_index()
        self.stdout.write(self.style.SUCCESS(
            f"Done. {result['chunks']} chunks from {result['documents']} pages indexed."
        ))
