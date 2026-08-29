from __future__ import annotations

import shutil

from learning.events.model import EventType, Result, Subject
from learning.projection import Projector, StateWriter
from learning.store import EventStore


def _seed(factory, root):
    store = EventStore(root)
    item = "00000000-0000-4000-8000-000000000101"
    for i, (correct, grade, day) in enumerate(
        [(True, 4, 1), (True, 4, 2), (False, 1, 5), (True, 4, 6)]
    ):
        store.append(
            factory.create(
                EventType.REVIEW_COMPLETED,
                Subject.JAPANESE,
                {"mode": "quiz", "correct": correct, "grade": grade},
                item_id=item,
                result=Result.SUCCESS if correct else Result.FAILURE,
                timestamp=f"2026-08-0{day}T10:00:00+08:00",
            )
        )


def _snapshot(state_root):
    return {
        p.relative_to(state_root).as_posix(): p.read_bytes()
        for p in sorted(state_root.rglob("*.yaml"))
    }


def test_review_state_rebuild_byte_identical(factory, root):
    _seed(factory, root)
    state_root = root / "state"
    StateWriter(state_root).write(Projector().project(EventStore(root).load_all()))
    before = _snapshot(state_root)
    assert any("reviews" in key for key in before)

    shutil.rmtree(state_root)
    StateWriter(state_root).write(Projector().project(EventStore(root).load_all()))
    after = _snapshot(state_root)
    assert before == after
