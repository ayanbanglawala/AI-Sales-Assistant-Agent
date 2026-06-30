from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
import config


class KnowledgeLoader:
    """
    Loads all PDF documents from the knowledge base.

    Responsibilities
    ----------------
    - Find PDFs
    - Load PDFs
    - Return LangChain Documents
    """

class KnowledgeLoader:

    def __init__(self, knowledge_path=None):

        self.knowledge_path = Path(knowledge_path).resolve() if knowledge_path else (config.BASE_DIR / "knowledge_base")

        print("=" * 80)
        print("Current Working Directory")
        print(Path.cwd())
        print("=" * 80)
        print("KNOWLEDGE PATH")
        print(self.knowledge_path)
        print("Exists :", self.knowledge_path.exists())
        print("=" * 80)

    def get_pdf_files(self):

        pdf_files = list(self.knowledge_path.rglob("*.pdf"))

        print("\nFound PDF Files:\n")

        for pdf in pdf_files:
            print(pdf)

        return pdf_files

    def load_documents(self):

        documents = []

        pdf_files = self.get_pdf_files()

        print("=" * 80)
        print("LOADING KNOWLEDGE BASE")
        print("=" * 80)

        print(f"PDF Files Found : {len(pdf_files)}")
        print()

        for pdf in pdf_files:

            print(f"Loading : {pdf.name}")

            loader = PyPDFLoader(str(pdf))

            docs = loader.load()

            print(f"Pages : {len(docs)}")

            documents.extend(docs)

        print()
        print("=" * 80)
        print(f"Total Documents : {len(documents)}")
        print("=" * 80)

        return documents