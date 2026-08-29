"""Event file path helpers (contract: docs/event-schema.md §5)."""

from __future__ import annotations

import re
from pathlib import Path

from ..events.model import Event, EventType


EVENT_FILENAME_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})_(?P<time>\d{6})_"
    r"(?P<device>[a-z0-9-]{1,32})_(?P<prefix>[0-9a-f]{8})\.yaml$"
)

# Contract directory labels (docs/event-schema.md §5).
EVENT_TYPE_DIRS: dict[EventType, str] = {
    EventType.CONTENT_IMPORTED: "imports",
    EventType.CHECKIN_RECORDED: "checkins",
    EventType.PLAN_CREATED: "plans",
    EventType.PLAN_REPLANNED: "plans",
    EventType.STUDY_SESSION_COMPLETED: "sessions",
    EventType.REVIEW_COMPLETED: "reviews",
    EventType.TEST_COMPLETED: "tests",
    EventType.MISTAKE_RECORDED: "mistakes",
    EventType.SKILL_PRACTICE_COMPLETED: "skill_practices",
    EventType.PLAN_COMPLETED: "plans",
}


def event_type_dir(event_type: EventType) -> str:
    return EVENT_TYPE_DIRS[event_type]


def event_filename(event: Event) -> str:
    """YYYY-MM-DD_HHMMSS_<device>_<event_id_prefix>.yaml"""
    ts = event.timestamp
    date_time = ts[:19].replace("T", "_").replace(":", "")
    return f"{date_time}_{event.device_id}_{event.event_id[:8]}.yaml"


def event_file_path(root: Path, event: Event) -> Path:
    """history/<event_type>/<filename>.yaml"""
    return root / "history" / event_type_dir(event.event_type) / event_filename(event)


def parse_filename(filename: str) -> dict[str, str] | None:
    match = EVENT_FILENAME_RE.match(filename)
    if not match:
        return None
    return match.groupdict()
