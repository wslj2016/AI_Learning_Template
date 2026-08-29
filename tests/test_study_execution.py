from __future__ import annotations

import shutil

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.planner.engine import Planner
from learning.projection import Projector
from learning.store import EventStore
from learning.study.engine import StudyEngine

import uuid


def _workspace(repo_root, tmp_path):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    content = ContentLoader(tmp_path).load()
    store = EventStore(tmp_path)
    factory = EventFactory("work-pc")
    store.append(
        factory.create(
            EventType.CHECKIN_RECORDED,
            Subject.GLOBAL,
            {"date": "2026-08-30", "slots": [{"period": "evening", "available_min": 60, "certain": True}]},
            result=Result.SUCCESS,
        )
    )
    projected = Projector().project(store.load_all())
    plan = Planner(content=content, projected=projected).generate(date="2026-08-30", mode="standard")
    store.append(
        factory.create(
            EventType.PLAN_CREATED,
            Subject.GLOBAL,
            Planner(content=content, projected=projected).build_plan_created_event_data(plan),
            item_id="aaaaaaaa-0000-4000-8000-0000000000aa",
            result=Result.SUCCESS,
        )
    )
    return tmp_path, content


def _checkin_workspace(repo_root, tmp_path):
    """content + checkin only (no plan); used with _manual_plan."""
    shutil.copytree(repo_root / "content", tmp_path / "content")
    content = ContentLoader(tmp_path).load()
    store = EventStore(tmp_path)
    store.append(
        EventFactory("work-pc").create(
            EventType.CHECKIN_RECORDED,
            Subject.GLOBAL,
            {"date": "2026-08-30", "slots": [{"period": "evening", "available_min": 60, "certain": True}]},
            result=Result.SUCCESS,
        )
    )
    return tmp_path, content


def _first_plan_item(root, date="2026-08-30"):
    projected = Projector().project(EventStore(root).load_all())
    return projected.files[f"state/global/daily/{date}.yaml"]["plan"]["items"][0]


def _manual_plan(root, content, slug, task_id, plan_id="cccccccc-0000-4000-8000-0000000000cc"):
    """Append a plan_created event with a single hand-built plan item (test fixture)."""
    item = content.items_by_slug[slug]
    plan_item = {
        "plan_item_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"plan-item:{slug}")),
        "seq": 1,
        "kind": "practice" if item.item_type in ("practice", "exercise", "project_task", "vi") else ("review" if item.item_type in ("vocabulary", "kanji", "concept", "pattern") else "new"),
        "subject": item.domain,
        "item_id": item.item_id,
        "estimated_min": 15,
        "task_id": task_id,
        "slug": item.slug,
        "domain": item.domain,
        "action": "practice",
        "reason": ["test_fixture"],
        "priority": 100,
    }
    store = EventStore(root)
    store.append(
        EventFactory("work-pc").create(
            EventType.PLAN_CREATED,
            Subject.GLOBAL,
            {
                "date": "2026-08-30",
                "mode": "standard",
                "available_time_min": 30,
                "items": [plan_item],
                "rationale": {"strategy": ["test fixture"], "constraints": {"mode": "standard"}},
            },
            item_id=plan_id,
            result=Result.SUCCESS,
        )
    )
    return plan_item


def test_study_complete_records_events_and_state(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    plan_item = _first_plan_item(root)
    result = engine.complete(
        "2026-08-30",
        plan_item["plan_item_id"],
        session_id="session-1",
        result="incorrect",
        grade=1,
    )
    assert result.result_label == "incorrect/fail"
    assert result.review.get("state") == "lapsed"
    assert result.weakness.get("error_count", 0) >= 1

    events = EventStore(root).load_all()
    event_types = {e.event_type.value for e in events}
    assert "study_session_completed" in event_types
    session_events = [e for e in events if e.payload.get("session_id")]
    assert len(session_events) == 2  # mapped event + session event


def test_planned_not_completed(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    projected_before = Projector().project(EventStore(root).load_all())
    progress_before = projected_before.files.get("state/global/progress/2026-08-30.yaml") or {}
    assert progress_before.get("sessions", 0) == 0
    daily_before = projected_before.files["state/global/daily/2026-08-30.yaml"]
    assert daily_before["executed_plan_item_ids"] == []

    engine = StudyEngine(root, content)
    plan_item = _first_plan_item(root)
    engine.complete(
        "2026-08-30",
        plan_item["plan_item_id"],
        session_id="session-1",
        result="correct",
        grade=4,
    )
    projected_after = Projector().project(EventStore(root).load_all())
    daily_after = projected_after.files["state/global/daily/2026-08-30.yaml"]
    assert plan_item["plan_item_id"] in daily_after["executed_plan_item_ids"]
    session_counts = [
        value.get("sessions", 0)
        for key, value in projected_after.files.items()
        if key.startswith("state/global/progress/") and isinstance(value, dict)
    ]
    assert sum(session_counts) >= 1


def test_skill_practice_maps_to_skill_event(repo_root, tmp_path):
    root, content = _checkin_workspace(repo_root, tmp_path)
    plan_item = _manual_plan(root, content, "practice-simple-vi", "t-lv-practice-vi")
    engine = StudyEngine(root, content)
    result = engine.complete(
        "2026-08-30",
        plan_item["plan_item_id"],
        session_id="session-skill-1",
        result="pass",
        duration_min=15,
    )
    assert result.event_type == "skill_practice_completed"
    assert result.mastery.get("correct", 0) >= 1
