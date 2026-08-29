"""Minimal CLI: validate-event, append-event, list-events, rebuild-state."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import Sequence

import yaml

from . import __version__
from .content import ContentLoader, ContentStats, ContentValidationError, ContentValidator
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


def cmd_list_curriculum(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    index = ContentLoader(root).load()
    for curriculum in sorted(index.curricula, key=lambda c: c.curriculum_id):
        modules = ", ".join(m.module_id for m in curriculum.modules)
        print(
            f"{curriculum.curriculum_id} [{curriculum.domain}] v{curriculum.version} "
            f"modules={len(curriculum.modules)} ({modules})"
        )
        print(f"  goal: {curriculum.goal}")
    print(f"TOTAL: {len(index.curricula)}")
    return 0


def cmd_show_curriculum(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    index = ContentLoader(root).load()
    curriculum = next(
        (c for c in index.curricula if c.curriculum_id == args.curriculum_id), None
    )
    if curriculum is None:
        print(f"ERROR: curriculum {args.curriculum_id!r} not found", file=sys.stderr)
        return 1
    print(f"# {curriculum.title} (v{curriculum.version})")
    print(f"goal: {curriculum.goal}")
    if curriculum.prerequisites:
        print(f"prerequisites: {', '.join(curriculum.prerequisites)}")
    print("completion_criteria:")
    for criterion in curriculum.completion_criteria:
        print(f"  - {criterion}")
    print("modules:")
    for module in sorted(curriculum.modules, key=lambda m: m.order):
        prereq = ", ".join(module.prerequisite_modules) or "-"
        items = ", ".join(item.slug for item in module.items) or "(none)"
        print(
            f"  {module.order}. {module.module_id} — {module.title} "
            f"[prereq: {prereq}]"
        )
        print(f"     items: {items}")
    return 0


def cmd_list_content(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    index = ContentLoader(root).load()
    items = [
        item
        for item in index.items.values()
        if (not args.domain or item.domain == args.domain)
        and (not args.type or item.item_type == args.type)
    ]
    for item in sorted(items, key=lambda i: (i.domain, i.item_type, i.slug)):
        print(
            f"{item.item_id} {item.domain}/{item.item_type} {item.slug} "
            f"v{item.content_version} {item.title}"
        )
    print(f"TOTAL: {len(items)}")
    return 0


def cmd_show_content(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    index = ContentLoader(root).load()
    item = index.items_by_slug.get(args.item) or index.items.get(args.item)
    if item is None:
        print(f"ERROR: content {args.item!r} not found", file=sys.stderr)
        return 1
    data = {
        "item_id": item.item_id,
        "slug": item.slug,
        "domain": item.domain,
        "item_type": item.item_type,
        "content_version": item.content_version,
        "status": item.status,
        "source": item.source,
        "relations": item.relations,
        "content": item.content,
    }
    yaml.safe_dump(data, sys.stdout, sort_keys=True, allow_unicode=True, default_flow_style=False)
    return 0


def cmd_validate_content(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    index = ContentLoader(root).load()
    diagnostics = ContentValidator().validate(index)
    if diagnostics:
        for diagnostic in diagnostics:
            print(diagnostic, file=sys.stderr)
        print(f"FAIL: {len(diagnostics)} diagnostic(s)", file=sys.stderr)
        return 1
    print(
        f"OK: {len(index.curricula)} curriculum, {len(index.items)} items, "
        f"{len(index.tasks)} tasks, {len(index.external_materials)} external materials"
    )
    return 0


def cmd_list_tasks(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    index = ContentLoader(root).load()
    tasks = [
        task
        for task in index.tasks
        if (not args.domain or task.domain == args.domain)
        and (not args.kind or task.kind == args.kind)
    ]
    for task in sorted(tasks, key=lambda t: (t.domain, t.task_id)):
        print(
            f"{task.task_id} [{task.domain}] {task.kind} -> {task.event_type} "
            f"items={len(task.items)} self_contained={task.self_contained} {task.title}"
        )
    print(f"TOTAL: {len(tasks)}")
    return 0


def cmd_show_task(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    index = ContentLoader(root).load()
    task = next((t for t in index.tasks if t.task_id == args.task_id), None)
    if task is None:
        print(f"ERROR: task {args.task_id!r} not found", file=sys.stderr)
        return 1
    data = {
        "task_id": task.task_id,
        "domain": task.domain,
        "title": task.title,
        "kind": task.kind,
        "event_type": task.event_type,
        "self_contained": task.self_contained,
        "estimated_min": task.estimated_min,
        "items": [item.slug for item in task.items],
        "instructions": task.instructions,
        "assessment": task.assessment,
    }
    yaml.safe_dump(data, sys.stdout, sort_keys=True, allow_unicode=True, default_flow_style=False)
    return 0


def cmd_validate_independence(args: argparse.Namespace) -> int:
    """验证：不加载 External Materials 时 Core Curriculum 仍可 validate/load。"""
    root = find_repo_root(Path(args.root) if args.root else None)
    index = ContentLoader(root).load(include_external=False)
    diagnostics = ContentValidator().validate(index)
    if diagnostics:
        for diagnostic in diagnostics:
            print(diagnostic, file=sys.stderr)
        print(f"FAIL: {len(diagnostics)} diagnostic(s)", file=sys.stderr)
        return 1
    print(
        f"INDEPENDENT OK: {len(index.curricula)} curriculum, {len(index.items)} items, "
        f"{len(index.tasks)} tasks, external materials excluded"
    )
    return 0


def cmd_content_stats(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    index = ContentLoader(root).load()
    print(ContentStats.to_yaml(index))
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

    p_curricula = sub.add_parser("list-curriculum", help="list curricula from content/")
    p_curricula.add_argument("--root")
    p_curricula.set_defaults(func=cmd_list_curriculum)

    p_show_curriculum = sub.add_parser("show-curriculum", help="show one curriculum")
    p_show_curriculum.add_argument("curriculum_id")
    p_show_curriculum.add_argument("--root")
    p_show_curriculum.set_defaults(func=cmd_show_curriculum)

    p_list_content = sub.add_parser("list-content", help="list learning content")
    p_list_content.add_argument("--domain")
    p_list_content.add_argument("--type")
    p_list_content.add_argument("--root")
    p_list_content.set_defaults(func=cmd_list_content)

    p_show_content = sub.add_parser("show-content", help="show one learning item")
    p_show_content.add_argument("item")
    p_show_content.add_argument("--root")
    p_show_content.set_defaults(func=cmd_show_content)

    p_validate_content = sub.add_parser("validate-content", help="validate all content")
    p_validate_content.add_argument("--root")
    p_validate_content.set_defaults(func=cmd_validate_content)

    p_list_tasks = sub.add_parser("list-tasks", help="list learning tasks")
    p_list_tasks.add_argument("--domain")
    p_list_tasks.add_argument("--kind")
    p_list_tasks.add_argument("--root")
    p_list_tasks.set_defaults(func=cmd_list_tasks)

    p_show_task = sub.add_parser("show-task", help="show one learning task")
    p_show_task.add_argument("task_id")
    p_show_task.add_argument("--root")
    p_show_task.set_defaults(func=cmd_show_task)

    p_independence = sub.add_parser("validate-independence", help="validate without external materials")
    p_independence.add_argument("--root")
    p_independence.set_defaults(func=cmd_validate_independence)

    p_stats = sub.add_parser("content-stats", help="deterministic content statistics")
    p_stats.add_argument("--root")
    p_stats.set_defaults(func=cmd_content_stats)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
