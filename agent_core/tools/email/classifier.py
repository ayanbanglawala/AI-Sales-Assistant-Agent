from langchain_core.prompts import ChatPromptTemplate
from langchain_mistralai import ChatMistralAI

from config import MISTRAL_API_KEY
from prompts import CLASSIFIER_SYSTEM_PROMPT, CLASSIFIER_HUMAN_PROMPT
from tools.email.models import Email, EmailDecision


class EmailClassifier:

    def __init__(self):

        llm = ChatMistralAI(
            model="mistral-small-latest",
            api_key=MISTRAL_API_KEY,
            temperature=0,
        )

        self.classifier = llm.with_structured_output(EmailDecision)

        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", CLASSIFIER_SYSTEM_PROMPT),
                ("human", CLASSIFIER_HUMAN_PROMPT),
            ]
        )

    def classify(self, email: Email) -> EmailDecision:

        chain = self.prompt | self.classifier

        body = email.body.strip()

        if not body:
            body = email.body_preview

        email_text = f"""
        Subject:
        {email.subject}

        Body:
        {body}
        """

        return chain.invoke(
            {
                "subject": email.subject,
                "body": email_text,
            }
        )
