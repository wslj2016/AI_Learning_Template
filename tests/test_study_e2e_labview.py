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


def _setup(repo_root, tmp_path):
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
    return tmp_path, content


def _manual_plan(root, content, slug, task_id):
    item = content.items_by_slug[slug]
    plan_item = {
        "plan_item_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"plan-item:{slug}")),
        "seq": 1,
        "kind": "practice",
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
            item_id="dddddddd-0000-4000-8000-0000000000dd",
            result=Result.SUCCESS,
        )
    )
    return plan_item


def test_labview_skill_fail_then_retry_pass(repo_root, tmp_path):
    root, content = _setup(repo_root, tmp_path)
    plan_item = _manual_plan(root, content, "practice-simple-vi", "t-lv-practice-vi")
    engine = StudyEngine(root, content)

    failed = engine.complete(
        "2026-08-30",
        plan_item["plan_item_id"],
        session_id="lv-fail-1",
        result="fail",
        duration_min=15,
    )
    assert failed.event_type == "skill_practice_completed"
    projected1 = Projector().project(EventStore(root).load_all())
    skill1 = projected1.files["state/labview/skills/vi-basics.yaml"]
    assert skill1["fail_count"] >= 1

    passed = engine.complete(
        "2026-08-30",
        plan_item["plan_item_id"],
        session_id="lv-pass-1",
        result="pass",
        duration_min=20,
    )
    projected2 = Projector().project(EventStore(root).load_all())
    skill2 = projected2.files["state/labview/skills/vi-basics.yaml"]
    assert skill2["pass_count"] >= 1
    assert skill2["attempts"] >= 2
    assert passed.mastery.get("correct", 0) >= 1


def test_labview_concept_review_updates_state(repo_root, tmp_path):
    root, content = _setup(repo_root, tmp_path)
    plan_item = _manual_plan(root, content, "concept-vi", "t-lv-concept-selfcheck")
    engine = StudyEngine(root, content)
    result = engine.complete(
        "2026-08-30",
        plan_item["plan_item_id"],
        session_id="lv-concept-1",
        result="correct",
    )
    assert result.event_type == "review_completed"
    assert result.review.get("state") in ("learning", "review")
