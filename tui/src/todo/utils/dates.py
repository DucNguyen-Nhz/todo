"""Parsing/formatting helpers for due dates, effort and recurrence."""

from __future__ import annotations

import os
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

RECURRENCE_RE = re.compile(r"^\d+[dwmy]$")
_REL_RE = re.compile(r"^\+(\d+)([dw])$")
_EFFORT_RE = re.compile(r"^(?:(\d+)h)?(?:(\d+)m)?$")


def local_tz() -> str:
    """IANA name of the local zone for the API's `tz` parameter, or its current offset (`+07:00`)."""
    name = os.environ.get("TZ") or os.path.realpath("/etc/localtime").partition("zoneinfo/")[2]
    try:
        ZoneInfo(name)
        return name
    except (ValueError, OSError, KeyError):  # ZoneInfoNotFoundError is a KeyError
        return datetime.now().astimezone().isoformat()[-6:]


def local_midnight(day: date | None = None) -> datetime:
    day = day or date.today()
    return datetime(day.year, day.month, day.day).astimezone()


def parse_due(text: str, today: date | None = None) -> date | None:
    """`YYYY-MM-DD`, `today`, `tomorrow`, `+Nd`, `+Nw`; empty → None. Raises ValueError."""
    s = text.strip().lower()
    if not s:
        return None
    today = today or date.today()
    if s == "today":
        return today
    if s == "tomorrow":
        return today + timedelta(days=1)
    m = _REL_RE.match(s)
    if m:
        n = int(m.group(1))
        return today + (timedelta(days=n) if m.group(2) == "d" else timedelta(weeks=n))
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise ValueError(f"invalid due date {text!r} (use YYYY-MM-DD, today, tomorrow, +3d, +2w)") from None


def format_due(d: date | None, today: date | None = None) -> str:
    if d is None:
        return "—"
    today = today or date.today()
    s = f"{d.day} {d.strftime('%b')}"
    if abs((d - today).days) > 300:
        s += f" {d.strftime('%y')}"
    return s


def is_overdue(d: date | None, done: bool = False, today: date | None = None) -> bool:
    return d is not None and not done and d < (today or date.today())


def parse_effort(text: str) -> int | None:
    """`30m`, `1h`, `1h30m`, or bare minutes → minutes; empty → None. Raises ValueError."""
    s = text.strip().lower().replace(" ", "")
    if not s:
        return None
    if s.isdigit():
        return int(s)
    m = _EFFORT_RE.match(s)
    if not m or not (m.group(1) or m.group(2)):
        raise ValueError(f"invalid effort {text!r} (use 30m, 1h, 1h30m or minutes)")
    return int(m.group(1) or 0) * 60 + int(m.group(2) or 0)


def format_effort(minutes: int | None) -> str:
    if minutes is None:
        return ""
    h, m = divmod(int(minutes), 60)
    if h and m:
        return f"{h}h{m}m"
    if h:
        return f"{h}h"
    return f"{m}m"


def parse_recurrence(text: str) -> str | None:
    s = text.strip().lower()
    if not s:
        return None
    if not RECURRENCE_RE.match(s) or int(s[:-1]) <= 0:
        raise ValueError(f"invalid recurrence {text!r} (use 1d, 2w, 1m, 1y)")
    return s
