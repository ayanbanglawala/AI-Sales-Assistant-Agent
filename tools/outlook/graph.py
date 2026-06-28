import requests

from config import MICROSOFT_GRAPH_ENDPOINT
from tools.outlook.auth import OutlookAuth


class GraphClient:
    """
    Microsoft Graph API Client

    Responsibilities:
    - Authenticate using OutlookAuth
    - Send GET requests
    - Send POST requests
    - Return JSON responses
    """

    def __init__(self):
        self.auth = OutlookAuth()

    def _headers(self):
        """Generate authorization headers."""
        access_token = self.auth.get_access_token()

        return {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

    def get(self, endpoint, params=None):
        """
        Send GET request to Microsoft Graph.

        Example:
            client.get("/me")
            client.get("/me/messages")
        """

        url = f"{MICROSOFT_GRAPH_ENDPOINT}{endpoint}"

        response = requests.get(
            url=url,
            headers=self._headers(),
            params=params,
            timeout=30,
        )

        response.raise_for_status()

        return response.json()

    def post(self, endpoint, body):
        """
        Send POST request to Microsoft Graph.

        Example:
            client.post("/me/sendMail", body)
        """

        url = f"{MICROSOFT_GRAPH_ENDPOINT}{endpoint}"

        response = requests.post(
            url=url,
            headers=self._headers(),
            json=body,
            timeout=30,
        )

        response.raise_for_status()

        if response.text:
            return response.json()

        return {"status": "success"}

    def patch(self, endpoint, body):
        """
        Send PATCH request to Microsoft Graph.
        """

        url = f"{MICROSOFT_GRAPH_ENDPOINT}{endpoint}"

        response = requests.patch(
            url=url,
            headers=self._headers(),
            json=body,
            timeout=30,
        )

        response.raise_for_status()

        if response.text:
            return response.json()

        return {"status": "success"}

    def delete(self, endpoint):
        """
        Send DELETE request to Microsoft Graph.
        """

        url = f"{MICROSOFT_GRAPH_ENDPOINT}{endpoint}"

        response = requests.delete(
            url=url,
            headers=self._headers(),
            timeout=30,
        )

        response.raise_for_status()

        return {"status": "success"}