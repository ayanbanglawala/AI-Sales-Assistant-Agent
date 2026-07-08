import requests

from config import MICROSOFT_GRAPH_ENDPOINT
from tools.outlook.auth import auth_instance


class GraphClient:
    """
    Microsoft Graph Client.

    One authentication instance
    shared across the whole project.
    """

    def __init__(self):

        self.auth = auth_instance

    def _headers(self):

        token = self.auth.get_access_token()

        try:
            from tools.calendar.scheduling_config import agent_tzname
            tz = agent_tzname()
        except Exception:
            tz = "Asia/Kolkata"

        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Prefer": f'outlook.timezone="{tz}"',
        }

    def get(self, endpoint, params=None):

        response = requests.get(
            f"{MICROSOFT_GRAPH_ENDPOINT}{endpoint}",
            headers=self._headers(),
            params=params,
            timeout=30,
        )

        response.raise_for_status()

        return response.json()

    def post(self, endpoint, body):

        response = requests.post(
            f"{MICROSOFT_GRAPH_ENDPOINT}{endpoint}",
            headers=self._headers(),
            json=body,
            timeout=30,
        )

        response.raise_for_status()

        if response.text:
            return response.json()

        return {"status": "success"}

    def patch(self, endpoint, body):

        response = requests.patch(
            f"{MICROSOFT_GRAPH_ENDPOINT}{endpoint}",
            headers=self._headers(),
            json=body,
            timeout=30,
        )

        response.raise_for_status()

        if response.text:
            return response.json()

        return {"status": "success"}

    def delete(self, endpoint):

        response = requests.delete(
            f"{MICROSOFT_GRAPH_ENDPOINT}{endpoint}",
            headers=self._headers(),
            timeout=30,
        )

        response.raise_for_status()

        return {"status": "success"}