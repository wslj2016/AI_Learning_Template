"""Deterministic event ordering (contract §18: timestamp, device_id, event_id)."""

from __future__ import annotations

from datetime import datetime, timezone

from ..events.model import Event


def event_sort_key(event: Event) -> tuple[str, str, str]:
    """Normalize timestamp to UTC so offsets compare deterministically."""
    ts = datetime.fromisoformat(event.timestamp).astimezone(timezone.utc)
    return ts.isoformat(timespec="microseconds"), event.device_id, event.event_id


def sort_events(events: list[Event]) -> list[Event]:
    """Return a new list sorted by (timestamp, device_id, event_id)."""
    return sorted(events, key=event_sort_key)
