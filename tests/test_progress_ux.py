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
    store.append(
        EventFactory("work-pc").create(
            EventType.PLAN_CREATED,
            Subject.GLOBAL,
            Planner(content=content, projected=projected).build_plan_created_event_data(plan),
            item_id="aaaaaaaa-0000-4000-8000-0000000000aa",
            result=Result.SUCCESS,
        )
    )
    return tmp_path, content


def test_progress_user_readable_fields(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    projected = engine.projected()
    first = projected.files["state/global/daily/2026-08-30.yaml"]["plan"]["items"][0]
    engine.complete("2026-08-30", first["plan_item_id"], session_id="px-1", result="incorrect", grade=1)
    engine.complete("2026-08-30", first["plan_item_id"], session_id="px-2", result="incorrect", grade=1)
    progress = engine.progress("2026-08-30")
    for field in ("planned", "completed", "skipped", "remaining", "duration_min", "items", "weakness_count", "due_review_count", "practice_count", "by_domain"):
        assert field in progress, field
    assert first["slug"] in progress["items"]
    assert progress["weakness_count"] >= 1
    assert progress["due_review_count"] >= 1
