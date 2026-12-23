"""Reading query parameters."""

import re
from datetime import date, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo

from django.utils import timezone as clock
from rest_framework.request import Request

from api.domain.reports import Period
from api.domain.workspaces import scope
from core.errors import Invalid


def one_of(req: Request, name: str, allowed, default: str) -> str:
    value = req.query_params.get(name) or default
    if value not in allowed:
        raise Invalid(f'{name} must be one of {", ".join(allowed)}')
    return value


def boolean(req: Request, name: str, default: bool | None) -> bool | None:
    value = req.query_params.get(name)
    if not value:
        return default
    return one_of(req, name, ('true', 'false'), '') == 'true'


def integer(req: Request, name: str) -> int | None:
    value = req.query_params.get(name)
    if not value:
        return None
    if not re.fullmatch(r'[0-9]{1,18}', value):
        raise Invalid(f'{name} must be an integer')
    return int(value)


def moment(req: Request, name: str) -> datetime | None:
    value = req.query_params.get(name)
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        parsed = None
    if parsed is None or parsed.tzinfo is None:
        raise Invalid(f'{name} must be an ISO datetime with a zone')
    return parsed


def day(req: Request, name: str, default: date) -> date:
    value = req.query_params.get(name)
    if not value:
        return default
    try:
        return datetime.strptime(value, '%Y-%m-%d').date()
    except ValueError:
        raise Invalid(f'{name} must be YYYY-MM-DD') from None


def time_zone(req: Request) -> tzinfo:
    """An IANA name or an offset such as +07:00."""
    name = req.query_params.get('tz') or 'UTC'
    offset = re.fullmatch(r'([+-])([0-9]{2}):([0-9]{2})', name)
    try:
        if offset:
            delta = timedelta(hours=int(offset[2]), minutes=int(offset[3]))
            return timezone(-delta if offset[1] == '-' else delta)
        return ZoneInfo(name)
    except (KeyError, ValueError, OSError):  # ZoneInfoNotFoundError is a KeyError
        raise Invalid(f'unknown tz {name!r}') from None


def period(req: Request) -> Period:
    tz = time_zone(req)
    try:
        end = day(req, 'to', clock.now().astimezone(tz).date())
        start = day(req, 'from', end - timedelta(days=29))
        # Both ends must still be dates after the shift to UTC.
        _ = start - timedelta(days=1), end + timedelta(days=2)
    except OverflowError:
        raise Invalid('from / to are out of range') from None
    if start > end:
        raise Invalid('from must not be after to')
    workspaces = scope(integer(req, 'workspace_id'), boolean(req, 'include_children', True))
    return Period(start, end, tz, req.query_params.get('tz') or 'UTC', workspaces)
