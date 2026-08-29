from __future__ import annotations

import shutil

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.integrity.checker import IntegrityChecker
from learning.planner.engine import Planner
from learning.projection import Projector, StateWriter
from learning.store import EventStore


def _setup(repo_root, tmp_path):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    return tmp_path


def test_integrity_empty_state_ok(repo_root, tmp_path):
    root = _setup(repo_root, tmp_path)
    report = IntegrityChecker(root).run(rebuild=True, versions=True)
    assert report.ok() is True


def test_integrity_ok_after_study_loop(repo_root, tmp_path):
    root = _setup(repo_root, tmp_path)
    store = EventStore(root)
    factory = EventFactory("work-pc")
    store.append(
        factory.create(
            EventType.CHECKIN_RECORDED,
            Subject.GLOBAL,
            {"date": "2026-08-30", "slots": [{"period": "evening", "available_min": 60, "certain": True}]},
            result=Result.SUCCESS,
        )
    )
    content = ContentLoader(root).load()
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
    from learning.study.engine import StudyEngine

    engine = StudyEngine(root, content)
    plan_item = engine.projected().files["state/global/daily/2026-08-30.yaml"]["plan"]["items"][0]
    engine.complete(
        "2026-08-30", plan_item["plan_item_id"], session_id="int-1", result="correct",
        timestamp="2026-08-30T10:00:00+00:00",
    )
    report = IntegrityChecker(root).run(rebuild=True, versions=True)
    assert report.ok() is True
    assert report.checks["rebuild"] == "ok"


def test_rebuild_detects_state_mismatch(repo_root, tmp_path):
    root = _setup(repo_root, tmp_path)
    store = EventStore(root)
    factory = EventFactory("work-pc")
    store.append(
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": True, "grade": 4},
            item_id="00000000-0000-4000-8000-000000000101",
            result=Result.SUCCESS,
            timestamp="2026-08-30T10:00:00+00:00",
        )
    )
    StateWriter(root / "state").write(Projector().project(store.load_all()))
    # 破坏一个 state 文件
    target = next((root / "state").rglob("*.yaml"))
    target.write_text("corrupted: true\n", encoding="utf-8", newline="\n")
    report = IntegrityChecker(root).run(rebuild=True)
    assert report.checks["rebuild"] == "fatal"
    assert any(issue.severity == "fatal" for issue in report.issues)


def test_plan_integrity_detects_unknown_task(repo_root, tmp_path):
    root = _setup(repo_root, tmp_path)
    store = EventStore(root)
    factory = EventFactory("work-pc")
    content = ContentLoader(root).load()
    item = content.items_by_slug["vocab-kaizen"]
    store.append(
        factory.create(
            EventType.PLAN_CREATED,
            Subject.GLOBAL,
            {
                "date": "2026-08-30",
                "mode": "standard",
                "available_time_min": 30,
                "items": [
                    {
                        "plan_item_id": "plan-x",
                        "seq": 1,
                        "kind": "new",
                        "subject": "japanese",
                        "item_id": item.item_id,
                        "estimated_min": 5,
                        "task_id": "no-such-task",
                        "slug": item.slug,
                        "domain": "japanese",
                    }
                ],
            },
            item_id="aaaaaaaa-0000-4000-8000-0000000000aa",
            result=Result.SUCCESS,
        )
    )
    report = IntegrityChecker(root).run()
    assert report.checks["plan"] in ("error", "fatal")
    assert any("unknown task" in i.message for i in report.issues)


def test_study_integrity_detects_missing_session_event(repo_root, tmp_path):
    root = _setup(repo_root, tmp_path)
    store = EventStore(root)
    factory = EventFactory("work-pc")
    store.append(
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": True, "grade": 4, "session_id": "orphan-session"},
            item_id="00000000-0000-4000-8000-000000000101",
            result=Result.SUCCESS,
            timestamp="2026-08-30T10:00:00+00:00",
        )
    )
    report = IntegrityChecker(root).run()
    assert report.checks["study"] in ("ok", "warning", "error", "fatal")
    assert any("session" in i.message for i in report.issues)


def test_version_integrity(repo_root, tmp_path):
    root = _setup(repo_root, tmp_path)
    report = IntegrityChecker(root).run(versions=True)
    assert report.checks["version"] == "ok"
