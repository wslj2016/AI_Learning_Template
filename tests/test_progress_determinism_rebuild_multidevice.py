from __future__ import annotations

import shutil

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.progress.engine import ProgressEngine
from learning.projection import Projector, StateWriter
from learning.store import EventStore


def _events(device, clock, ids):
    factory = EventFactory(device_id=device, clock=clock, id_generator=ids)
    return [
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": True, "grade": 4},
            item_id="00000000-0000-4000-8000-000000000101",
            result=Result.SUCCESS,
        ),
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "recall", "correct": False, "grade": 1},
            item_id="00000000-0000-4000-8000-000000000101",
            result=Result.FAILURE,
        ),
    ]


def _progress(repo_root, root, events=None):
    content = ContentLoader(repo_root).load()
    store = EventStore(root)
    for event in events or []:
        store.append(event)
    loaded = store.load_all()
    return ProgressEngine(content, Projector().project(loaded), loaded)


def test_progress_stats_deterministic(repo_root, factory, tmp_path):
    events = [
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": True, "grade": 4},
            item_id="00000000-0000-4000-8000-000000000101",
            result=Result.SUCCESS,
            timestamp="2026-08-29T10:00:00+00:00",
        )
    ]
    engine = _progress(repo_root, tmp_path, events)
    first = engine.stats(ref_date="2026-08-30")
    second = engine.stats(ref_date="2026-08-30")
    assert first == second


def test_progress_identical_after_rebuild(repo_root, factory, tmp_path):
    events = [
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": True, "grade": 4},
            item_id="00000000-0000-4000-8000-000000000101",
            result=Result.SUCCESS,
            timestamp="2026-08-29T10:00:00+00:00",
        ),
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "recall", "correct": False, "grade": 1},
            item_id="00000000-0000-4000-8000-000000000101",
            result=Result.FAILURE,
            timestamp="2026-08-30T10:00:00+00:00",
        ),
    ]
    store = EventStore(tmp_path)
    for event in events:
        store.append(event)
    loaded = store.load_all()
    before = ProgressEngine(
        ContentLoader(repo_root).load(), Projector().project(loaded), loaded
    ).stats(ref_date="2026-08-31")
    StateWriter(tmp_path / "state").write(Projector().project(loaded))
    shutil.rmtree(tmp_path / "state")
    loaded_after = store.load_all()
    after = ProgressEngine(
        ContentLoader(repo_root).load(), Projector().project(loaded_after), loaded_after
    ).stats(ref_date="2026-08-31")
    assert before == after


def test_progress_multidevice_merge(repo_root, tmp_path, clock, ids):
    from itertools import count

    counter = count()
    ids_a = lambda: f"aaaa0000-0000-4000-8000-{next(counter):012d}"
    ids_b = lambda: f"bbbb0000-0000-4000-8000-{next(counter):012d}"
    events_a = _events("work-pc", clock, ids_a)
    events_b = _events("home-pc", clock, ids_b)

    def merged(root, evs):
        store = EventStore(root)
        for event in evs:
            store.append(event)
        loaded = store.load_all()
        return ProgressEngine(
            ContentLoader(repo_root).load(), Projector().project(loaded), loaded
        ).stats(ref_date="2026-08-30")

    assert merged(tmp_path / "ab", events_a + events_b) == merged(tmp_path / "ba", events_b + events_a)
