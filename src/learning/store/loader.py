"""Event loader with strict diagnostics (contract §17)."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

from ..events.model import Event, EventType, Result, Subject
from ..events.validator import SchemaValidator, ValidationError
from .paths import event_filename, event_type_dir, parse_filename


def normalize_datetimes(value: Any) -> Any:
    """Recursively convert datetime/date scalars back to ISO strings."""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: normalize_datetimes(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_datetimes(item) for item in value]
    return value


class LoadError(Exception):
    """Raised when history contains invalid or conflicting data; never silent."""

    def __init__(self, diagnostics: list[str]):
        self.diagnostics = diagnostics
        super().__init__("\n".join(diagnostics))


class EventLoader:
    """Discovers history/**/*.yaml, parses and validates every event."""

    def __init__(self, root: Path, validator: SchemaValidator | None = None):
        self.root = Path(root)
        self.validator = validator or SchemaValidator()

    def load_all(self) -> list[Event]:
        diagnostics: list[str] = []
        events: list[Event] = []
        seen_ids: dict[str, str] = {}

        history_root = self.root / "history"
        if not history_root.exists():
            return []

        for type_dir in sorted(p for p in history_root.iterdir() if p.is_dir()):
            for path in sorted(p for p in type_dir.iterdir() if p.suffix == ".yaml"):
                filename = path.name
                parsed_name = parse_filename(filename)
                if parsed_name is None:
                    diagnostics.append(
                        f"malformed filename (expected "
                        f"YYYY-MM-DD_HHMMSS_<device>_<event_id_prefix8>.yaml): {path}"
                    )
                    continue

                try:
                    raw = self._read_yaml(path)
                except (yaml.YAMLError, OSError, ValueError) as exc:
                    diagnostics.append(f"invalid YAML at {path}: {exc}")
                    continue

                try:
                    event = self.validator.validate(raw)
                except ValidationError as exc:
                    diagnostics.append(
                        f"invalid event at {path}: {exc} "
                        f"[{'; '.join(exc.details)}]"
                    )
                    continue
                except Exception as exc:
                    diagnostics.append(f"invalid event at {path}: {exc}")
                    continue

                if not self._filename_matches_event(filename, event, path, diagnostics):
                    continue

                expected_dir = event_type_dir(event.event_type)
                if path.parent.name != expected_dir:
                    diagnostics.append(
                        f"event in wrong directory at {path}: expected history/{expected_dir}/, "
                        f"got history/{path.parent.name}/"
                    )
                    continue

                if event.event_id in seen_ids:
                    diagnostics.append(
                        f"duplicate event_id {event.event_id} in {seen_ids[event.event_id]} "
                        f"and {path}"
                    )
                    continue
                seen_ids[event.event_id] = str(path)

                event = Event(
                    event_id=event.event_id,
                    event_type=event.event_type,
                    schema_version=event.schema_version,
                    timestamp=event.timestamp,
                    device_id=event.device_id,
                    subject=event.subject,
                    item_id=event.item_id,
                    result=event.result,
                    payload=event.payload,
                    source_path=str(path),
                )
                events.append(event)

        if diagnostics:
            raise LoadError(diagnostics)
        return events

    def _read_yaml(self, path: Path) -> dict[str, Any]:
        with open(path, "r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
        if not isinstance(data, dict):
            raise ValueError("event file must contain a YAML mapping")
        # PyYAML parses unquoted ISO timestamps/dates into datetime/date
        # objects; normalize back to contract strings (recursively).
        return normalize_datetimes(data)

    def _filename_matches_event(
        self,
        filename: str,
        event: Event,
        path: Path,
        diagnostics: list[str],
    ) -> bool:
        expected = event_filename(event)
        if filename != expected:
            diagnostics.append(
                f"filename/content mismatch at {path}: expected {expected}, got {filename}"
            )
            return False
        return True
