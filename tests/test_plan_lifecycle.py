from __future__ import annotations

import shutil

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.planner.engine import Planner
from learning.projection import Projector
from learning.store import EventStore
from learning.study.engine import StudyEngine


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


def test_plan_lifecycle_states(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    daily = engine.projected().files["state/global/daily/2026-08-30.yaml"]
    plan_items = daily["plan"]["items"]
    assert daily["executed_plan_item_ids"] == []  # planned ≠ started/completed

    first, second = plan_items[0], plan_items[1]
    engine.complete("2026-08-30", first["plan_item_id"], session_id="lc-1", result="correct", timestamp="2026-08-30T10:00:00+00:00")
    engine.skip("2026-08-30", second["plan_item_id"])
    daily2 = engine.projected().files["state/global/daily/2026-08-30.yaml"]
    assert first["plan_item_id"] in daily2["executed_plan_item_ids"]
    assert second["plan_item_id"] not in daily2["executed_plan_item_ids"]  # skipped ≠ completed
    assert second["plan_item_id"] in daily2["missed_plan_item_ids"]        # missed → backlog 候选

    day2_candidates = Planner(content=content, projected=engine.projected()).collect_candidates("2026-08-31")
    assert not any(c.item_id == first["item_id"] and c.source == "new" for c in day2_candidates)
    assert any(c.item_id == second["item_id"] and "backlog" in c.reason for c in day2_candidates)


def test_replan_keeps_old_plan_immutable(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    daily = engine.projected().files["state/global/daily/2026-08-30.yaml"]
    plan_id = daily["plan"]["plan_id"]
    version_before = daily["plan"]["version_event_id"]
    planner = Planner(content=content, projected=engine.projected())
    payload = planner.replan(
        date="2026-08-30",
        replanned_from_event_id=version_before,
        reason="interrupted",
        remaining_time_min=20,
        completed_plan_item_ids=[],
    )
    EventStore(root).append(
        EventFactory("work-pc").create(
            EventType.PLAN_REPLANNED,
            Subject.GLOBAL,
            payload,
            item_id=plan_id,
            result=Result.SUCCESS,
            timestamp="2026-08-30T12:00:00+00:00",
        )
    )
    daily2 = engine.projected().files["state/global/daily/2026-08-30.yaml"]
    assert daily2["plan"]["version_event_id"] != version_before  # 新计划引用旧计划
    assert daily2["replans"][0]["replanned_from_event_id"] == version_before
    assert len(EventStore(root).load_all()) == 3  # checkin + plan_created + plan_replanned（旧事件未变）
