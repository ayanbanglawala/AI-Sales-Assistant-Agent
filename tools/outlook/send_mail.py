from tools.outlook.graph import GraphClient


class OutlookMailSender:

    def __init__(self):

        self.graph = GraphClient()

    def send_email(
        self,
        to: str,
        subject: str,
        body: str,
    ):

        endpoint = "/me/sendMail"

        payload = {

            "message": {

                "subject": subject,

                "body": {

                    "contentType": "Text",

                    "content": body,
                },

                "toRecipients": [

                    {

                        "emailAddress": {

                            "address": to,

                        }

                    }

                ],

            },

            "saveToSentItems": True,

        }

        self.graph.post(
            endpoint=endpoint,
            body=payload,
        )

        return True