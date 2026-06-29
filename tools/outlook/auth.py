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
    Handles Microsoft Outlook authentication.

    Features
    --------
    ✔ Token cache on disk
    ✔ Token cache in memory
    ✔ Silent refresh
    ✔ Interactive login only when required
    """

    def __init__(self):

        self.cache = msal.SerializableTokenCache()

        self._access_token = None

        if os.path.exists(TOKEN_CACHE_FILE):

            with open(TOKEN_CACHE_FILE, "rb") as f:
                self.cache.deserialize(
                    pickle.load(f)
                )

        self.app = msal.PublicClientApplication(
            client_id=AZURE_CLIENT_ID,
            authority=MICROSOFT_AUTHORITY,
            token_cache=self.cache,
        )

    def _save_cache(self):

        if self.cache.has_state_changed:

            with open(TOKEN_CACHE_FILE, "wb") as f:

                pickle.dump(
                    self.cache.serialize(),
                    f,
                )

    def login(self):

        accounts = self.app.get_accounts()

        if accounts:

            result = self.app.acquire_token_silent(
                GRAPH_SCOPES,
                account=accounts[0],
            )

            if result and "access_token" in result:

                self._save_cache()

                self._access_token = result["access_token"]

                return result

        print("\nOpening Microsoft Login...\n")

        result = self.app.acquire_token_interactive(
            scopes=GRAPH_SCOPES
        )

        self._save_cache()

        if "access_token" in result:

            self._access_token = result["access_token"]

        return result

    def get_access_token(self):

        if self._access_token:

            return self._access_token

        result = self.login()

        if "access_token" not in result:

            raise Exception(result)

        return result["access_token"]

    def logout(self):

        self._access_token = None

        self.cache = msal.SerializableTokenCache()

        if os.path.exists(TOKEN_CACHE_FILE):
            os.remove(TOKEN_CACHE_FILE)


# ------------------------------
# Singleton Instance
# ------------------------------

auth_instance = OutlookAuth()