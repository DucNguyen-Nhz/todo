import calendar
import re
from datetime import date, timedelta

from core.errors import Invalid

PATTERN = re.compile(r'[0-9]+[dwmy]')


def is_valid(text: str) -> bool:
    return bool(PATTERN.fullmatch(text)) and int(text[:-1]) > 0


def add_months(day: date, months: int) -> date:
    """Same day of a later month, or its last day when that month is shorter."""
    years, month0 = divmod(day.month - 1 + months, 12)
    year, month = day.year + years, month0 + 1
    if year > date.max.year:
        raise OverflowError('date out of range')
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def next_due(due: date, recurrence: str, today: date) -> date:
    """`due` moved on by whole intervals, at least one, until it is after `today`."""
    n, unit = int(recurrence[:-1]), recurrence[-1]
    try:
        if unit in 'dw':
            step = n * (7 if unit == 'w' else 1)
            return due + timedelta(days=step * max(1, (today - due).days // step + 1))
        months = n * (12 if unit == 'y' else 1)
        due = add_months(due, months)
        while due <= today:
            due = add_months(due, months)
        return due
    except OverflowError:
        raise Invalid('the next due date is out of range') from None
