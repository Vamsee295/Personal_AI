"""To-do due-date logic and calendar parsing (no network)."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import outlook_calendar, todos  # noqa: E402


def test_parse_due():
    assert todos.parse_due("2026-11-14") == "2026-11-14"
    assert todos.parse_due("2026-11-14 18:00") == "2026-11-14T18:00"
    assert todos.parse_due("") is None
    with pytest.raises(ValueError):
        todos.parse_due("next friday")


def test_buckets():
    now = datetime(2026, 11, 9, 15, 0)
    t = lambda due, done=0: {"due": due, "done": done}  # noqa: E731
    assert todos.bucket(t("2026-11-08"), now) == "overdue"
    assert todos.bucket(t("2026-11-09T14:00"), now) == "overdue"   # earlier today
    assert todos.bucket(t("2026-11-09T18:00"), now) == "today"
    assert todos.bucket(t("2026-11-09"), now) == "today"           # all-day today isn't overdue
    assert todos.bucket(t("2026-11-10"), now) == "upcoming"
    assert todos.bucket(t(None), now) == "someday"
    assert todos.bucket(t("2026-11-08", done=1), now) == "done"


def test_calendar_event_is_converted_to_local_time():
    row = outlook_calendar.event_to_row({
        "id": "e1", "subject": "Standup", "isAllDay": False,
        "start": {"dateTime": "2026-11-09T04:00:00.0000000", "timeZone": "UTC"},
        "end": {"dateTime": "2026-11-09T04:30:00.0000000", "timeZone": "UTC"},
        "location": {"displayName": "Room 1"}, "organizer": {"emailAddress": {"name": "Asha"}},
    })
    assert row["start"].utcoffset() is not None
    assert (row["end"] - row["start"]).seconds == 1800
    assert "Standup" in outlook_calendar.format_events([row]) and "Room 1" in outlook_calendar.format_events([row])
