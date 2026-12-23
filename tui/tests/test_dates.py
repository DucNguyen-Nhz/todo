from datetime import date

import pytest

from src.todo.utils.dates import (
    format_due,
    format_effort,
    is_overdue,
    parse_due,
    parse_effort,
    parse_recurrence,
)

TODAY = date(2026, 12, 13)


@pytest.mark.parametrize(
    "text,expected",
    [
        ("", None),
        ("   ", None),
        ("today", TODAY),
        ("Tomorrow", date(2026, 12, 14)),
        ("+3d", date(2026, 12, 16)),
        ("+2w", date(2026, 12, 27)),
        ("+0d", TODAY),
        ("2027-01-08", date(2027, 1, 8)),
    ],
)
def test_parse_due(text, expected):
    assert parse_due(text, TODAY) == expected


@pytest.mark.parametrize("text", ["yesterday", "+3x", "2026-13-01", "12/12/2026", "+d"])
def test_parse_due_invalid(text):
    with pytest.raises(ValueError):
        parse_due(text, TODAY)


def test_format_due_and_overdue():
    assert format_due(None) == "—"
    assert format_due(date(2026, 12, 12), TODAY) == "12 Dec"
    assert format_due(date(2027, 1, 8), TODAY) == "8 Jan"
    assert format_due(date(2028, 1, 8), TODAY) == "8 Jan 28"
    assert is_overdue(date(2026, 12, 12), False, TODAY)
    assert not is_overdue(date(2026, 12, 12), True, TODAY)
    assert not is_overdue(TODAY, False, TODAY)
    assert not is_overdue(None, False, TODAY)


@pytest.mark.parametrize(
    "text,minutes",
    [("", None), ("30m", 30), ("1h", 60), ("1h30m", 90), ("90", 90), ("2H", 120), ("1h 5m", 65), ("0", 0)],
)
def test_parse_effort(text, minutes):
    assert parse_effort(text) == minutes


@pytest.mark.parametrize("text", ["h", "m", "1.5h", "abc", "30s", "1m1h"])
def test_parse_effort_invalid(text):
    with pytest.raises(ValueError):
        parse_effort(text)


@pytest.mark.parametrize("minutes,text", [(None, ""), (0, "0m"), (30, "30m"), (60, "1h"), (90, "1h30m"), (480, "8h")])
def test_format_effort(minutes, text):
    assert format_effort(minutes) == text


def test_effort_roundtrip():
    for m in (5, 45, 60, 61, 135, 600):
        assert parse_effort(format_effort(m)) == m


def test_parse_recurrence():
    assert parse_recurrence("") is None
    assert parse_recurrence("1d") == "1d"
    assert parse_recurrence(" 2W ") == "2w"
    for bad in ("0d", "d", "1x", "1.5w", "-1d"):
        with pytest.raises(ValueError):
            parse_recurrence(bad)
