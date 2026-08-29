"""Integrity rules: deterministic checks over events / state / plans / study."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from ..content.model import ContentIndex
from ..events.model import Event, EventType
from ..projection.projector import ProjectedState


def _utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def check_event_integrity(events: list[Event]) -> list[dict]:
    """Event uniqueness, ordering parseability, reference event existence."""
    issues: list[dict] = []
    seen: dict[str, str] = {}
    for event in events:
        if event.event_id in seen:
            issues.append(
                {
                    "severity": "fatal",
                    "category": "event",
                    "entity_type": "event",
                    "entity_id": event.event_id,
                    "message": f"duplicate event_id across {seen[event.event_id]}",
                    "recoverable": False,
                }
            )
        seen[event.event_id] = event.event_type.value
        try:
            _utc(event.timestamp)
        except (ValueError, TypeError):
            issues.append(
                {
                    "severity": "error",
                    "category": "event",
                    "entity_type": "event",
                    "entity_id": event.event_id,
                    "message": f"invalid timestamp {event.timestamp!r}",
                }
            )
        if event.event_type == EventType.PLAN_REPLANNED:
            ref = event.payload.get("replanned_from_event_id")
            if ref and ref not in seen:
                issues.append(
                    {
                        "severity": "warning",
                        "category": "reference",
                        "entity_type": "event",
                        "entity_id": event.event_id,
                        "message": f"plan_replanned references unknown event {ref}",
                    }
                )
    return issues


def check_state_integrity(
    projected: ProjectedState, content: ContentIndex
) -> list[dict]:
    issues: list[dict] = []
    item_ids = {item.item_id for item in content.items.values()}
    for key, value in projected.files.items():
        if not isinstance(value, dict):
            continue
        if "/reviews/" in key or "/mastery/" in key or "/weakness/" in key:
            entity_id = value.get("item_id")
            if entity_id and entity_id not in item_ids:
                issues.append(
                    {
                        "severity": "warning",
                        "category": "reference",
                        "entity_type": "state",
                        "entity_id": entity_id,
                        "message": f"state file {key} references unknown item {entity_id}",
                    }
                )
        if "/reviews/" in key and value.get("last_review_event_id"):
            issues.append(
                {
                    "severity": "info",
                    "category": "state",
                    "entity_type": "state",
                    "entity_id": value.get("item_id", key),
                    "message": "review state traceable via last_review_event_id",
                }
            )
    return issues


def check_plan_integrity(projected: ProjectedState, content: ContentIndex) -> list[dict]:
    issues: list[dict] = []
    task_ids = {t.task_id for t in content.tasks}
    item_ids = {item.item_id for item in content.items.values()}
    for key, daily in projected.files.items():
        if not key.startswith("state/global/daily/") or not key.endswith(".yaml"):
            continue
        plan = daily.get("plan") or {}
        items = plan.get("items", [])
        seen_plan_ids: set[str] = set()
        for index, item in enumerate(items, start=1):
            plan_item_id = item.get("plan_item_id")
            if plan_item_id in seen_plan_ids:
                issues.append(
                    {
                        "severity": "error",
                        "category": "plan",
                        "entity_type": "plan_item",
                        "entity_id": plan_item_id,
                        "message": f"duplicate plan_item_id in {key}",
                    }
                )
            seen_plan_ids.add(plan_item_id)
            if item.get("seq") != index:
                issues.append(
                    {
                        "severity": "warning",
                        "category": "plan",
                        "entity_type": "plan_item",
                        "entity_id": plan_item_id or "-",
                        "message": f"seq not consecutive in {key}: expected {index}, got {item.get('seq')}",
                    }
                )
            task_id = item.get("task_id")
            if task_id and task_id not in task_ids:
                issues.append(
                    {
                        "severity": "error",
                        "category": "plan",
                        "entity_type": "plan_item",
                        "entity_id": plan_item_id or "-",
                        "message": f"plan item references unknown task {task_id}",
                    }
                )
            item_id = item.get("item_id")
            if item_id and item_id not in item_ids:
                issues.append(
                    {
                        "severity": "error",
                        "category": "plan",
                        "entity_type": "plan_item",
                        "entity_id": plan_item_id or "-",
                        "message": f"plan item references unknown item {item_id}",
                    }
                )
            estimated = item.get("estimated_min")
            if not isinstance(estimated, int) or estimated <= 0:
                issues.append(
                    {
                        "severity": "warning",
                        "category": "plan",
                        "entity_type": "plan_item",
                        "entity_id": plan_item_id or "-",
                        "message": f"plan item estimated_min invalid: {estimated!r}",
                    }
                )
        executed = set(daily.get("executed_plan_item_ids", []))
        unknown_executed = executed - seen_plan_ids
        if unknown_executed:
            issues.append(
                {
                    "severity": "warning",
                    "category": "plan",
                    "entity_type": "plan",
                    "entity_id": key,
                    "message": f"executed plan_item_ids not in plan: {sorted(unknown_executed)}",
                }
            )
    return issues


def check_study_integrity(events: list[Event], projected: ProjectedState) -> list[dict]:
    issues: list[dict] = []
    session_events = {
        e.payload.get("session_id"): e
        for e in events
        if e.event_type == EventType.STUDY_SESSION_COMPLETED and e.payload.get("session_id")
    }
    mapped = [
        e
        for e in events
        if e.event_type
        in (EventType.REVIEW_COMPLETED, EventType.TEST_COMPLETED, EventType.SKILL_PRACTICE_COMPLETED)
    ]
    for event in mapped:
        session_id = event.payload.get("session_id")
        if session_id and session_id not in session_events:
            issues.append(
                {
                    "severity": "warning",
                    "category": "study",
                    "entity_type": "event",
                    "entity_id": event.event_id,
                    "message": f"completion event references session {session_id} without study_session_completed",
                }
            )
        plan_item_id = event.payload.get("plan_item_id")
        if plan_item_id and not _plan_item_exists(projected, plan_item_id):
            issues.append(
                {
                    "severity": "warning",
                    "category": "study",
                    "entity_type": "event",
                    "entity_id": event.event_id,
                    "message": f"completion event references unknown plan_item {plan_item_id}",
                }
            )
        if event.event_type == EventType.REVIEW_COMPLETED:
            correct = event.payload.get("correct")
            grade = event.payload.get("grade")
            if isinstance(correct, bool) and isinstance(grade, int) and correct != (grade >= 3):
                issues.append(
                    {
                        "severity": "warning",
                        "category": "study",
                        "entity_type": "event",
                        "entity_id": event.event_id,
                        "message": f"review result inconsistent: correct={correct} grade={grade}",
                    }
                )
    return issues


def _plan_item_exists(projected: ProjectedState, plan_item_id: str) -> bool:
    for daily in projected.files.values():
        if not isinstance(daily, dict):
            continue
        for item in (daily.get("plan") or {}).get("items", []):
            if item.get("plan_item_id") == plan_item_id:
                return True
    return False


def check_version_integrity(content: ContentIndex, events: list[Event], runtime_version: str) -> list[dict]:
    issues: list[dict] = []
    for event in events:
        if event.schema_version != 1:
            issues.append(
                {
                    "severity": "error",
                    "category": "version",
                    "entity_type": "event",
                    "entity_id": event.event_id,
                    "message": f"unsupported event schema_version {event.schema_version}",
                }
            )
    for item in content.items.values():
        if not isinstance(item.content_version, int) or item.content_version < 1:
            issues.append(
                {
                    "severity": "warning",
                    "category": "version",
                    "entity_type": "content",
                    "entity_id": item.slug,
                    "message": f"invalid content_version {item.content_version!r}",
                }
            )
    issues.append(
        {
            "severity": "info",
            "category": "version",
            "entity_type": "runtime",
            "entity_id": "runtime_version",
            "message": f"runtime version {runtime_version}; event schema v1; content versions present",
        }
    )
    return issues


def check_determinism(events: list[Event]) -> list[dict]:
    """Ordering stability: sorting twice must be identical."""
    from ..projection.ordering import sort_events

    first = sort_events(events)
    second = sort_events(events)
    if [e.event_id for e in first] != [e.event_id for e in second]:
        return [
            {
                "severity": "fatal",
                "category": "determinism",
                "entity_type": "history",
                "entity_id": "ordering",
                "message": "event ordering is not deterministic",
                "recoverable": False,
            }
        ]
    return [
        {
            "severity": "info",
            "category": "determinism",
            "entity_type": "history",
            "entity_id": "ordering",
            "message": f"deterministic ordering stable over {len(events)} event(s)",
        }
    ]
