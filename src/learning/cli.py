"""Minimal CLI: validate-event, append-event, list-events, rebuild-state."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import Sequence

import yaml

from . import __version__
from .events.model import EventType
from .events.validator import DomainValidator, SchemaValidator, ValidationError
from .projection import Projector, StateWriter
from .store import DuplicateEventError, EventLoader, EventStore, LoadError
from .store.loader import normalize_datetimes


def find_repo_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if (candidate / "config" / "project.yaml").is_file():
            return candidate
    return current


def _load_event_file(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValidationError("event file must contain a YAML mapping")
    return normalize_datetimes(data)


def cmd_validate_event(args: argparse.Namespace) -> int:
    try:
        raw = _load_event_file(Path(args.file))
        event = SchemaValidator().validate(raw)
        DomainValidator().validate(event)
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    print(f"OK: {event.event_id} {event.event_type.value} {event.timestamp}")
    return 0


def cmd_append_event(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    try:
        raw = _load_event_file(Path(args.file))
        if args.device:
            existing = raw.get("device_id")
            if existing is not None and existing != args.device:
                print(
                    f"ERROR: --device {args.device} conflicts with file device_id {existing!r}",
                    file=sys.stderr,
                )
                return 1
            raw["device_id"] = args.device
        event = SchemaValidator().validate(raw)
        DomainValidator().validate(event)
        store = EventStore(root)
        target = store.append(event)
    except (OSError, yaml.YAMLError, ValidationError, LoadError, DuplicateEventError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"APPENDED: {target}")
    return 0


def cmd_list_events(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    try:
        events = EventLoader(root).load_all()
    except LoadError as exc:
        print(f"ERROR:\n{exc}", file=sys.stderr)
        return 1
    if args.type:
        events = [e for e in events if e.event_type == EventType(args.type)]
    if args.date:
        events = [e for e in events if e.timestamp[:10] == args.date]
    for event in sorted(events, key=lambda e: (e.timestamp, e.device_id, e.event_id)):
        item = event.item_id or "-"
        result = event.result.value if event.result else "-"
        print(
            f"{event.event_id} {event.event_type.value} {event.timestamp} "
            f"{event.device_id} {event.subject.value} item={item} result={result}"
        )
    print(f"TOTAL: {len(events)}")
    return 0


def cmd_rebuild_state(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    try:
        events = EventLoader(root).load_all()
        projected = Projector().project(events)
        state_root = root / "state"
        if state_root.exists():
            shutil.rmtree(state_root)
        written = StateWriter(state_root).write(projected)
    except (LoadError, ValidationError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(
        f"REBUILT: {len(written)} state file(s), "
        f"{projected.event_count} event(s), as_of={projected.as_of}"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="learning",
        description="AI_Learning_Template learning core (event store + projector)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser("validate-event", help="validate one event YAML file")
    p_validate.add_argument("file")
    p_validate.set_defaults(func=cmd_validate_event)

    p_append = sub.add_parser("append-event", help="append a validated event to history/")
    p_append.add_argument("file")
    p_append.add_argument("--device", help="device_id override/injection")
    p_append.add_argument("--root")
    p_append.set_defaults(func=cmd_append_event)

    p_list = sub.add_parser("list-events", help="list events from history/")
    p_list.add_argument("--type", dest="type", help="filter by event_type")
    p_list.add_argument("--date", help="filter by YYYY-MM-DD")
    p_list.add_argument("--root")
    p_list.set_defaults(func=cmd_list_events)

    p_rebuild = sub.add_parser("rebuild-state", help="rebuild state/ from history/")
    p_rebuild.add_argument("--root")
    p_rebuild.set_defaults(func=cmd_rebuild_state)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
