import os
import pickle

import msal

from config import (
    AZURE_CLIENT_ID,
    MICROSOFT_AUTHORITY,
    GRAPH_SCOPES,
    TOKEN_CACHE_FILE,
)


class OutlookAuth:
    """
    Handles Microsoft Outlook authentication using MSAL.

    Responsibilities:
    - Login user
    - Cache token
    - Refresh token
    - Return access token
    """

    def __init__(self):
        self.cache = msal.SerializableTokenCache()

        # Load existing token cache if available
        if os.path.exists(TOKEN_CACHE_FILE):
            with open(TOKEN_CACHE_FILE, "rb") as f:
                self.cache.deserialize(pickle.load(f))

        self.app = msal.PublicClientApplication(
            client_id=AZURE_CLIENT_ID,
            authority=MICROSOFT_AUTHORITY,
            token_cache=self.cache,
        )

    def _save_cache(self):
        """Save token cache to disk."""
        if self.cache.has_state_changed:
            with open(TOKEN_CACHE_FILE, "wb") as f:
                pickle.dump(self.cache.serialize(), f)

    def login(self):
        """
        Login the user.

        Returns:
            dict: Authentication result
        """

        accounts = self.app.get_accounts()

        if accounts:
            result = self.app.acquire_token_silent(
                GRAPH_SCOPES,
                account=accounts[0],
            )

            if result:
                self._save_cache()
                return result

        # Interactive login
        result = self.app.acquire_token_interactive(
            scopes=GRAPH_SCOPES
        )

        self._save_cache()

        return result

    def get_access_token(self):
        """
        Returns access token.

        Raises:
            Exception if authentication fails.
        """

        result = self.login()

        if "access_token" not in result:
            raise Exception(
                f"Authentication Failed:\n{result}"
            )

        return result["access_token"]