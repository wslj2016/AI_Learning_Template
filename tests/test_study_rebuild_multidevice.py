from __future__ import annotations

import shutil

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.planner.engine import Planner
from learning.projection import Projector, StateWriter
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


def _snapshot(state_root):
    return {
        p.relative_to(state_root).as_posix(): p.read_bytes()
        for p in sorted(state_root.rglob("*.yaml"))
    }


def test_study_state_rebuild_byte_identical(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    projected = engine.projected()
    plan_item = projected.files["state/global/daily/2026-08-30.yaml"]["plan"]["items"][0]
    engine.complete(
        "2026-08-30",
        plan_item["plan_item_id"],
        session_id="rebuild-session",
        result="incorrect",
        grade=1,
    )
    state_root = root / "state"
    StateWriter(state_root).write(Projector().project(EventStore(root).load_all()))
    before = _snapshot(state_root)
    shutil.rmtree(state_root)
    StateWriter(state_root).write(Projector().project(EventStore(root).load_all()))
    after = _snapshot(state_root)
    assert before == after


def test_study_multi_device_merge(repo_root, tmp_path):
    import uuid
    from datetime import datetime, timedelta, timezone
    from itertools import count

    def events(device):
        counter = count()
        prefix = "aaaa" if device.startswith("work") else "bbbb"
        ids = lambda: f"{prefix}0000-0000-4000-8000-{next(counter):012d}"
        factory = EventFactory(device_id=device, id_generator=ids)
        tz = timezone(timedelta(hours=8))
        return [
            factory.create(
                EventType.REVIEW_COMPLETED,
                Subject.JAPANESE,
                {"mode": "quiz", "correct": True, "grade": 4},
                item_id="00000000-0000-4000-8000-000000000101",
                result=Result.SUCCESS,
                timestamp="2026-08-29T10:00:00+08:00",
            ),
            factory.create(
                EventType.REVIEW_COMPLETED,
                Subject.JAPANESE,
                {"mode": "recall", "correct": False, "grade": 1},
                item_id="00000000-0000-4000-8000-000000000101",
                result=Result.FAILURE,
                timestamp="2026-08-30T10:00:00+08:00",
            ),
        ]

    events_a = events("work-pc")
    events_b = events("home-pc")

    def merged(root, evs):
        store = EventStore(root)
        for e in evs:
            store.append(e)
        return Projector().project(store.load_all()).files

    state_ab = merged(tmp_path / "ab", events_a + events_b)
    state_ba = merged(tmp_path / "ba", events_b + events_a)
    review_keys = [k for k in state_ab if "/reviews/" in k]
    assert review_keys
    for key in review_keys:
        assert state_ab[key] == state_ba[key]
