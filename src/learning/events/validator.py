"""Event validation split into schema layer and domain layer (contract §7, §10)."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from .model import (
    CURRENT_SCHEMA_VERSION,
    SUPPORTED_SCHEMA_VERSIONS,
    Event,
    EventType,
    Result,
    Subject,
)
from .schema import PAYLOAD_CONTRACTS, PLAN_KINDS, PLAN_MODES, PLAN_STATUSES, PRACTICE_OUTCOMES, PRACTICE_STAGES


EVENT_ID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)
DEVICE_ID_RE = re.compile(r"^[a-z0-9-]{1,32}$")


class ValidationError(Exception):
    """Raised when an event fails schema or domain validation."""

    def __init__(self, message: str, details: list[str] | None = None):
        super().__init__(message)
        self.details = details or [message]


def _is_uuid(value: Any) -> bool:
    return isinstance(value, str) and bool(EVENT_ID_RE.match(value))


def _is_valid_timestamp(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


class SchemaValidator:
    """Structural validation: required fields, types, formats, enums, schema version."""

    def validate(self, data: dict[str, Any]) -> Event:
        details: list[str] = []
        if not isinstance(data, dict):
            raise ValidationError("event must be a YAML mapping", ["event must be a mapping"])

        event_id = data.get("event_id")
        if not isinstance(event_id, str) or not _is_uuid(event_id):
            details.append(f"event_id must be a UUID string, got {event_id!r}")

        raw_type = data.get("event_type")
        try:
            event_type = EventType(raw_type)
        except (ValueError, TypeError):
            details.append(f"event_type must be one of {[e.value for e in EventType]}, got {raw_type!r}")
            event_type = None

        schema_version = data.get("schema_version")
        if not isinstance(schema_version, int) or isinstance(schema_version, bool):
            details.append(f"schema_version must be a positive integer, got {schema_version!r}")
        elif schema_version not in SUPPORTED_SCHEMA_VERSIONS:
            details.append(
                f"unsupported schema_version {schema_version!r}; supported: "
                f"{sorted(SUPPORTED_SCHEMA_VERSIONS)}"
            )

        timestamp = data.get("timestamp")
        if not _is_valid_timestamp(timestamp):
            details.append(f"timestamp must be ISO 8601 with offset, got {timestamp!r}")

        device_id = data.get("device_id")
        if not isinstance(device_id, str) or not DEVICE_ID_RE.match(device_id):
            details.append(
                f"device_id must match {DEVICE_ID_RE.pattern}, got {device_id!r}"
            )

        try:
            subject = Subject(data.get("subject"))
        except (ValueError, TypeError):
            details.append(
                f"subject must be one of {[s.value for s in Subject]}, got {data.get('subject')!r}"
            )
            subject = None

        try:
            result = Result(data.get("result")) if data.get("result") is not None else None
        except (ValueError, TypeError):
            details.append(
                f"result must be one of {[r.value for r in Result]}, got {data.get('result')!r}"
            )
            result = None

        item_id = data.get("item_id")
        if item_id is not None and not _is_uuid(item_id):
            details.append(f"item_id must be a UUID string or null, got {item_id!r}")

        payload = data.get("payload")
        if not isinstance(payload, dict):
            details.append(f"payload must be a mapping, got {type(payload).__name__}")
        else:
            if not isinstance(data.get("payload"), dict):
                payload = {}

        if details:
            raise ValidationError("event envelope failed schema validation", details)

        return Event(
            event_id=event_id,
            event_type=event_type,
            schema_version=schema_version,
            timestamp=timestamp,
            device_id=device_id,
            subject=subject,
            item_id=item_id,
            result=result,
            payload=payload,
        )


class DomainValidator:
    """Semantic validation: event type / payload consistency, item/subject/result rules."""

    def __init__(self, current_schema_version: int = CURRENT_SCHEMA_VERSION):
        self.current_schema_version = current_schema_version

    def validate(self, event: Event) -> None:
        details: list[str] = []
        contract = PAYLOAD_CONTRACTS[event.event_type]

        if event.subject not in contract.allowed_subjects:
            details.append(
                f"subject {event.subject.value!r} not allowed for {event.event_type.value}; "
                f"allowed: {sorted(s.value for s in contract.allowed_subjects)}"
            )

        if event.result is not None and event.result not in contract.allowed_results:
            details.append(
                f"result {event.result.value!r} not allowed for {event.event_type.value}; "
                f"allowed: {sorted(r.value for r in contract.allowed_results)}"
            )

        missing = sorted(contract.required - set(event.payload))
        if missing:
            details.append(
                f"payload missing required fields for {event.event_type.value}: {missing}"
            )

        unknown = sorted(set(event.payload) - contract.required - contract.optional)
        if unknown:
            details.append(
                f"payload has unknown fields for {event.event_type.value}: {unknown}"
            )

        if contract.item_id == "required" and not event.item_id:
            details.append(f"item_id is required for {event.event_type.value}")
        elif contract.item_id == "forbidden" and event.item_id:
            details.append(f"item_id must be null for {event.event_type.value}")
        elif contract.item_id == "plan_id" and not event.item_id:
            details.append(f"item_id (plan_id) is required for {event.event_type.value}")

        details.extend(self._type_specific_checks(event))

        if details:
            raise ValidationError(
                f"event {event.event_id} failed domain validation", details
            )

    def _type_specific_checks(self, event: Event) -> list[str]:
        details: list[str] = []
        payload = event.payload

        if event.event_type == EventType.CHECKIN_RECORDED:
            slots = payload.get("slots")
            if not isinstance(slots, list) or not slots:
                details.append("checkin payload slots must be a non-empty list")
            else:
                for slot in slots:
                    if not isinstance(slot, dict) or "period" not in slot:
                        details.append(f"checkin slot must be a mapping with period: {slot!r}")
                        continue
                    if slot["period"] not in {"lunch", "evening", "other"}:
                        details.append(
                            f"checkin slot period {slot['period']!r} not in "
                            "lunch/evening/other"
                        )
                    minutes = slot.get("available_min")
                    certain = slot.get("certain", False)
                    if minutes is not None and (
                        not isinstance(minutes, int) or minutes < 0
                    ):
                        details.append(
                            f"checkin slot available_min must be non-negative int or null: {slot!r}"
                        )
                    if minutes is None and certain:
                        details.append(
                            f"checkin slot available_min=null requires certain=false: {slot!r}"
                        )

        elif event.event_type == EventType.PLAN_CREATED:
            mode = payload.get("mode")
            if mode not in PLAN_MODES:
                details.append(f"plan mode {mode!r} not in {sorted(PLAN_MODES)}")
            available = payload.get("available_time_min")
            if not isinstance(available, int) or available < 0:
                details.append("plan available_time_min must be a non-negative int")
            items = payload.get("items")
            if not isinstance(items, list) or not items:
                details.append("plan items must be a non-empty list")
            else:
                for item in items:
                    if not isinstance(item, dict):
                        details.append(f"plan item must be a mapping: {item!r}")
                        continue
                    if item.get("kind") not in PLAN_KINDS:
                        details.append(
                            f"plan item kind {item.get('kind')!r} not in {sorted(PLAN_KINDS)}"
                        )
                    if not isinstance(item.get("item_id"), str):
                        details.append(f"plan item item_id missing: {item!r}")

        elif event.event_type == EventType.PLAN_REPLANNED:
            if not _is_uuid(payload.get("replanned_from_event_id")):
                details.append("plan_replanned replanned_from_event_id must be a UUID")
            remaining = payload.get("remaining_time_min")
            if not isinstance(remaining, int) or remaining < 0:
                details.append("plan_replanned remaining_time_min must be a non-negative int")

        elif event.event_type == EventType.REVIEW_COMPLETED:
            correct = payload.get("correct")
            grade = payload.get("grade")
            if not isinstance(correct, bool):
                details.append("review payload correct must be a boolean")
            if not isinstance(grade, int) or not 0 <= grade <= 5:
                details.append("review payload grade must be an int in 0..5")

        elif event.event_type == EventType.TEST_COMPLETED:
            score = payload.get("score")
            attempts = payload.get("attempts")
            if not isinstance(score, dict):
                details.append("test score must be a mapping")
            else:
                total = score.get("total")
                correct = score.get("correct", 0)
                incorrect = score.get("incorrect", 0)
                skipped = score.get("skipped", 0)
                if not isinstance(total, int) or total < 0:
                    details.append("test score.total must be a non-negative int")
                if not isinstance(correct, int) or not isinstance(incorrect, int) or not isinstance(skipped, int):
                    details.append("test score correct/incorrect/skipped must be ints")
                elif isinstance(total, int) and correct + incorrect + skipped != total:
                    details.append(
                        "test score inconsistent: total != correct + incorrect + skipped"
                    )
            if not isinstance(attempts, list) or not attempts:
                details.append("test attempts must be a non-empty list")
            else:
                for attempt in attempts:
                    if not isinstance(attempt, dict) or "item_id" not in attempt:
                        details.append(f"test attempt must be a mapping with item_id: {attempt!r}")
                    elif not _is_uuid(attempt["item_id"]):
                        details.append(f"test attempt item_id must be a UUID: {attempt!r}")

        elif event.event_type == EventType.MISTAKE_RECORDED:
            if event.payload.get("item_id") != event.item_id:
                details.append("mistake payload item_id must match envelope item_id")

        elif event.event_type == EventType.SKILL_PRACTICE_COMPLETED:
            if payload.get("practice_item_id") != event.item_id:
                details.append(
                    "skill_practice payload practice_item_id must match envelope item_id"
                )
            skills = payload.get("skill_id")
            if not isinstance(skills, list) or not skills:
                details.append("skill_practice skill_id must be a non-empty list")
            if payload.get("stage") not in PRACTICE_STAGES:
                details.append(
                    f"skill_practice stage {payload.get('stage')!r} not in {sorted(PRACTICE_STAGES)}"
                )
            if payload.get("outcome") not in PRACTICE_OUTCOMES:
                details.append(
                    f"skill_practice outcome {payload.get('outcome')!r} not in "
                    f"{sorted(PRACTICE_OUTCOMES)}"
                )

        elif event.event_type == EventType.PLAN_COMPLETED:
            status = payload.get("status")
            if status not in PLAN_STATUSES:
                details.append(f"plan_completed status {status!r} not in {sorted(PLAN_STATUSES)}")
            if payload.get("plan_id") != event.item_id:
                details.append("plan_completed payload plan_id must match envelope item_id")

        elif event.event_type == EventType.STUDY_SESSION_COMPLETED:
            if payload.get("session_id") != event.item_id:
                details.append("session payload session_id must match envelope item_id")
            for key in ("started_at", "ended_at"):
                if not _is_valid_timestamp(payload.get(key)):
                    details.append(f"session payload {key} must be ISO 8601")
            duration = payload.get("duration_min")
            if not isinstance(duration, int) or duration < 0:
                details.append("session duration_min must be a non-negative int")

        return details
