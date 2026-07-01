from django.conf import settings as dj_settings
from langchain_core.prompts import ChatPromptTemplate
from langchain_mistralai import ChatMistralAI

from config import MISTRAL_API_KEY
from prompts import RAG_ANSWER_SYSTEM_PROMPT, RAG_ANSWER_HUMAN_PROMPT
from tools.rag.retriever import KnowledgeRetriever


def _company_name():
    try:
        return dj_settings.COMPANY_NAME
    except Exception:
        return "Nxvora"


class KnowledgeAnswerGenerator:
    """Generates plain-text answers from the company knowledge base."""

    def __init__(self):
        self.retriever = KnowledgeRetriever()
        self.llm = ChatMistralAI(
            model="mistral-small-latest",
            api_key=MISTRAL_API_KEY,
            temperature=0,
        )
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", RAG_ANSWER_SYSTEM_PROMPT),
            ("human",  RAG_ANSWER_HUMAN_PROMPT),
        ])

    def answer(self, question: str):
        context = self.retriever.get_context(question)
        chain = self.prompt | self.llm
        response = chain.invoke({
            "company_name": _company_name(),
            "question": question,
            "context":  context,
        })
        return {
            "question": question,
            "context":  context,
            "answer":   response.content,
        }
