from __future__ import annotations

import re

import pytest

from learning.events.model import EventType, Result, Subject
from learning.events.validator import ValidationError


def test_factory_creates_valid_event(factory):
    event = factory.create(
        EventType.REVIEW_COMPLETED,
        Subject.JAPANESE,
        {"mode": "quiz", "correct": True, "grade": 4},
        item_id="00000000-0000-4000-8000-000000000101",
        result=Result.SUCCESS,
    )
    assert re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", event.event_id)
    assert event.schema_version == 1
    assert event.device_id == "work-pc"
    assert event.timestamp == "2026-08-29T08:00:00+08:00"
    assert event.subject == Subject.JAPANESE


def test_factory_rejects_invalid_payload(factory):
    with pytest.raises(ValidationError):
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {},
            item_id="00000000-0000-4000-8000-000000000101",
        )


def test_factory_has_no_disk_side_effects(factory, root):
    factory.create(
        EventType.CHECKIN_RECORDED,
        Subject.GLOBAL,
        {"date": "2026-08-29", "slots": [{"period": "lunch", "available_min": 20, "certain": True}]},
        result=Result.SUCCESS,
    )
    assert not (root / "history").exists()
