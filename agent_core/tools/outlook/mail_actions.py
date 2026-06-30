from tools.outlook.graph import GraphClient


class OutlookMailActions:
    """
    Perform actions on Outlook emails.
    """

    def __init__(self):
        self.graph = GraphClient()

    def mark_as_read(self, message_id: str):
        """
        Mark an email as read.
        """

        endpoint = f"/me/messages/{message_id}"

        body = {
            "isRead": True
        }

        self.graph.patch(
            endpoint=endpoint,
            body=body,
        )

        return True

    def mark_as_unread(self, message_id: str):
        """
        Mark an email as unread.
        """

        endpoint = f"/me/messages/{message_id}"

        body = {
            "isRead": False
        }

        self.graph.patch(
            endpoint=endpoint,
            body=body,
        )

        return True

    def delete_email(self, message_id: str):
        """
        Delete an email.
        """

        endpoint = f"/me/messages/{message_id}"

        self.graph.delete(endpoint)

        return True