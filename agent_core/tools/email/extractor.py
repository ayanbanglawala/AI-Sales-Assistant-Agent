from datetime import datetime

from langchain_core.prompts import ChatPromptTemplate
from langchain_mistralai import ChatMistralAI

from config import MISTRAL_API_KEY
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
                (
                    "system",
                    """
You are an expert AI Meeting Information Extractor.

Your job is to extract structured meeting information from emails.

Today's date is:

{today}

Rules:

1. Convert every date into YYYY-MM-DD format.

Examples:

today
tomorrow
next Monday
30/06/2026
30-06-2026
June 30

must become

YYYY-MM-DD

----------------------------------

2. Convert every time into 24-hour HH:MM format.

Examples

10AM → 10:00

3 PM → 15:00

10:30 pm → 22:30

----------------------------------

3. If duration is missing,

assume

30 minutes

----------------------------------

4. Extract ALL attendee names.

Example

Ayan, Muzir and Imran Sir

↓

["Ayan","Muzir","Imran Sir"]

----------------------------------

5. Extract company name if mentioned.

Otherwise return null.

----------------------------------

6. Extract sender/customer name if mentioned.

Otherwise return null.

----------------------------------

7. Extract meeting purpose.

Examples

Project presentation

Sales discussion

Demo

Interview

Budget discussion

----------------------------------

8. Confidence should be between 0 and 1.

----------------------------------

9. Never invent information.

If information is not present,

return null.

----------------------------------

Return ONLY the structured object.
                    """,
                ),
                (
                    "human",
                    """
Email Subject

{subject}


Email Body

{body}
                    """,
                ),
            ]
        )

    def extract(self, email: Email) -> MeetingDetails:

        body = email.body.strip()

        if not body:
            body = email.body_preview

        today = datetime.now().strftime("%Y-%m-%d")

        chain = self.prompt | self.extractor

        return chain.invoke(
            {
                "today": today,
                "subject": email.subject,
                "body": body,
            }
        )