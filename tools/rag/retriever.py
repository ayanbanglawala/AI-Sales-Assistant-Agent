from tools.rag.vector_store import KnowledgeVectorStore


class KnowledgeRetriever:
    """
    Handles document retrieval from the vector database.

    Responsibilities
    ----------------
    - Load vector database
    - Retrieve relevant documents
    - Return retrieved context
    """

    def __init__(self):

        self.vector_store = KnowledgeVectorStore()

        self.vector_store.load()

    def retrieve(
        self,
        query: str,
        k: int = 4,
    ):
        """
        Retrieve relevant documents.

        Args:
            query (str)
            k (int)

        Returns:
            list[Document]
        """

        print("=" * 80)
        print("KNOWLEDGE RETRIEVAL")
        print("=" * 80)

        print(f"Query : {query}")

        documents = self.vector_store.similarity_search(
            query=query,
            k=k,
        )

        print(f"Retrieved : {len(documents)} document(s)")

        return documents

    def get_context(
        self,
        query: str,
        k: int = 4,
    ):
        """
        Returns retrieved documents as one text block.

        Useful for passing into the LLM.
        """

        docs = self.retrieve(
            query=query,
            k=k,
        )

        context = "\n\n".join(
            doc.page_content
            for doc in docs
        )

        return context