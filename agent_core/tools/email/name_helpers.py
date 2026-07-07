"""
name_helpers.py
================
Shared helpers for resolving the agent's display name and the sender's
first name for use in email sign-offs and salutations.
"""

import re


def _clean_name_from_email(email_str: str) -> str:
    """
    When MSAL returns an email address as the account 'name' (common with
    personal Microsoft accounts linked to Gmail or Outlook.com), convert it
    into a readable display name.

    Examples
        ayanbanglawala2004@gmail.com  →  Ayan Banglawala
        ayan.chhipa@hotmail.com       →  Ayan Chhipa
        john_doe123@outlook.com       →  John Doe
    """
    local = email_str.split("@")[0]
    # strip trailing digits (ayanbanglawala2004 → ayanbanglawala)
    local = re.sub(r"\d+$", "", local)
    # split on common separators
    parts = re.split(r"[._\-]", local)
    parts = [p.capitalize() for p in parts if p]
    return " ".join(parts) if parts else "Sales Team"


def agent_display_name() -> str:
    """
    Returns the best available display name for the connected Microsoft
    account to use as the email sign-off.

    Priority:
      1. MSAL account 'name' field — the actual display name Microsoft
         stores, e.g. "Ayan Banglawala". Used as-is if it doesn't look
         like an email address.
      2. If the 'name' IS an email address (common for personal/consumer
         Microsoft accounts), convert it to a readable name.
      3. Try the 'username' field the same way.
      4. Fall back to "Sales Team".
    """
    try:
        from tools.outlook.auth import auth_instance
        acct = auth_instance.current_account()
        if acct:
            for field in ("name", "username"):
                value = (acct.get(field) or "").strip()
                if not value:
                    continue
                if "@" in value:
                    # looks like an email — humanise it
                    return _clean_name_from_email(value)
                return value
    except Exception:
        pass
    return "Sales Team"


def sender_first_name(full_name: str) -> str:
    """Returns the sender's first name, capitalised.
    Falls back to 'there' so emails read 'Hi there,' not 'Hi ,'."""
    if not full_name or not full_name.strip():
        return "there"
    # strip email addresses if the name field contains one
    name = full_name.strip()
    if "@" in name:
        name = _clean_name_from_email(name)
    return name.split()[0].capitalize() if name else "there"
