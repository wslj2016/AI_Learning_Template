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


def test_study_result_reads_history_and_state(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    projected = engine.projected()
    plan_item = projected.files["state/global/daily/2026-08-30.yaml"]["plan"]["items"][0]
    engine.complete(
        "2026-08-30",
        plan_item["plan_item_id"],
        session_id="session-r1",
        result="incorrect",
        grade=1,
    )
    result = engine.result("session-r1")
    assert result.domain in ("japanese", "labview")
    assert result.review or result.mastery
    assert result.daily


def test_daily_progress_counts(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    projected = engine.projected()
    plan_items = projected.files["state/global/daily/2026-08-30.yaml"]["plan"]["items"]
    first = plan_items[0]
    second = plan_items[1]
    engine.complete("2026-08-30", first["plan_item_id"], session_id="s1", result="correct")
    engine.complete("2026-08-30", second["plan_item_id"], session_id="s2", result="incorrect")
    progress = engine.progress("2026-08-30")
    assert progress["planned"] == len(plan_items)
    assert progress["completed"] == 2
    assert progress["remaining"] == len(plan_items) - 2
    assert progress["by_domain"]


def test_skip_does_not_create_facts(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    projected = engine.projected()
    plan_item = projected.files["state/global/daily/2026-08-30.yaml"]["plan"]["items"][0]
    data = engine.skip("2026-08-30", plan_item["plan_item_id"])
    assert data["status"] == "skipped"
    events = [e for e in EventStore(root).load_all() if e.payload.get("session_id")]
    assert events == []
