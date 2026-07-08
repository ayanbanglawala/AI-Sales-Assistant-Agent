"""Django-free reader for the salesperson's scheduling configuration.

The Django Settings page (``core.agent_bridge.write_scheduling_config``) writes a
JSON snapshot of the working hours / working days / holidays to
``agent_core/storage/scheduling_config.json``. This module reads that snapshot so
the ``agent_core`` availability logic can honour it without importing Django.

If the file is missing or malformed, sensible defaults are returned
(Mon-Fri, 09:00-18:00, 60-minute minimum notice, 30-minute granularity).
"""

import json
from datetime import date, datetime, time
from pathlib import Path

import pytz

# agent_core/tools/calendar/scheduling_config.py -> agent_core/
_BASE_DIR = Path(__file__).resolve().parents[2]
CONFIG_FILE = _BASE_DIR / "storage" / "scheduling_config.json"

DEFAULT_TIMEZONE = "Asia/Kolkata"

_DEFAULTS = {
    "work_start": "09:00",
    "work_end": "18:00",
    "working_days": [0, 1, 2, 3, 4],  # Mon-Fri (Monday=0)
    "holidays": [],                    # list of "YYYY-MM-DD"
    "min_notice_minutes": 60,
    "slot_granularity_minutes": 30,
    "proposal_count": 3,
    "slot_search_days": 14,
    "timezone": DEFAULT_TIMEZONE,
}


def _raw_config() -> dict:
    """Read the raw JSON snapshot (defaults merged in), no type coercion."""
    raw = dict(_DEFAULTS)
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            raw.update(data)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        pass
    return raw


def agent_tzname() -> str:
    """The agent's IANA timezone name (e.g. 'Asia/Kolkata'), from the config."""
    tz = _raw_config().get("timezone") or DEFAULT_TIMEZONE
    try:
        pytz.timezone(tz)
        return tz
    except Exception:
        return DEFAULT_TIMEZONE


def agent_tz():
    """The agent's timezone as a pytz tzinfo object."""
    return pytz.timezone(agent_tzname())


def agent_now() -> datetime:
    """Current wall-clock time in the agent's timezone, returned as a NAIVE
    datetime. All availability/past-time math in agent_core works with naive
    datetimes that are implicitly in the agent's timezone, so this keeps that
    convention correct regardless of the server's own clock/timezone."""
    return datetime.now(agent_tz()).replace(tzinfo=None)


def agent_tz_label() -> str:
    """Short label for the agent's timezone, e.g. 'IST'. Falls back to a
    'GMT+/-H' style label for zones without a named abbreviation."""
    now = datetime.now(agent_tz())
    abbr = now.strftime("%Z")
    if abbr and not abbr.startswith(("+", "-")) and not abbr[0].isdigit():
        return abbr
    offset = now.utcoffset()
    if offset is None:
        return ""
    total_minutes = int(offset.total_seconds() // 60)
    sign = "+" if total_minutes >= 0 else "-"
    total_minutes = abs(total_minutes)
    hh, mm = divmod(total_minutes, 60)
    return f"GMT{sign}{hh}" + (f":{mm:02d}" if mm else "")


def _parse_time(value, fallback: time) -> time:
    try:
        hh, mm = str(value).split(":")[:2]
        return time(int(hh), int(mm))
    except (ValueError, AttributeError):
        return fallback


def _parse_date(value):
    try:
        y, m, d = str(value).split("-")
        return date(int(y), int(m), int(d))
    except (ValueError, AttributeError):
        return None


def load_config() -> dict:
    """Return the current scheduling config as native Python types.

    Keys: ``work_start`` (time), ``work_end`` (time), ``working_days`` (set[int]),
    ``holidays`` (set[date]), ``min_notice_minutes`` (int),
    ``slot_granularity_minutes`` (int).
    """
    raw = _raw_config()

    working_days = set()
    for d in raw.get("working_days", _DEFAULTS["working_days"]):
        try:
            working_days.add(int(d))
        except (ValueError, TypeError):
            continue
    if not working_days:
        working_days = set(_DEFAULTS["working_days"])

    holidays = set()
    for h in raw.get("holidays", []):
        parsed = _parse_date(h)
        if parsed is not None:
            holidays.add(parsed)

    return {
        "work_start": _parse_time(raw.get("work_start"), time(9, 0)),
        "work_end": _parse_time(raw.get("work_end"), time(18, 0)),
        "working_days": working_days,
        "holidays": holidays,
        "min_notice_minutes": int(raw.get("min_notice_minutes") or 60),
        "slot_granularity_minutes": int(raw.get("slot_granularity_minutes") or 30),
        "proposal_count": int(raw.get("proposal_count") or 3),
        "slot_search_days": int(raw.get("slot_search_days") or 14),
        "timezone": agent_tzname(),
    }
