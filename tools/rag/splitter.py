from langchain_text_splitters import RecursiveCharacterTextSplitter


class KnowledgeSplitter:
    """
    Splits loaded documents into smaller chunks
    for embedding and retrieval.
    """

    def __init__(
        self,
        chunk_size=800,
        chunk_overlap=150,
    ):

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=[
                "\n\n",
                "\n",
                ". ",
                " ",
                "",
            ],
        )

    def split(self, documents):
        """
        Split LangChain Documents into chunks.

        Args:
            documents (list)

        Returns:
            list
        """

        chunks = self.splitter.split_documents(
            documents
        )

        print("=" * 80)
        print("DOCUMENT SPLITTING")
        print("=" * 80)

        print(f"Original Documents : {len(documents)}")
        print(f"Generated Chunks   : {len(chunks)}")

        return chunks