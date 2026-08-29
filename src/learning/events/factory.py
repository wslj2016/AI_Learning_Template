"""Unified event creation entry point (contract §11)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Callable

from .model import CURRENT_SCHEMA_VERSION, Event, EventType, Result, Subject
from .validator import DomainValidator, SchemaValidator


Clock = Callable[[], datetime]


def _default_clock() -> datetime:
    return datetime.now().astimezone()


class EventFactory:
    """Creates validated events. Never writes history or state."""

    def __init__(
        self,
        device_id: str,
        *,
        clock: Clock = _default_clock,
        id_generator: Callable[[], str] | None = None,
        schema_version: int = CURRENT_SCHEMA_VERSION,
    ):
        self.device_id = device_id
        self.clock = clock
        self.id_generator = id_generator or (lambda: str(uuid.uuid4()))
        self.schema_version = schema_version
        self.schema_validator = SchemaValidator()
        self.domain_validator = DomainValidator(schema_version)

    def create(
        self,
        event_type: EventType,
        subject: Subject,
        payload: dict[str, Any],
        *,
        item_id: str | None = None,
        result: Result | None = None,
        timestamp: str | None = None,
    ) -> Event:
        event = Event(
            event_id=self.id_generator(),
            event_type=event_type,
            schema_version=self.schema_version,
            timestamp=timestamp or self.clock().isoformat(timespec="seconds"),
            device_id=self.device_id,
            subject=subject,
            item_id=item_id,
            result=result,
            payload=payload,
        )
        # Full validation: schema layer, then domain layer.
        raw = self.schema_validator.validate(event.to_dict())
        if raw != event:
            event = raw
        self.domain_validator.validate(event)
        return event
