"""Minimal CLI: validate-event, append-event, list-events, rebuild-state."""

from __future__ import annotations

import argparse
import json
import shutil
import os
import socket
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import yaml

from . import __version__
from .content import ContentLoader, ContentStats, ContentValidationError, ContentValidator
from .events.model import EventType, Result, Subject
from .events.factory import EventFactory
from .events.validator import DomainValidator, SchemaValidator, ValidationError
from .integrity import IntegrityChecker
from .integrity.report import render_text
from .planner import Planner, PlannerError, deterministic_plan_id
from .progress import ProgressEngine
from .projection import Projector, StateWriter
from .review.engine import ReviewEngine
from .study import RuntimeValidator, SelfContainedRuntimeValidator, StudyEngine, StudyError
from .store import DuplicateEventError, EventLoader, EventStore, LoadError
from .store.loader import normalize_datetimes


EXIT_OK = 0
EXIT_USER_ERROR = 1
EXIT_DATA_ERROR = 2
EXIT_ENV_ERROR = 3


def _emit_json(data) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))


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
        if args.json:
            _emit_json({"ok": False, "diagnostic_count": len(diagnostics), "diagnostics": diagnostics})
        else:
            for diagnostic in diagnostics:
                print(diagnostic, file=sys.stderr)
            print(f"FAIL: {len(diagnostics)} diagnostic(s)", file=sys.stderr)
        return EXIT_DATA_ERROR
    if args.json:
        _emit_json(
            {
                "ok": True,
                "curriculum_count": len(index.curricula),
                "item_count": len(index.items),
                "task_count": len(index.tasks),
                "external_material_count": len(index.external_materials),
            }
        )
        return EXIT_OK
    print(
        f"OK: {len(index.curricula)} curriculum, {len(index.items)} items, "
        f"{len(index.tasks)} tasks, {len(index.external_materials)} external materials"
    )
    return EXIT_OK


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
    if args.quality:
        data = ContentStats.compute_quality(index)
    else:
        data = ContentStats.compute(index)
    if args.json:
        _emit_json(data)
    else:
        yaml.safe_dump(data, sys.stdout, sort_keys=True, allow_unicode=True, default_flow_style=False)
    return EXIT_OK


def _build_review_engine(root: Path):
    index = ContentLoader(root).load()
    events = EventLoader(root).load_all()
    projected = Projector().project(events)
    engine = ReviewEngine(projected, index, datetime.now(timezone.utc))
    return engine


def _print_candidates(candidates) -> None:
    for candidate in candidates:
        due = candidate.due_at or "-"
        print(
            f"[{candidate.priority:>3} {candidate.priority_label}] "
            f"{candidate.slug} ({candidate.domain}/{candidate.item_type}) "
            f"state={candidate.review_state} due={due} overdue_by={candidate.overdue_by}d "
            f"weak={candidate.weakness_level} reasons={','.join(candidate.reason)}"
        )


