from __future__ import annotations

import shutil

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.integrity.checker import IntegrityChecker
from learning.planner.engine import Planner
from learning.projection import Projector
from learning.store import EventStore
from learning.study.engine import StudyEngine, StudyError

import pytest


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


def test_interrupted_study_start_harmless(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    plan_item = engine.projected().files["state/global/daily/2026-08-30.yaml"]["plan"]["items"][0]
    before = len(EventStore(root).load_all())
    engine.start("2026-08-30", plan_item["plan_item_id"])  # start 后进程终止
    assert len(EventStore(root).load_all()) == before
    assert IntegrityChecker(root).run(rebuild=True).ok()


def test_completion_survives_restart(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    plan_item = engine.projected().files["state/global/daily/2026-08-30.yaml"]["plan"]["items"][0]
    engine.complete(
        "2026-08-30", plan_item["plan_item_id"], session_id="crash-1", result="correct",
        timestamp="2026-08-30T10:00:00+00:00",
    )
    # 重启（新引擎实例，重新从磁盘加载）
    restarted = StudyEngine(root, content)
    result = restarted.result("crash-1")
    assert result.result_label == "correct/pass"
    assert IntegrityChecker(root).run(rebuild=True).ok()
    events = EventStore(root).load_all()
    completed_events = [
        e for e in events
        if e.payload.get("session_id")
        and e.event_type in (EventType.REVIEW_COMPLETED, EventType.TEST_COMPLETED, EventType.SKILL_PRACTICE_COMPLETED)
    ]
    assert len(completed_events) == 1


def test_duplicate_completion_rejected(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    plan_item = engine.projected().files["state/global/daily/2026-08-30.yaml"]["plan"]["items"][0]
    engine.complete(
        "2026-08-30", plan_item["plan_item_id"], session_id="dup-1", result="correct",
        timestamp="2026-08-30T10:00:00+00:00",
    )
    with pytest.raises(StudyError, match="already completed"):
        engine.complete(
            "2026-08-30", plan_item["plan_item_id"], session_id="dup-1", result="correct",
            timestamp="2026-08-30T10:05:00+00:00",
        )
    events = EventStore(root).load_all()
    completed_events = [
        e for e in events
        if e.payload.get("session_id")
        and e.event_type in (EventType.REVIEW_COMPLETED, EventType.TEST_COMPLETED, EventType.SKILL_PRACTICE_COMPLETED)
    ]
    assert len(completed_events) == 1
