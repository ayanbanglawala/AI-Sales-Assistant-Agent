from tools.outlook.graph import GraphClient
from tools.email.parser import EmailParser


class OutlookMailReader:
    """
    Reads Outlook emails using Microsoft Graph
    and converts them into Email objects.
    """

    def __init__(self):
        self.graph = GraphClient()

    def _fetch_emails(self, params):
        """
        Internal helper method to fetch emails and
        convert them into Email objects.
        """

        endpoint = "/me/messages"

        response = self.graph.get(endpoint, params=params)

        raw_emails = response.get("value", [])

        parsed_emails = [
            EmailParser.parse(email)
            for email in raw_emails
        ]

        return parsed_emails

    def get_unread_emails(self, top=10):
        """
        Returns unread emails.
        """

        params = {
            "$filter": "isRead eq false",
            "$orderby": "receivedDateTime desc",
            "$top": top,
            "$select": (
                "id,"
                "subject,"
                "from,"
                "receivedDateTime,"
                "bodyPreview,"
                "hasAttachments,"
                "importance,"
                "isRead,"
                "conversationId"
            ),
        }

        return self._fetch_emails(params)

    def get_all_recent_emails(self, top=20):
        """
        Returns recent emails.
        """

        params = {
            "$orderby": "receivedDateTime desc",
            "$top": top,
            "$select": (
                "id,"
                "subject,"
                "from,"
                "receivedDateTime,"
                "body,"
                "bodyPreview,"
                "hasAttachments,"
                "importance,"
                "isRead,"
                "conversationId"
            ),
        }

        return self._fetch_emails(params)