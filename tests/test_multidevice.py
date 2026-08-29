from __future__ import annotations

from learning.events.model import EventType, Result, Subject
from learning.projection import Projector, StateWriter
from learning.store import EventStore


def _device_events(device_id, clock, ids):
    from learning.events.factory import EventFactory

    factory = EventFactory(device_id=device_id, clock=clock, id_generator=ids)
    return [
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": True, "grade": 4},
            item_id="00000000-0000-4000-8000-000000000101",
            result=Result.SUCCESS,
        ),
        factory.create(
            EventType.SKILL_PRACTICE_COMPLETED,
            Subject.LABVIEW,
            {
                "practice_item_id": "00000000-0000-4000-8000-000000000201",
                "skill_id": ["vi-basics"],
                "stage": "reproduce",
                "outcome": "pass",
            },
            item_id="00000000-0000-4000-8000-000000000201",
            result=Result.SUCCESS,
        ),
    ]


def _merged_state(root, events):
    store = EventStore(root)
    for event in events:
        store.append(event)
    projected = Projector().project(store.load_all())
    StateWriter(root / "state").write(projected)
    return {
        p.relative_to(root / "state").as_posix(): p.read_bytes()
        for p in sorted((root / "state").rglob("*.yaml"))
    }


def test_merge_independent_of_device_join_order(tmp_path, clock, ids):
    from itertools import count

    counter = count()
    ids_a = lambda: f"aaaa0000-0000-4000-8000-{next(counter):012d}"
    ids_b = lambda: f"bbbb0000-0000-4000-8000-{next(counter):012d}"

    events_a = _device_events("work-pc", clock, ids_a)
    events_b = _device_events("home-pc", clock, ids_b)

    root_ab = tmp_path / "ab"
    root_ba = tmp_path / "ba"
    state_ab = _merged_state(root_ab, events_a + events_b)
    state_ba = _merged_state(root_ba, events_b + events_a)

    assert state_ab == state_ba
    assert state_ab

    # Independent files per device: no file shared between devices.
    files_ab = sorted(p.name for p in (root_ab / "history").rglob("*.yaml"))
    assert any("work-pc" in name for name in files_ab)
    assert any("home-pc" in name for name in files_ab)
    assert len(files_ab) == 4
