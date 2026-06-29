from langchain_huggingface import HuggingFaceEmbeddings


class EmbeddingModel:
    """
    Handles embedding generation for the knowledge base.

    Uses a completely free local embedding model.
    """

    def __init__(self):

        print("=" * 80)
        print("LOADING EMBEDDING MODEL")
        print("=" * 80)

        self.embedding = HuggingFaceEmbeddings(

            model_name="BAAI/bge-small-en-v1.5",

            model_kwargs={
                "device": "cpu"
            },

            encode_kwargs={
                "normalize_embeddings": True
            },
        )

        print("Embedding Model Loaded")
        print()

    def get_embedding_model(self):
        """
        Returns the embedding model instance.
        """

        return self.embedding

    def embed_query(self, text: str):
        """
        Embed a user query.
        """

        return self.embedding.embed_query(text)

    def embed_documents(self, texts):
        """
        Embed multiple documents.
        """

        return self.embedding.embed_documents(texts)