from __future__ import annotations

import pytest

from learning.events.model import Event, EventType, Result, Subject
from learning.store import DuplicateEventError


def _review(factory, *, correct=True, grade=4, item_id="00000000-0000-4000-8000-000000000101"):
    return factory.create(
        EventType.REVIEW_COMPLETED,
        Subject.JAPANESE,
        {"mode": "quiz", "correct": correct, "grade": grade},
        item_id=item_id,
        result=Result.SUCCESS if correct else Result.FAILURE,
    )


def test_append_writes_expected_path(factory, store, root):
    event = _review(factory)
    target = store.append(event)
    assert target == root / "history" / "reviews" / "2026-08-29_080000_work-pc_00000000.yaml"
    assert target.exists()


def test_append_then_load(factory, store):
    event = _review(factory)
    store.append(event)
    loaded = store.load(event.event_id)
    assert loaded is not None
    assert loaded == event
    assert store.load_all() == [event]
    assert store.load_by_type(EventType.REVIEW_COMPLETED) == [event]
    assert store.load_by_type(EventType.TEST_COMPLETED) == []
    assert store.load_by_date("2026-08-29") == [event]
    assert store.load_by_date("2026-08-30") == []


def test_duplicate_append_rejected(factory, store):
    event = _review(factory)
    store.append(event)
    with pytest.raises(DuplicateEventError):
        store.append(event)


def test_duplicate_event_id_detected_across_files(factory, store):
    event = _review(factory)
    store.append(event)
    other = Event(
        event_id=event.event_id,
        event_type=event.event_type,
        schema_version=event.schema_version,
        timestamp="2026-08-30T09:00:00+08:00",
        device_id="home-pc",
        subject=event.subject,
        item_id=event.item_id,
        result=event.result,
        payload=event.payload,
    )
    with pytest.raises(DuplicateEventError):
        store.append(other)


def test_append_is_atomic_and_leaves_no_temp_files(factory, store, root):
    event = _review(factory)
    store.append(event)
    leftovers = list(root.rglob("*.tmp-*"))
    assert leftovers == []
    content = (root / "history" / "reviews" / "2026-08-29_080000_work-pc_00000000.yaml").read_text(
        encoding="utf-8"
    )
    assert "event_id: 00000000-0000-4000-8000-000000000001" in content
