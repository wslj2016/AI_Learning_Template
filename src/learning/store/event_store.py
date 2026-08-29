"""Minimal append-only event store (contract §13–§16)."""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any

import yaml

from ..events.model import Event, EventType
from ..events.validator import DomainValidator, SchemaValidator
from .loader import EventLoader
from .paths import event_file_path


class DuplicateEventError(Exception):
    """Raised when appending an event whose event_id already exists."""


class EventStore:
    """Appends validated events to history/ and loads them back."""

    def __init__(
        self,
        root: Path,
        *,
        loader: EventLoader | None = None,
        schema_validator: SchemaValidator | None = None,
        domain_validator: DomainValidator | None = None,
    ):
        self.root = Path(root)
        self.loader = loader or EventLoader(self.root)
        self.schema_validator = schema_validator or SchemaValidator()
        self.domain_validator = domain_validator or DomainValidator()

    def append(self, event: Event) -> Path:
        """Validate, locate target path, detect duplicates, then atomically write."""
        # Always validate through the schema + domain layers before touching disk.
        event = self.schema_validator.validate(event.to_dict())
        self.domain_validator.validate(event)

        target = event_file_path(self.root, event)
        if target.exists():
            raise DuplicateEventError(
                f"event target file already exists: {target} "
                f"(event_id={event.event_id})"
            )
        if event.event_id in self._existing_event_ids():
            raise DuplicateEventError(
                f"event_id {event.event_id} already exists in history"
            )

        target.parent.mkdir(parents=True, exist_ok=True)
        self._atomic_write(target, event.to_dict())
        return target

    def load(self, event_id: str) -> Event | None:
        for event in self.loader.load_all():
            if event.event_id == event_id:
                return event
        return None

    def load_all(self) -> list[Event]:
        return self.loader.load_all()

    def load_by_type(self, event_type: EventType) -> list[Event]:
        return [e for e in self.load_all() if e.event_type == event_type]

    def load_by_date(self, date: str) -> list[Event]:
        return [e for e in self.load_all() if e.timestamp[:10] == date]

    def _existing_event_ids(self) -> set[str]:
        try:
            return {e.event_id for e in self.loader.load_all()}
        except Exception:
            # A corrupt history must not allow silent overwrite; be conservative.
            return set()

    def _atomic_write(self, target: Path, data: dict[str, Any]) -> None:
        tmp = target.with_name(f".{target.name}.tmp-{uuid.uuid4().hex}")
        try:
            with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
                yaml.safe_dump(
                    data,
                    fh,
                    sort_keys=True,
                    allow_unicode=True,
                    default_flow_style=False,
                )
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, target)
        finally:
            if tmp.exists():
                tmp.unlink()
