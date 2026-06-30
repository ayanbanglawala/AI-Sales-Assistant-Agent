from pathlib import Path

from langchain_community.vectorstores import FAISS

from tools.rag.embeddings import EmbeddingModel
import config


class KnowledgeVectorStore:
    """
    Handles FAISS Vector Store.

    Responsibilities
    ----------------
    - Create vector database
    - Save vector database
    - Load vector database
    - Similarity search
    """

    def __init__(self, db_path=None):

        self.db_path = Path(db_path) if db_path else (config.BASE_DIR / "vector_store")

        self.embedding = EmbeddingModel().get_embedding_model()

        self.vector_store = None

    def create(self, chunks):
        """
        Create FAISS index from document chunks.
        """

        print("=" * 80)
        print("CREATING VECTOR DATABASE")
        print("=" * 80)

        self.vector_store = FAISS.from_documents(
            documents=chunks,
            embedding=self.embedding,
        )

        print(f"Indexed Chunks : {len(chunks)}")

        return self.vector_store

    def save(self):
        """
        Save FAISS index locally.
        """

        if self.vector_store is None:
            raise Exception("Vector Store not created.")

        self.db_path.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.vector_store.save_local(
            str(self.db_path)
        )

        print()
        print("=" * 80)
        print("VECTOR DATABASE SAVED")
        print(self.db_path.resolve())
        print("=" * 80)

    def load(self):
        """
        Load existing FAISS database.
        """

        print("=" * 80)
        print("LOADING VECTOR DATABASE")
        print("=" * 80)

        self.vector_store = FAISS.load_local(
            folder_path=str(self.db_path),
            embeddings=self.embedding,
            allow_dangerous_deserialization=True,
        )

        print("Vector Database Loaded")

        return self.vector_store

    def similarity_search(
        self,
        query,
        k=4,
    ):
        """
        Search similar chunks.
        """

        if self.vector_store is None:
            raise Exception(
                "Load vector database first."
            )

        return self.vector_store.similarity_search(
            query=query,
            k=k,
        )