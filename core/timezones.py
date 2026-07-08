"""Windows -> IANA timezone mapping.

Microsoft Graph ``/me/mailboxSettings`` usually returns ``timeZone`` as a Windows
timezone id (e.g. "India Standard Time"). Django / pytz work with IANA names
(e.g. "Asia/Kolkata"). This module maps the common Windows ids to IANA, and
passes through values that already look like IANA names. Anything unknown falls
back to the default so time handling never crashes.
"""

import pytz

DEFAULT_TIMEZONE = "Asia/Kolkata"

# Curated subset of the CLDR windowsZones mapping — the zones our users are
# most likely to be in (India, the Gulf, common EU/US/APAC business hubs).
_WINDOWS_TO_IANA = {
    "India Standard Time": "Asia/Kolkata",
    "Arabian Standard Time": "Asia/Dubai",          # UAE, Oman (GST)
    "Arab Standard Time": "Asia/Riyadh",            # Saudi Arabia, Kuwait, Bahrain
    "Arabic Standard Time": "Asia/Baghdad",         # Iraq
    "Iran Standard Time": "Asia/Tehran",
    "Israel Standard Time": "Asia/Jerusalem",
    "Turkey Standard Time": "Europe/Istanbul",
    "Egypt Standard Time": "Africa/Cairo",
    "Pakistan Standard Time": "Asia/Karachi",
    "Bangladesh Standard Time": "Asia/Dhaka",
    "Sri Lanka Standard Time": "Asia/Colombo",
    "Nepal Standard Time": "Asia/Kathmandu",
    "SE Asia Standard Time": "Asia/Bangkok",
    "Singapore Standard Time": "Asia/Singapore",
    "China Standard Time": "Asia/Shanghai",
    "Tokyo Standard Time": "Asia/Tokyo",
    "Korea Standard Time": "Asia/Seoul",
    "AUS Eastern Standard Time": "Australia/Sydney",
    "GMT Standard Time": "Europe/London",
    "Greenwich Standard Time": "Europe/London",
    "W. Europe Standard Time": "Europe/Berlin",
    "Central Europe Standard Time": "Europe/Budapest",
    "Central European Standard Time": "Europe/Warsaw",
    "Romance Standard Time": "Europe/Paris",
    "E. Europe Standard Time": "Europe/Bucharest",
    "Russian Standard Time": "Europe/Moscow",
    "UTC": "UTC",
    "Eastern Standard Time": "America/New_York",
    "Central Standard Time": "America/Chicago",
    "Mountain Standard Time": "America/Denver",
    "Pacific Standard Time": "America/Los_Angeles",
    "US Eastern Standard Time": "America/New_York",
    "US Mountain Standard Time": "America/Phoenix",
    "Canada Central Standard Time": "America/Regina",
    "Atlantic Standard Time": "America/Halifax",
    "GTB Standard Time": "Europe/Bucharest",
}


def to_iana(value: str) -> str:
    """Return an IANA timezone name for a Graph ``timeZone`` value.

    Accepts a Windows id, an already-IANA name, or junk; always returns a valid
    IANA name (defaulting to Asia/Kolkata)."""
    if not value:
        return DEFAULT_TIMEZONE
    value = value.strip()

    # Already a valid IANA name?
    try:
        pytz.timezone(value)
        return value
    except Exception:
        pass

    mapped = _WINDOWS_TO_IANA.get(value)
    if mapped:
        return mapped

    # Case-insensitive fallback for slightly different casing.
    lower = value.lower()
    for win, iana in _WINDOWS_TO_IANA.items():
        if win.lower() == lower:
            return iana

    return DEFAULT_TIMEZONE
