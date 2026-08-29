from __future__ import annotations

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.progress.engine import ProgressEngine
from learning.projection import Projector
from learning.store import EventStore


def _mapped(factory, day, correct=True, event_type=EventType.REVIEW_COMPLETED, minute=0):
    item = "00000000-0000-4000-8000-000000000101"
    payload = (
        {"mode": "quiz", "correct": correct, "grade": 4 if correct else 1}
        if event_type == EventType.REVIEW_COMPLETED
        else {
            "practice_item_id": item,
            "skill_id": ["vi-basics"],
            "stage": "independent",
            "outcome": "pass" if correct else "fail",
        }
    )
    subject = Subject.JAPANESE if event_type == EventType.REVIEW_COMPLETED else Subject.LABVIEW
    return factory.create(
        event_type,
        subject,
        payload,
        item_id=item,
        result=Result.SUCCESS if correct else Result.FAILURE,
        timestamp=f"2026-08-{day}T10:{minute:02d}:00+00:00",
    )


def _session(factory, day, minutes):
    return factory.create(
        EventType.STUDY_SESSION_COMPLETED,
        Subject.JAPANESE,
        {
            "session_id": f"00000000-0000-4000-8000-0000000000{day:02d}",
            "started_at": f"2026-08-{day}T10:00:00+00:00",
            "ended_at": f"2026-08-{day}T10:{minutes}:00+00:00",
            "duration_min": minutes,
            "subject": "japanese",
        },
        item_id=f"00000000-0000-4000-8000-0000000000{day:02d}",
        result=Result.SUCCESS,
        timestamp=f"2026-08-{day}T10:00:00+00:00",
    )


def _engine(repo_root, root, events):
    content = ContentLoader(repo_root).load()
    store = EventStore(root)
    for event in events:
        store.append(event)
    loaded = store.load_all()
    return ProgressEngine(content, Projector().project(loaded), loaded)


def test_activity_windows(repo_root, factory, tmp_path):
    events = [
        _mapped(factory, 28),
        _mapped(factory, 29),
        _mapped(factory, 30),
        _mapped(factory, 30, correct=False, minute=5),
        _session(factory, 28, 20),
        _session(factory, 30, 30),
    ]
    engine = _engine(repo_root, tmp_path, events)
    activity = engine.activity(ref_date="2026-08-30")
    assert activity["today"]["study_count"] == 2
    assert activity["today"]["duration_min"] == 30
    assert activity["last_7_days"]["study_count"] == 4
    assert activity["last_7_days"]["duration_min"] == 50
    assert activity["last_30_days"]["errors"] == 1


def test_streak_single_consecutive_and_gap(repo_root, factory, tmp_path):
    events = [
        _mapped(factory, 28),
        _mapped(factory, 29),
        _mapped(factory, 30),
    ]
    engine = _engine(repo_root, tmp_path, events)
    assert engine.streak(ref_date="2026-08-30")["current_streak"] == 3
    assert engine.streak(ref_date="2026-08-30")["longest_streak"] == 3

    events2 = events + [_mapped(factory, 25)]
    engine2 = _engine(repo_root, tmp_path / "b", events2)
    assert engine2.streak(ref_date="2026-08-30")["current_streak"] == 3
    assert engine2.streak(ref_date="2026-08-30")["longest_streak"] == 3

    events3 = [_mapped(factory, 25), _mapped(factory, 30)]
    engine3 = _engine(repo_root, tmp_path / "c", events3)
    assert engine3.streak(ref_date="2026-08-30")["current_streak"] == 1
    assert engine3.streak(ref_date="2026-08-30")["longest_streak"] == 1


def test_failed_only_and_plan_only_days_not_active(repo_root, factory, tmp_path):
    failed = _mapped(factory, 29, correct=False)
    plan = factory.create(
        EventType.PLAN_CREATED,
        Subject.GLOBAL,
        {
            "date": "2026-08-29",
            "mode": "standard",
            "available_time_min": 30,
            "items": [{"plan_item_id": "p1", "seq": 1, "kind": "new", "subject": "japanese", "item_id": "00000000-0000-4000-8000-000000000101", "estimated_min": 5}],
        },
        item_id="aaaaaaaa-0000-4000-8000-0000000000aa",
        result=Result.SUCCESS,
        timestamp="2026-08-29T10:00:00+00:00",
    )
    engine = _engine(repo_root, tmp_path, [failed, plan])
    assert engine.streak(ref_date="2026-08-30")["current_streak"] == 0
    assert engine.streak(ref_date="2026-08-30")["active_days"] == 0


def test_same_day_multiple_events_count_once(repo_root, factory, tmp_path):
    events = [
        _mapped(factory, 29),
        _mapped(factory, 29, correct=False, minute=5),
        _mapped(factory, 30),
    ]
    engine = _engine(repo_root, tmp_path, events)
    assert engine.streak(ref_date="2026-08-30")["current_streak"] == 2
    assert engine.streak(ref_date="2026-08-30")["active_days"] == 2
