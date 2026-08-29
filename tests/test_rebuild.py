from __future__ import annotations

import shutil

from learning.events.model import EventType, Result, Subject
from learning.projection import Projector, StateWriter
from learning.store import EventStore


def _seed(factory, root):
    store = EventStore(root)
    store.append(
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": True, "grade": 4},
            item_id="00000000-0000-4000-8000-000000000101",
            result=Result.SUCCESS,
        )
    )
    store.append(
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": False, "grade": 1},
            item_id="00000000-0000-4000-8000-000000000101",
            result=Result.FAILURE,
        )
    )


def _snapshot(state_root):
    return {
        p.relative_to(state_root).as_posix(): p.read_bytes()
        for p in sorted(state_root.rglob("*.yaml"))
    }


def test_rebuild_from_history_is_identical(factory, root):
    _seed(factory, root)
    events = EventStore(root).load_all()
    state_root = root / "state"
    StateWriter(state_root).write(Projector().project(events))
    before = _snapshot(state_root)
    assert before

    shutil.rmtree(state_root)
    assert not state_root.exists()

    events = EventStore(root).load_all()
    StateWriter(state_root).write(Projector().project(events))
    after = _snapshot(state_root)
    assert before == after