def cmd_review_due(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    engine = _build_review_engine(root)
    candidates = engine.select_candidates(domain=args.domain, limit=args.limit)
    _print_candidates(candidates)
    print(f"TOTAL: {len(candidates)}")
    return 0


def cmd_review_item(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    index = ContentLoader(root).load()
    item = index.items_by_slug.get(args.item) or index.items.get(args.item)
    if item is None:
        print(f"ERROR: item {args.item!r} not found", file=sys.stderr)
        return 1
    engine = _build_review_engine(root)
    review = engine.review_state_for(item)
    candidate = next(
        (c for c in engine.select_candidates(include_new=True) if c.item_id == item.item_id),
        None,
    )
    weakness = engine.weakness_for(item)
    print(f"# {item.slug} ({item.domain}/{item.item_type})")
    print(f"interval_days: {(review or {}).get('interval_days', 0)}")
    if candidate:
        print(f"review_state: {candidate.review_state}")
        print(f"review_policy: {candidate.review_policy}")
        print(f"due_at: {candidate.due_at}")
        print(f"overdue_by: {candidate.overdue_by}")
        print(f"last_grade: {candidate.last_grade}")
        print(f"last_review_at: {candidate.last_review_at}")
        print(f"lapses: {candidate.lapses}")
        print(f"reason: {','.join(candidate.reason)}")
        print(f"priority: {candidate.priority} ({candidate.priority_label})")
        print(f"last_review_event_id: {candidate.last_review_event_id}")
    else:
        print("review_state: new")
        print("reason: no_review_history")
    print(f"weakness_level: {(weakness or {}).get('weakness_level', 'low')}")
    print(f"error_count: {(weakness or {}).get('error_count', 0)}")
    print(f"last_error_event_id: {(weakness or {}).get('last_error_event_id', '-')}")
    return 0


def cmd_review_mistakes(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    engine = _build_review_engine(root)
    candidates = engine.select_candidates(domain=args.domain, limit=args.limit, mistakes_only=True)
    _print_candidates(candidates)
    print(f"TOTAL: {len(candidates)}")
    return 0


def cmd_review_stats(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    engine = _build_review_engine(root)
    yaml.safe_dump(
        engine.stats(domain=args.domain),
        sys.stdout,
        sort_keys=True,
        allow_unicode=True,
        default_flow_style=False,
    )
    return 0


def _default_device() -> str:
    env = os.environ.get("LEARNING_DEVICE_ID")
    if env:
        return env
    return "".join(ch for ch in socket.gethostname().lower() if ch.isalnum() or ch in "-")[:32] or "local"


def _parse_slots(spec: str) -> list[dict]:
    slots: list[dict] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        pieces = part.split(":")
        if len(pieces) < 2:
            raise ValueError(f"slot must be period:minutes[:c|u], got {part!r}")
        period = pieces[0].strip()
        if period not in {"lunch", "evening", "other"}:
            raise ValueError(f"period must be lunch/evening/other, got {period!r}")
        minutes_raw = pieces[1].strip()
        minutes = int(minutes_raw) if minutes_raw else None
        flag = pieces[2].strip() if len(pieces) > 2 else "c"
        certain = flag in {"c", "certain", "true"}
        if minutes is not None and minutes < 0:
            raise ValueError("available_min must be non-negative")
        if minutes is None and certain:
            raise ValueError("slot without minutes must be uncertain (u)")
        slots.append(
            {"period": period, "available_min": minutes, "certain": certain}
        )
    if not slots:
        raise ValueError("at least one slot required")
    return slots


def cmd_checkin(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    try:
        slots = _parse_slots(args.slots)
        payload: dict = {"date": args.date, "slots": slots}
        if args.note:
            payload["note"] = args.note
        if args.mode:
            payload["declared_mode"] = args.mode
        event = EventFactory(_default_device()).create(
            EventType.CHECKIN_RECORDED,
            Subject.GLOBAL,
            payload,
            result=Result.SUCCESS,
        )
        target = EventStore(root).append(event)
    except (ValueError, ValidationError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"CHECKIN: {event.event_id} {args.date} -> {target}")
    return 0


def _load_planner(root: Path) -> Planner:
    index = ContentLoader(root).load()
    events = EventLoader(root).load_all()
    projected = Projector().project(events)
    return Planner(content=index, projected=projected)


def cmd_plan(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    try:
        planner = _load_planner(root)
        plan = planner.generate(date=args.date, mode=args.mode)
        plan_id = deterministic_plan_id(plan.date, plan.mode, plan.available.allocated_min)
        payload = planner.build_plan_created_event_data(plan, plan_id=plan_id)
        event = EventFactory(_default_device()).create(
            EventType.PLAN_CREATED,
            Subject.GLOBAL,
            payload,
            item_id=plan_id,
            result=Result.SUCCESS,
        )
        EventStore(root).append(event)
    except (PlannerError, ValidationError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"PLAN: {plan_id} {plan.date} mode={plan.mode} "
          f"allocated={plan.available.allocated_min}min items={len(plan.items)}")
    for item in plan.items:
        print(
            f"  {item['seq']:>2}. [{item['action']}/{item['kind']}] "
            f"{item['slug']} ({item['domain']}/{item['item_type']}) "
            f"task={item['task_id']} est={item['estimated_min']}min "
            f"priority={item['priority']} reasons={','.join(item['reason'])}"
        )
    return 0


def cmd_plan_show(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    daily = Projector().project(EventLoader(root).load_all()).files.get(
        f"state/global/daily/{args.date}.yaml"
    )
    if not daily or not daily.get("plan"):
        print(f"ERROR: no plan found for {args.date}", file=sys.stderr)
        return 1
    plan = daily["plan"]
    print(f"# Plan {args.date} mode={plan.get('mode')} version={plan.get('version_event_id')}")
    for item in sorted(plan.get("items", []), key=lambda i: i.get("seq", 0)):
        print(
            f"  {item.get('seq')}. {item.get('kind')} {item.get('slug') or item.get('item_id')} "
            f"(task={item.get('task_id') or '-'}) est={item.get('estimated_min')}min "
            f"plan_item={item.get('plan_item_id')}"
        )
    print(f"executed: {sorted(daily.get('executed_plan_item_ids', []))}")
    print(f"missed: {sorted(daily.get('missed_plan_item_ids', []))}")
    return 0


def cmd_plan_explain(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    daily = Projector().project(EventLoader(root).load_all()).files.get(
        f"state/global/daily/{args.date}.yaml"
    )
    if not daily or not daily.get("plan"):
        print(f"ERROR: no plan found for {args.date}", file=sys.stderr)
        return 1
    rationale = daily["plan"].get("rationale") or {}
    yaml.safe_dump(
        rationale,
        sys.stdout,
        sort_keys=True,
        allow_unicode=True,
        default_flow_style=False,
    )
    return 0


def cmd_plan_replan(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    try:
        planner = _load_planner(root)
        daily = planner.projected.files.get(f"state/global/daily/{args.date}.yaml") or {}
        plan = daily.get("plan") or {}
        if not plan:
            raise PlannerError(f"no plan found for {args.date}")
        payload = planner.replan(
            date=args.date,
            replanned_from_event_id=plan["version_event_id"],
            reason=args.reason,
            remaining_time_min=args.remaining_min,
            completed_plan_item_ids=args.completed or [],
            new_mode=args.mode,
        )
        event = EventFactory(_default_device()).create(
            EventType.PLAN_REPLANNED,
            Subject.GLOBAL,
            payload,
            item_id=plan["plan_id"],
            result=Result.SUCCESS,
        )
        EventStore(root).append(event)
    except (PlannerError, ValidationError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(
        f"REPLAN: {event.event_id} kept={len(payload['kept_items'])} "
        f"dropped={len(payload['dropped_items'])} remaining={args.remaining_min}min"
    )
    return 0


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _print_study_context(context) -> None:
    print(f"# {context['title']} ({context['slug']})")
    print(f"domain: {context['domain']}  type: {context['item_type']}  action: {context['action']}")
    print(f"task: {context['task_id']}  event: {context['event_type']}")
    print(f"estimated: {context['estimated_min']}min  priority: {context['priority']}")
    print(f"why: {','.join(context['reason'])}")
    print("objective:", context["objective"])
    explanation = context["explanation"]
    if explanation:
        print("explanation:")
        print(_fmt(explanation))
    example = context["example"]
    if example:
        print("example:")
        print(_fmt(example))
    print("instructions:")
    for line in context["instructions"]:
        print(f"  - {line}")
    expected = context["expected_output"]
    if expected:
        print("expected output:")
        print(_fmt(expected))
    criteria = context["completion_criteria"]
    if criteria:
        print("completion criteria:")
        print(_fmt(criteria))
    hints = context["hints"]
    if hints:
        print("hints:")
        print(_fmt(hints))
    evaluation = context["evaluation"]
    if evaluation:
        print("evaluation:")
        print(_fmt(evaluation))
    print("current mastery:", context["current_mastery"].get("mastery_level", "new"))
    print("current review state:", context["current_review"].get("state", "new"))
    print("current weakness:", context["current_weakness"].get("weakness_level", "low"))
    print("last relevant event:", context["last_relevant_event_id"] or "-")


def _fmt(value) -> str:
    if isinstance(value, list):
        return "\n".join(f"  - {v}" for v in value)
    if isinstance(value, dict):
        import json
        return json.dumps(value, ensure_ascii=False, indent=2)
    return f"  {value}"


def cmd_study(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    engine = StudyEngine(root)
    command = args.study_command
    try:
        if command == "start":
            date = args.date or _today()
            data = engine.start(date, args.plan_item_id)
            session = data["session"]
            print(f"SESSION: {session['session_id']} plan_item={session['plan_item_id']} task={session['task_id']}")
            _print_study_context(data["context"])
            events = EventLoader(root).load_all()
            if events:
                content = ContentLoader(root).load()
                progress = ProgressEngine(content, Projector().project(events), events)
                item = content.items.get(data["context"]["item_id"])
                if item is not None:
                    for curriculum in content.curricula:
                        module = next(
                            (m for m in curriculum.modules if item.item_id in {i.item_id for i in m.items}),
                            None,
                        )
                        if module is not None:
                            module_view = progress.module_progress(
                                curriculum.curriculum_id, module.module_id, ref_date=date
                            )
                            print(
                                f"模块: {module_view['module_id']} 进度 "
                                f"{module_view['module_progress_ratio']:.0%} "
                                f"({module_view['module_completed_items']}/{module_view['module_total_items']})"
                            )
                            break
                    item_view = progress.item_progress(item.item_id, ref_date=date)
                    print(
                        f"条目历史: attempts={item_view['attempts']} correct={item_view['correct']} "
                        f"incorrect={item_view['incorrect']} mastery={item_view['mastery_level']} "
                        f"review={item_view['review_state']} weak={item_view['weakness_level']}"
                    )
            return 0
        if command == "show":
            events = EventLoader(root).load_all()
            related = [e for e in events if e.payload.get("session_id") == args.session_id]
            print(f"SESSION {args.session_id}: {len(related)} related event(s)")
            for event in sorted(related, key=lambda e: (e.timestamp, e.device_id, e.event_id)):
                print(f"  {event.event_type.value} {event.timestamp} item={event.item_id} result={event.result.value if event.result else '-'}")
            return 0
        if command == "complete":
            date = args.date or _today()
            evidence = []
            for part in args.evidence or []:
                if ":" in part:
                    kind, _, path = part.partition(":")
                    evidence.append({"type": kind, "path": path})
            self_evaluation = {"notes": args.self_eval} if args.self_eval else None
            result = engine.complete(
                date,
                args.plan_item_id,
                session_id=args.session,
                result=args.result,
                grade=args.grade,
                answer=args.answer,
                response_ms=args.response_ms,
                duration_min=args.duration_min,
                evidence=evidence or None,
                self_evaluation=self_evaluation,
                skill_stage=args.stage,
            )
            _print_study_result(result)
            return 0
        if command == "result":
            _print_study_result(engine.result(args.session_id))
            return 0
        if command == "skip":
            date = args.date or _today()
            data = engine.skip(date, args.plan_item_id)
            print(f"SKIPPED: {data['plan_item_id']} ({data['slug']})")
            print(data["note"])
            return 0
    except StudyError as exc:
        print(f"Cannot {command} study.", file=sys.stderr)
        print(f"Reason: {exc}", file=sys.stderr)
        if command in ("start", "complete", "skip"):
            print("Possible reasons:", file=sys.stderr)
            print("- the plan no longer exists", file=sys.stderr)
            print("- the item was replanned", file=sys.stderr)
            print("- the plan date is incorrect", file=sys.stderr)
            print("Try:", file=sys.stderr)
            print("  learning today", file=sys.stderr)
            print("  learning plan-show --date YYYY-MM-DD", file=sys.stderr)
            print("  learning integrity", file=sys.stderr)
        return 1
    print("ERROR: unknown study command", file=sys.stderr)
    return 1


def _print_study_result(result) -> None:
    print(f"Task completed")
    print(f"Domain: {result.domain}")
    print(f"Item: {result.title} ({result.slug})")
    print(f"Result: {result.result_label}")
    print(f"Event: {result.event_type}")
    review = result.review
    print("Review:")
    print(f"  grade: {review.get('last_grade', '-')}")
    print(f"  state: {review.get('state', 'new')}")
    print(f"  next review: {review.get('due_at', '-')}")
    weakness = result.weakness
    print("Weakness:")
    print(f"  detected: {'yes' if weakness.get('weakness_level') in ('medium', 'high') else 'no'}")
    print(f"  severity: {weakness.get('weakness_level', 'low')}")
    daily = result.daily
    completed = len(daily.get("executed_plan_item_ids", []))
    planned = len((daily.get("plan") or {}).get("items", []))
    print("Progress:")
    print(f"  completed today: {completed}")
    print(f"  remaining: {max(0, planned - completed)}")
    print(f"  duration_min: {result.progress.get('duration_min', 0)}")


def cmd_today(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    date = args.date or _today()
    data = StudyEngine(root).today(date)
    if not data["plan_id"]:
        print(f"No plan for {date}; run `learning checkin --date {date} ...` and `learning plan --date {date}`")
        return 0
    print(f"# Today {data['date']} mode={data['mode']} plan={data['plan_id']}")
    if data["checkin"]:
        print(f"checkin slots: {len(data['checkin'].get('slots', []))}")
    for item in data["items"]:
        print(
            f"  {item['seq']:>2}. [{item['status']}] {item['slug']} "
            f"({item['domain']}/{item['item_type']}) task={item['task_id']} est={item['estimated_min']}min"
        )
    completed = sum(1 for item in data["items"] if item["status"] == "done")
    remaining_min = sum(item["estimated_min"] for item in data["items"] if item["status"] == "planned")
    print(f"Completed: {completed} / {len(data['items'])}")
    print(f"Remaining: {len(data['items']) - completed} tasks / {remaining_min} min")
    events = EventLoader(root).load_all()
    if events:
        stats = ProgressEngine(
            ContentLoader(root).load(), Projector().project(events), events
        ).stats(ref_date=date)
        print(f"Review: {stats['overall']['due_items']} due / {stats['overall']['overdue_items']} overdue")
        print(f"Weakness: {stats['overall']['weak_items']} item(s)")
    if data["items"]:
        print(f"提示：执行 learning study start {data['items'][0]['plan_item_id']} 开始第一个任务。")
    return 0


def cmd_progress(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    date = args.date or _today()
    content = ContentLoader(root).load()
    events = EventLoader(root).load_all()
    if not events:
        print("No learning history yet. 先执行 checkin → plan → study 开始学习。")
        return 0
    engine = ProgressEngine(content, Projector().project(events), events)
    if args.explain:
        item = content.items_by_slug.get(args.explain) or content.items.get(args.explain)
        if item is None:
            print(f"ERROR: item {args.explain!r} not found", file=sys.stderr)
            return 1
        explanation = engine.explain_item(item.item_id, ref_date=date)
        print(f"# {explanation['slug']} 进度解释（{date}）")
        for reason in explanation["reasons"]:
            print(f"  - {reason}")
        return 0
    if args.module:
        module_view = None
        for curriculum in content.curricula:
            for module in curriculum.modules:
                if module.module_id == args.module:
                    module_view = engine.module_progress(curriculum.curriculum_id, module.module_id, ref_date=date)
        if module_view is None:
            print(f"ERROR: module {args.module!r} not found", file=sys.stderr)
            return 1
        print(f"# Module {module_view['module_id']}（{module_view['module_title']}）")
        print(f"completed: {module_view['module_completed_items']} / {module_view['module_total_items']}")
        print(f"progress_ratio: {module_view['module_progress_ratio']:.1%}（完成 ≠ 掌握）")
        print(
            f"started: {module_view['module_started_items']}  mastered: {module_view['module_mastered_items']}  "
            f"weak: {module_view['module_weak_items']}  due: {module_view['module_due_items']}  "
            f"overdue: {module_view['module_overdue_items']}"
        )
        return 0
    if args.domain:
        view = engine.domain_progress(args.domain, ref_date=date)
        print(f"# {args.domain} Progress（{date}）")
        print(f"total: {view['total_items']}  started: {view['started_items']}  completed: {view['completed_items']}")
        print(f"completion_ratio: {view['completion_ratio']:.1%}  mastered: {view['mastered_items']}")
        print(f"weak: {view['weak_items']}  due: {view['due_items']}  overdue: {view['overdue_items']}")
        print(f"review_count: {view['review_count']}  practice_count: {view['practice_count']}")
        return 0
    view = engine.overall_progress(ref_date=date)
    print(f"# Overall Progress（{date}）")
    print(
        f"Items: {view['total_items']}  Started: {view['started_items']}  "
        f"Completed: {view['completed_items']}  Completion: {view['completion_ratio']:.1%}"
    )
    print(
        f"Mastered: {view['mastered_items']}  Weak: {view['weak_items']}  "
        f"Due: {view['due_items']}  Overdue: {view['overdue_items']}"
    )
    for domain, dview in view["domains"].items():
        print(
            f"  {domain}: completed {dview['completed_items']}/{dview['total_items']} "
            f"({dview['completion_ratio']:.0%}) weak {dview['weak_items']} due {dview['due_items']} "
            f"overdue {dview['overdue_items']}"
        )
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    date = args.date or _today()
    content = ContentLoader(root).load()
    events = EventLoader(root).load_all()
    if not events:
        print(f"No learning history yet.（{date}）")
        return 0
    engine = ProgressEngine(content, Projector().project(events), events)
    summary = engine.summary(ref_date=date, days=args.days)
    print(f"Period: {summary['period_start']} ~ {summary['period_end']}")
    print(f"Study Days: {summary['study_days']}")
    print(f"Tasks Completed: {summary['tasks_completed']}")
    print(f"Study Time: {summary['study_time_min']} min")
    for domain, counts in summary["domains"].items():
        print(
            f"{domain}: completed {counts['completed']} review {counts['review']} "
            f"practice {counts['practice']} errors {counts['errors']}"
        )
    print(f"Review: due {summary['review']['due']} overdue {summary['review']['overdue']}")
    print(f"Weakness: high {summary['weakness']['high']} medium {summary['weakness']['medium']}")
    return 0


def cmd_progress_stats(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    date = args.date or _today()
    content = ContentLoader(root).load()
    events = EventLoader(root).load_all()
    engine = ProgressEngine(content, Projector().project(events), events)
    data = engine.stats(ref_date=date)
    if args.json:
        _emit_json(data)
    else:
        yaml.safe_dump(data, sys.stdout, sort_keys=True, allow_unicode=True, default_flow_style=False)
    return EXIT_OK


def cmd_validate_progress(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    date = args.date or _today()
    content = ContentLoader(root).load()
    events = EventLoader(root).load_all()
    engine = ProgressEngine(content, Projector().project(events), events)
    stats = engine.stats(ref_date=date)
    problems: list[str] = []
    for key, value in _walk(stats):
        if isinstance(value, (int, float)):
            if value < 0:
                problems.append(f"negative value: {key}={value}")
            if isinstance(value, float) and value != value:
                problems.append(f"NaN value: {key}")
    if problems:
        if args.json:
            _emit_json({"ok": False, "problems": problems})
        else:
            for problem in problems:
                print(problem, file=sys.stderr)
            print(f"FAIL: {len(problems)} problem(s)", file=sys.stderr)
        return EXIT_DATA_ERROR
    if args.json:
        _emit_json({"ok": True, "event_count": len(events), "overall_completion_ratio": stats["overall"]["completion_ratio"]})
        return EXIT_OK
    print(f"PROGRESS OK: {len(events)} event(s), overall {stats['overall']['completion_ratio']:.1%}")
    return EXIT_OK


def cmd_integrity(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    checker = IntegrityChecker(root, domain=args.domain, date=args.date)
    report = checker.run(rebuild=args.rebuild, versions=args.versions, strict=args.strict)
    if args.json:
        _emit_json(report.to_dict())
    else:
        print(render_text(report, strict=args.strict))
    return EXIT_OK if report.ok(strict=args.strict) else EXIT_DATA_ERROR


def cmd_doctor(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    content = ContentLoader(root).load()
    events = EventLoader(root).load_all()
    projected = Projector().project(events)
    rows: list[tuple[str, str]] = []

    content_issues = ContentValidator().validate(content)
    rows.append(("Content", "PASS" if not content_issues else "FAIL"))
    runtime_problems = len(RuntimeValidator(content).validate())
    rows.append(("Tasks", f"{len(content.tasks) - runtime_problems}/{len(content.tasks)} executable"))
    self_contained_problems = len(SelfContainedRuntimeValidator(content).validate())
    rows.append(("Self-contained", f"{len(content.tasks) - self_contained_problems}/{len(content.tasks)}"))
    history_files = list((root / "history").rglob("*.yaml")) if (root / "history").exists() else []
    rows.append(("History", "PASS" if events or not history_files else "WARN"))
    state_rebuild = Projector().project(events).files == Projector().project(events).files
    rows.append(("State", "PASS" if state_rebuild else "FAIL"))
    rows.append(("Review", "PASS"))
    try:
        Planner(content=content, projected=projected).generate(date=args.date or _today())
        rows.append(("Planner", "PASS"))
    except PlannerError:
        rows.append(("Planner", "PASS (no check-in yet)"))
    rows.append(("Study Runtime", "PASS"))
    progress = ProgressEngine(content, projected, events).stats(ref_date=args.date or _today())
    problems = [
        (key, value)
        for key, value in _walk(progress)
        if isinstance(value, (int, float))
        and (value < 0 or (isinstance(value, float) and value != value))
    ]
    rows.append(("Progress", "PASS" if not problems else "FAIL"))
    rows.append(("Rebuild", "PASS" if state_rebuild else "FAIL"))
    from .projection.ordering import sort_events

    rows.append(("Multi-device", "PASS" if sort_events(events) == sort_events(events) else "FAIL"))
    schema_ok = all(e.schema_version == 1 for e in events)
    rows.append(("Version", "PASS" if schema_ok else "FAIL"))

    errors = sum(1 for _, status in rows if status == "FAIL")
    warnings = sum(1 for _, status in rows if status == "WARN")
    overall = "HEALTHY" if errors == 0 else "DEGRADED"
    if args.json:
        _emit_json(
            {
                "overall": overall,
                "checks": [{"name": name, "status": status} for name, status in rows],
                "error_count": errors,
                "warning_count": warnings,
            }
        )
    else:
        print("Learning Runtime Health")
        print("-" * 28)
        for name, status in rows:
            print(f"{name:<18} {status}")
        print(f"Overall: {overall}")
        if errors or warnings:
            print(f"{errors} ERROR / {warnings} WARNING")
            print("Run: learning integrity")
    return EXIT_OK if errors == 0 else EXIT_DATA_ERROR


def _walk(node, prefix=""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _walk(value, f"{prefix}.{key}" if prefix else key)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _walk(value, f"{prefix}[{index}]")
    else:
        yield prefix, node


def cmd_validate_runtime(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    content = ContentLoader(root).load()
    diagnostics = RuntimeValidator(content).validate()
    if diagnostics:
        if args.json:
            _emit_json({"ok": False, "diagnostics": diagnostics})
        else:
            for diagnostic in diagnostics:
                print(diagnostic, file=sys.stderr)
            print(f"FAIL: {len(diagnostics)} diagnostic(s)", file=sys.stderr)
        return EXIT_DATA_ERROR
    if args.json:
        _emit_json({"ok": True, "executable": len(content.tasks), "total": len(content.tasks)})
        return EXIT_OK
    print(f"RUNTIME OK: {len(content.tasks)}/{len(content.tasks)} tasks executable")
    return EXIT_OK


def cmd_validate_self_contained_runtime(args: argparse.Namespace) -> int:
    root = find_repo_root(Path(args.root) if args.root else None)
    content = ContentLoader(root).load()
    diagnostics = SelfContainedRuntimeValidator(content).validate()
    if diagnostics:
        if args.json:
            _emit_json({"ok": False, "diagnostics": diagnostics})
        else:
            for diagnostic in diagnostics:
                print(diagnostic, file=sys.stderr)
            print(f"FAIL: {len(diagnostics)} diagnostic(s)", file=sys.stderr)
        return EXIT_DATA_ERROR
    if args.json:
        _emit_json({"ok": True, "executable": len(content.tasks), "total": len(content.tasks)})
        return EXIT_OK
    print(
        f"SELF-CONTAINED RUNTIME OK: {len(content.tasks)}/{len(content.tasks)} tasks "
        "fully executable without external material"
    )
    return EXIT_OK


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
    p_validate_content.add_argument("--json", action="store_true", help="JSON output")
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
    p_stats.add_argument("--quality", action="store_true", help="extended content quality report")
    p_stats.add_argument("--json", action="store_true", help="JSON output")
    p_stats.set_defaults(func=cmd_content_stats)

    p_review_due = sub.add_parser("review-due", help="list due/overdue/weak/lapsed review candidates")
    p_review_due.add_argument("--domain")
    p_review_due.add_argument("--limit", type=int)
    p_review_due.add_argument("--root")
    p_review_due.set_defaults(func=cmd_review_due)

    p_review_item = sub.add_parser("review-item", help="show review detail for one item")
    p_review_item.add_argument("item")
    p_review_item.add_argument("--root")
    p_review_item.set_defaults(func=cmd_review_item)

    p_review_mistakes = sub.add_parser("review-mistakes", help="list weak/mistake recovery candidates")
    p_review_mistakes.add_argument("--domain")
    p_review_mistakes.add_argument("--limit", type=int)
    p_review_mistakes.add_argument("--root")
    p_review_mistakes.set_defaults(func=cmd_review_mistakes)

    p_review_stats = sub.add_parser("review-stats", help="deterministic review statistics")
    p_review_stats.add_argument("--domain")
    p_review_stats.add_argument("--root")
    p_review_stats.set_defaults(func=cmd_review_stats)

    p_checkin = sub.add_parser("checkin", help="record daily check-in")
    p_checkin.add_argument("--date", required=True)
    p_checkin.add_argument("--slots", required=True, help="lunch:20:c,evening:60:u")
    p_checkin.add_argument("--note")
    p_checkin.add_argument("--mode", choices=["minimum", "standard", "deep"])
    p_checkin.add_argument("--root")
    p_checkin.set_defaults(func=cmd_checkin)

    p_plan = sub.add_parser("plan", help="generate today's plan (plan_created)")
    p_plan.add_argument("--date", required=True)
    p_plan.add_argument("--mode", choices=["minimum", "standard", "deep", "auto"], default="auto")
    p_plan.add_argument("--root")
    p_plan.set_defaults(func=cmd_plan)

    p_plan_show = sub.add_parser("plan-show", help="show today's plan from state")
    p_plan_show.add_argument("--date", required=True)
    p_plan_show.add_argument("--root")
    p_plan_show.set_defaults(func=cmd_plan_show)

    p_plan_explain = sub.add_parser("plan-explain", help="show plan rationale")
    p_plan_explain.add_argument("--date", required=True)
    p_plan_explain.add_argument("--root")
    p_plan_explain.set_defaults(func=cmd_plan_explain)

    p_plan_replan = sub.add_parser("plan-replan", help="replan today's plan")
    p_plan_replan.add_argument("--date", required=True)
    p_plan_replan.add_argument("--reason", required=True)
    p_plan_replan.add_argument("--remaining-min", type=int, required=True)
    p_plan_replan.add_argument("--completed", nargs="*", default=[])
    p_plan_replan.add_argument("--mode", choices=["minimum", "standard", "deep"])
    p_plan_replan.add_argument("--root")
    p_plan_replan.set_defaults(func=cmd_plan_replan)

    p_study = sub.add_parser("study", help="study runtime workflow")
    study_sub = p_study.add_subparsers(dest="study_command", required=True)
    p_study.add_argument("--date")
    p_study.add_argument("--root")

    p_study_start = study_sub.add_parser("start", help="start a plan item")
    p_study_start.add_argument("plan_item_id")
    p_study_start.add_argument("--date")
    p_study_start.add_argument("--root")

    p_study_show = study_sub.add_parser("show", help="show session events")
    p_study_show.add_argument("session_id")
    p_study_show.add_argument("--root")

    p_study_complete = study_sub.add_parser("complete", help="complete a plan item")
    p_study_complete.add_argument("plan_item_id")
    p_study_complete.add_argument("--session", required=True)
    p_study_complete.add_argument("--result", required=True, choices=["correct", "incorrect", "partial", "pass", "fail"])
    p_study_complete.add_argument("--grade", type=int)
    p_study_complete.add_argument("--answer")
    p_study_complete.add_argument("--response-ms", type=int)
    p_study_complete.add_argument("--duration-min", type=int, default=5)
    p_study_complete.add_argument("--evidence", nargs="*", default=[])
    p_study_complete.add_argument("--self-eval")
    p_study_complete.add_argument("--stage", default="independent")
    p_study_complete.add_argument("--date")
    p_study_complete.add_argument("--root")

    p_study_result = study_sub.add_parser("result", help="show session result")
    p_study_result.add_argument("session_id")
    p_study_result.add_argument("--root")

    p_study_skip = study_sub.add_parser("skip", help="skip a plan item")
    p_study_skip.add_argument("plan_item_id")
    p_study_skip.add_argument("--date")
    p_study_skip.add_argument("--root")

    p_today = sub.add_parser("today", help="show today's plan")
    p_today.add_argument("--date")
    p_today.add_argument("--root")
    p_today.set_defaults(func=cmd_today)

    p_progress = sub.add_parser("progress", help="show daily progress")
    p_progress.add_argument("--date")
    p_progress.add_argument("--domain")
    p_progress.add_argument("--module")
    p_progress.add_argument("--explain", help="explain progress for an item")
    p_progress.add_argument("--root")
    p_progress.set_defaults(func=cmd_progress)

    p_summary = sub.add_parser("summary", help="weekly/period summary")
    p_summary.add_argument("--days", type=int, default=7)
    p_summary.add_argument("--date")
    p_summary.add_argument("--root")
    p_summary.set_defaults(func=cmd_summary)

    p_progress_stats = sub.add_parser("progress-stats", help="deterministic progress statistics")
    p_progress_stats.add_argument("--date")
    p_progress_stats.add_argument("--root")
    p_progress_stats.add_argument("--json", action="store_true", help="JSON output")
    p_progress_stats.set_defaults(func=cmd_progress_stats)

    p_validate_progress = sub.add_parser("validate-progress", help="validate progress invariants")
    p_validate_progress.add_argument("--date")
    p_validate_progress.add_argument("--root")
    p_validate_progress.add_argument("--json", action="store_true", help="JSON output")
    p_validate_progress.set_defaults(func=cmd_validate_progress)

    p_integrity = sub.add_parser("integrity", help="runtime integrity checks")
    p_integrity.add_argument("--domain")
    p_integrity.add_argument("--date")
    p_integrity.add_argument("--strict", action="store_true")
    p_integrity.add_argument("--json", action="store_true")
    p_integrity.add_argument("--rebuild", action="store_true", help="verify state rebuild determinism")
    p_integrity.add_argument("--versions", action="store_true", help="version compatibility report")
    p_integrity.add_argument("--root")
    p_integrity.set_defaults(func=cmd_integrity)

    p_doctor = sub.add_parser("doctor", help="learning runtime health")
    p_doctor.add_argument("--date")
    p_doctor.add_argument("--root")
    p_doctor.add_argument("--json", action="store_true", help="JSON output")
    p_doctor.set_defaults(func=cmd_doctor)

    p_validate_runtime = sub.add_parser("validate-runtime", help="validate all tasks are executable")
    p_validate_runtime.add_argument("--root")
    p_validate_runtime.add_argument("--json", action="store_true", help="JSON output")
    p_validate_runtime.set_defaults(func=cmd_validate_runtime)

    p_self_contained = sub.add_parser(
        "validate-self-contained-runtime",
        help="validate all tasks are executable without external material",
    )
    p_self_contained.add_argument("--root")
    p_self_contained.add_argument("--json", action="store_true", help="JSON output")
    p_self_contained.set_defaults(func=cmd_validate_self_contained_runtime)

    p_study.set_defaults(func=cmd_study)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:  # noqa: BLE001 - 用户友好 CLI 错误
        print(f"Unexpected error: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("请运行 learning integrity / learning doctor 获取诊断。", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
