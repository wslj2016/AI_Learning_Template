from __future__ import annotations

import pytest

from learning.content import ContentLoader
from learning.planner.engine import Planner
from learning.projection import Projector
from learning.store import EventStore
from learning.study.engine import StudyEngine
from learning.study.resolver import StudyError


CHECKIN = {
    "date": "2026-08-30",
    "slots": [{"period": "evening", "available_min": 60, "certain": True}],
}


def _planned_workspace(repo_root, tmp_path):
    import shutil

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
    projected = Projector().project(store.load_all())
    plan = Planner(content=content, projected=projected).generate(date="2026-08-30", mode="standard")
    payload = Planner(content=content, projected=projected).build_plan_created_event_data(plan)
    store.append(
        EventFactory("work-pc").create(
            EventType.PLAN_CREATED,
            Subject.GLOBAL,
            payload,
            item_id="aaaaaaaa-0000-4000-8000-0000000000aa",
            result=Result.SUCCESS,
        )
    )
    return tmp_path, content


from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject


def test_resolver_plan_item_to_full_context(repo_root, tmp_path):
    root, content = _planned_workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    projected = engine.projected()
    daily = projected.files["state/global/daily/2026-08-30.yaml"]
    plan_item = daily["plan"]["items"][0]

    context = engine.resolver.build_context(
        plan_item,
        engine.resolver.task(plan_item["task_id"]),
        engine.resolver.item(engine.resolver.task(plan_item["task_id"]), plan_item["slug"]),
        projected,
    )
    assert context["task_id"] == plan_item["task_id"]
    assert context["item_id"] == plan_item["item_id"]
    assert context["objective"]
    assert context["learning_content"]
    assert context["instructions"]
    assert "event_type" in context


def test_resolver_missing_plan_item_raises(repo_root, tmp_path):
    root, content = _planned_workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    with pytest.raises(StudyError):
        engine.resolver.plan_item(engine.projected(), "2026-08-30", "missing-plan-item")


def test_resolver_missing_task_raises(repo_root, tmp_path):
    root, content = _planned_workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    with pytest.raises(StudyError):
        engine.resolver.task("no-such-task")
