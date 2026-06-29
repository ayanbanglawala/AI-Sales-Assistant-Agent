from langchain_core.prompts import ChatPromptTemplate
from langchain_mistralai import ChatMistralAI

from config import MISTRAL_API_KEY
from tools.rag.retriever import KnowledgeRetriever


class KnowledgeAnswerGenerator:
    """
    Generates answers using the company's knowledge base.

    Workflow
    --------
    Question
        ↓
    Retrieve Context
        ↓
    LLM
        ↓
    Answer
    """

    def __init__(self):

        self.retriever = KnowledgeRetriever()

        self.llm = ChatMistralAI(
            model="mistral-small-latest",
            api_key=MISTRAL_API_KEY,
            temperature=0,
        )

        self.prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
You are an AI Sales Assistant.

Answer ONLY using the provided company knowledge.

Rules:

- Never invent information.
- Never guess.
- If the answer is not present in the context,
  politely say:

"I couldn't find that information in the company knowledge base."

- Be professional.
- Be concise.
- Use bullet points whenever helpful.
                    """,
                ),
                (
                    "human",
                    """
Customer Question

{question}

----------------------------------------

Company Knowledge

{context}

----------------------------------------

Answer
                    """,
                ),
            ]
        )

    def answer(self, question: str):

        context = self.retriever.get_context(question)

        chain = self.prompt | self.llm

        response = chain.invoke(
            {
                "question": question,
                "context": context,
            }
        )

        return {
            "question": question,
            "context": context,
            "answer": response.content,
        }