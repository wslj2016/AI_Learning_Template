from __future__ import annotations

import pytest

from learning.events.model import EventType, Result, Subject
from learning.events.validator import DomainValidator, SchemaValidator, ValidationError


def valid_raw() -> dict:
    return {
        "event_id": "00000000-0000-4000-8000-000000000001",
        "event_type": "review_completed",
        "schema_version": 1,
        "timestamp": "2026-08-29T12:30:15+08:00",
        "device_id": "work-pc",
        "subject": "japanese",
        "item_id": "00000000-0000-4000-8000-000000000101",
        "result": "success",
        "payload": {"mode": "quiz", "correct": True, "grade": 4},
    }


def make_event(**overrides):
    raw = valid_raw()
    raw.update(overrides)
    return SchemaValidator().validate(raw)


class TestSchemaValidation:
    @pytest.mark.parametrize(
        "field,value",
        [
            ("event_id", "not-a-uuid"),
            ("event_type", "unknown_event"),
            ("schema_version", 2),
            ("schema_version", "1"),
            ("timestamp", "yesterday"),
            ("device_id", "WORK_PC!"),
            ("subject", "german"),
            ("result", "maybe"),
            ("item_id", "not-a-uuid"),
        ],
    )
    def test_invalid_envelope_fields(self, field, value):
        with pytest.raises(ValidationError):
            SchemaValidator().validate({**valid_raw(), field: value})

    def test_missing_required_fields(self):
        for field in ("event_id", "event_type", "schema_version", "timestamp", "device_id", "subject", "payload"):
            raw = valid_raw()
            del raw[field]
            with pytest.raises(ValidationError):
                SchemaValidator().validate(raw)

    def test_payload_not_mapping(self):
        with pytest.raises(ValidationError):
            SchemaValidator().validate({**valid_raw(), "payload": "nope"})

    def test_valid_passes(self):
        event = SchemaValidator().validate(valid_raw())
        assert event.event_type == EventType.REVIEW_COMPLETED
        assert event.subject == Subject.JAPANESE
        assert event.result == Result.SUCCESS
        assert event.item_id == "00000000-0000-4000-8000-000000000101"


class TestDomainValidation:
    def test_review_requires_payload_fields(self):
        event = make_event(payload={"mode": "quiz"})
        with pytest.raises(ValidationError):
            DomainValidator().validate(event)

    def test_checkin_subject_restricted_to_global(self):
        event = make_event(
            event_type="checkin_recorded",
            subject="japanese",
            item_id=None,
            result="success",
            payload={"date": "2026-08-29", "slots": [{"period": "lunch", "available_min": 20, "certain": True}]},
        )
        with pytest.raises(ValidationError) as exc:
            DomainValidator().validate(event)
        assert "subject 'japanese' not allowed" in "\n".join(exc.value.details)

    def test_review_requires_item_id(self):
        event = make_event(item_id=None)
        with pytest.raises(ValidationError) as exc:
            DomainValidator().validate(event)
        assert "item_id is required" in "\n".join(exc.value.details)

    def test_plan_created_invalid_item(self):
        event = make_event(
            event_type="plan_created",
            subject="global",
            result="success",
            payload={
                "date": "2026-08-29",
                "mode": "standard",
                "available_time_min": 70,
                "items": [{"plan_item_id": "p1", "seq": 1, "kind": "bogus", "item_id": "x"}],
            },
        )
        with pytest.raises(ValidationError):
            DomainValidator().validate(event)

    def test_test_score_inconsistent(self):
        event = make_event(
            event_type="test_completed",
            result="partial",
            payload={
                "test_id": "t1",
                "mode": "quiz",
                "score": {"total": 3, "correct": 1, "incorrect": 1, "skipped": 0},
                "attempts": [
                    {"item_id": "00000000-0000-4000-8000-000000000101", "correct": True, "grade": 4}
                ],
            },
        )
        with pytest.raises(ValidationError):
            DomainValidator().validate(event)

    def test_skill_practice_outcome_invalid(self):
        event = make_event(
            event_type="skill_practice_completed",
            subject="labview",
            payload={
                "practice_item_id": "00000000-0000-4000-8000-000000000201",
                "skill_id": ["vi-basics"],
                "stage": "reproduce",
                "outcome": "brilliant",
            },
        )
        with pytest.raises(ValidationError):
            DomainValidator().validate(event)

    def test_unknown_payload_field_rejected(self):
        event = make_event(payload={"mode": "quiz", "correct": True, "grade": 4, "mystery": 1})
        with pytest.raises(ValidationError) as exc:
            DomainValidator().validate(event)
        assert "unknown fields" in "\n".join(exc.value.details)
