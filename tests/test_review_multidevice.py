from __future__ import annotations

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.projection import Projector
from learning.store import EventStore


def _events(device_id, clock, ids):
    factory = EventFactory(device_id=device_id, clock=clock, id_generator=ids)
    item_a = "00000000-0000-4000-8000-000000000101"
    item_b = "00000000-0000-4000-8000-000000000201"
    return [
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": True, "grade": 4},
            item_id=item_a,
            result=Result.SUCCESS,
        ),
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "recall", "correct": False, "grade": 1},
            item_id=item_a,
            result=Result.FAILURE,
        ),
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.LABVIEW,
            {"mode": "quiz", "correct": True, "grade": 5},
            item_id=item_b,
            result=Result.SUCCESS,
        ),
    ]


def _merged_reviews(root, events):
    store = EventStore(root)
    for event in events:
        store.append(event)
    return Projector().project(store.load_all()).files


def test_review_state_independent_of_merge_order(tmp_path, clock, ids):
    from itertools import count

    counter = count()
    ids_a = lambda: f"aaaa0000-0000-4000-8000-{next(counter):012d}"
    ids_b = lambda: f"bbbb0000-0000-4000-8000-{next(counter):012d}"
    events_a = _events("work-pc", clock, ids_a)
    events_b = _events("home-pc", clock, ids_b)

    state_ab = _merged_reviews(tmp_path / "ab", events_a + events_b)
    state_ba = _merged_reviews(tmp_path / "ba", events_b + events_a)
    review_keys = [k for k in state_ab if "/reviews/" in k]
    assert review_keys
    for key in review_keys:
        assert state_ab[key] == state_ba[key]
