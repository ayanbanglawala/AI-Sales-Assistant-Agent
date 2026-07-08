from langchain_core.prompts import ChatPromptTemplate
from langchain_mistralai import ChatMistralAI

from config import MISTRAL_API_KEY
from prompts import EXTRACTOR_SYSTEM_PROMPT, EXTRACTOR_HUMAN_PROMPT
from tools.calendar.scheduling_config import agent_now
from tools.email.models import Email, MeetingDetails


class MeetingExtractor:
    """
    Extract structured meeting information from emails.
    """

    def __init__(self):

        self.llm = ChatMistralAI(
            model="mistral-small-latest",
            api_key=MISTRAL_API_KEY,
            temperature=0,
        )

        self.extractor = self.llm.with_structured_output(
            MeetingDetails
        )

        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", EXTRACTOR_SYSTEM_PROMPT),
                ("human", EXTRACTOR_HUMAN_PROMPT),
            ]
        )

    def extract(self, email: Email) -> MeetingDetails:

        body = email.body.strip()

        if not body:
            body = email.body_preview

        today = agent_now().strftime("%Y-%m-%d")

        chain = self.prompt | self.extractor

        return chain.invoke(
            {
                "today": today,
                "subject": email.subject,
                "body": body,
            }
        )
