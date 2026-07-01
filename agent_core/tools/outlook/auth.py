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

    # ------------------------------------------------------------
    # Web (Django) login support — Authorization Code + PKCE flow.
    # Uses the SAME PublicClientApplication as the terminal app, so
    # NO client secret is ever required. The Azure AD app registration
    # must expose this redirect URI under the "Mobile and desktop
    # applications" platform (NOT "Web") — see README for details.
    # ------------------------------------------------------------

    def get_auth_code_flow(self, redirect_uri):
        """Step 1: build the Microsoft login URL + PKCE flow state."""
        return self.app.initiate_auth_code_flow(
            scopes=GRAPH_SCOPES,
            redirect_uri=redirect_uri,
        )

    def complete_auth_code_flow(self, flow, auth_response):
        """Step 2: exchange the redirect callback for tokens."""
        result = self.app.acquire_token_by_auth_code_flow(flow, auth_response)
        self._save_cache()
        if result and "access_token" in result:
            self._access_token = result["access_token"]
        return result

    def is_logged_in(self):
        """True if we hold a valid (or silently-refreshable) account token."""
        accounts = self.app.get_accounts()
        if not accounts:
            return False
        result = self.app.acquire_token_silent(GRAPH_SCOPES, account=accounts[0])
        if result and "access_token" in result:
            self._access_token = result["access_token"]
            self._save_cache()
            return True
        return False

    def current_account(self):
        accounts = self.app.get_accounts()
        return accounts[0] if accounts else None

    def get_access_token(self):

        accounts = self.app.get_accounts()

        if accounts:
            result = self.app.acquire_token_silent(
                GRAPH_SCOPES,
                account=accounts[0],
            )
            if result and "access_token" in result:
                self._save_cache()
                self._access_token = result["access_token"]
                return self._access_token

        if self._access_token:
            return self._access_token

        result = self.login()

        if "access_token" not in result:

            raise Exception(result)

        return result["access_token"]

    def logout(self):

        # IMPORTANT: don't just swap self.cache for a fresh empty object —
        # self.app (MSAL's PublicClientApplication) keeps its own internal
        # reference to the ORIGINAL cache instance, so replacing the
        # attribute here would leave self.app still silently reusing the
        # old account's cached/refreshable token on every Graph call after
        # "logout". Instead, remove every account from the cache object
        # self.app is actually using.
        for account in self.app.get_accounts():
            self.app.remove_account(account)

        self._access_token = None

        if os.path.exists(TOKEN_CACHE_FILE):
            os.remove(TOKEN_CACHE_FILE)


# ------------------------------
# Singleton Instance
# ------------------------------

auth_instance = OutlookAuth()