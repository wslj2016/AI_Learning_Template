from __future__ import annotations

from learning.events.model import Event, EventType, Result, Subject
from learning.projection.ordering import sort_events


def _make(timestamp: str, device: str, event_id: str) -> Event:
    return Event(
        event_id=event_id,
        event_type=EventType.REVIEW_COMPLETED,
        schema_version=1,
        timestamp=timestamp,
        device_id=device,
        subject=Subject.JAPANESE,
        item_id="00000000-0000-4000-8000-000000000101",
        result=Result.SUCCESS,
        payload={"mode": "quiz", "correct": True, "grade": 4},
    )


def test_order_by_timestamp_then_device_then_event_id():
    e1 = _make("2026-08-29T10:00:00+08:00", "home-pc", "b0000000-0000-4000-8000-000000000001")
    e2 = _make("2026-08-29T10:00:00+08:00", "work-pc", "a0000000-0000-4000-8000-000000000001")
    e3 = _make("2026-08-29T09:00:00+08:00", "work-pc", "c0000000-0000-4000-8000-000000000001")
    assert [e.event_id for e in sort_events([e1, e2, e3])] == [
        "c0000000-0000-4000-8000-000000000001",
        "b0000000-0000-4000-8000-000000000001",
        "a0000000-0000-4000-8000-000000000001",
    ]


def test_sort_independent_of_input_order():
    events = [
        _make("2026-08-29T10:00:00+08:00", "home-pc", "b0000000-0000-4000-8000-000000000001"),
        _make("2026-08-29T10:00:00+08:00", "work-pc", "a0000000-0000-4000-8000-000000000001"),
        _make("2026-08-29T09:00:00+08:00", "work-pc", "c0000000-0000-4000-8000-000000000001"),
    ]
    assert sort_events(list(reversed(events))) == sort_events(events)


def test_offset_normalization():
    e1 = _make("2026-08-29T08:00:00+08:00", "work-pc", "a0000000-0000-4000-8000-000000000001")
    e2 = _make("2026-08-29T00:00:00+00:00", "work-pc", "b0000000-0000-4000-8000-000000000001")
    assert [e.event_id for e in sort_events([e2, e1])] == [e1.event_id, e2.event_id]
