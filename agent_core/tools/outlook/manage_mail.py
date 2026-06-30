class OutlookMailManager:

    def __init__(self):
        self.graph = GraphClient()

    def mark_as_read(self, message_id: str):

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

        endpoint = f"/me/messages/{message_id}"

        body = {
            "isRead": False
        }

        self.graph.patch(
            endpoint=endpoint,
            body=body,
        )

        return True