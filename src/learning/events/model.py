"""Core event envelope model (Phase 2.1 contract: docs/event-schema.md)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


CURRENT_SCHEMA_VERSION = 1
SUPPORTED_SCHEMA_VERSIONS = frozenset({1})


class EventType(str, Enum):
    CONTENT_IMPORTED = "content_imported"
    CHECKIN_RECORDED = "checkin_recorded"
    PLAN_CREATED = "plan_created"
    PLAN_REPLANNED = "plan_replanned"
    STUDY_SESSION_COMPLETED = "study_session_completed"
    REVIEW_COMPLETED = "review_completed"
    TEST_COMPLETED = "test_completed"
    MISTAKE_RECORDED = "mistake_recorded"
    SKILL_PRACTICE_COMPLETED = "skill_practice_completed"
    PLAN_COMPLETED = "plan_completed"


class Subject(str, Enum):
    JAPANESE = "japanese"
    LABVIEW = "labview"
    GLOBAL = "global"


class Result(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    PARTIAL = "partial"
    SKIPPED = "skipped"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Event:
    """Unified event envelope (one event = one immutable history file)."""

    event_id: str
    event_type: EventType
    schema_version: int
    timestamp: str
    device_id: str
    subject: Subject
    item_id: str | None
    result: Result | None
    payload: dict[str, Any] = field(default_factory=dict)
    # Loader-only provenance; never serialized to history files.
    source_path: str | None = field(default=None, compare=False, repr=False)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "schema_version": self.schema_version,
            "timestamp": self.timestamp,
            "device_id": self.device_id,
            "subject": self.subject.value,
            "result": self.result.value if self.result is not None else None,
            "payload": self.payload,
        }
        if self.item_id is not None:
            data["item_id"] = self.item_id
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Event":
        return cls(
            event_id=data["event_id"],
            event_type=EventType(data["event_type"]),
            schema_version=data["schema_version"],
            timestamp=data["timestamp"],
            device_id=data["device_id"],
            subject=Subject(data["subject"]),
            item_id=data.get("item_id"),
            result=Result(data["result"]) if data.get("result") is not None else None,
            payload=data.get("payload") or {},
        )
