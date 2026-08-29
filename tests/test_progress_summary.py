from __future__ import annotations

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.progress.engine import ProgressEngine
from learning.projection import Projector
from learning.store import EventStore


def _review(factory, day, correct, subject=Subject.JAPANESE):
    return factory.create(
        EventType.REVIEW_COMPLETED,
        subject,
        {"mode": "quiz", "correct": correct, "grade": 4 if correct else 1},
        item_id="00000000-0000-4000-8000-000000000101",
        result=Result.SUCCESS if correct else Result.FAILURE,
        timestamp=f"2026-08-{day}T10:00:00+00:00",
    )


def _practice(factory, day, outcome="pass"):
    return factory.create(
        EventType.SKILL_PRACTICE_COMPLETED,
        Subject.LABVIEW,
        {
            "practice_item_id": "00000000-0000-4000-8000-000000000201",
            "skill_id": ["vi-basics"],
            "stage": "independent",
            "outcome": outcome,
        },
        item_id="00000000-0000-4000-8000-000000000201",
        result=Result.SUCCESS if outcome == "pass" else Result.FAILURE,
        timestamp=f"2026-08-{day}T10:00:00+00:00",
    )


def _engine(repo_root, root, events):
    content = ContentLoader(repo_root).load()
    store = EventStore(root)
    for event in events:
        store.append(event)
    loaded = store.load_all()
    return ProgressEngine(content, Projector().project(loaded), loaded)


def test_summary_mixed_domains(repo_root, factory, tmp_path):
    events = [
        _review(factory, 25, True),
        _review(factory, 26, False),
        _review(factory, 27, True),
        _practice(factory, 28, "pass"),
        _practice(factory, 29, "fail"),
    ]
    engine = _engine(repo_root, tmp_path, events)
    summary = engine.summary(ref_date="2026-08-30", days=7)
    assert summary["period_start"] == "2026-08-24"
    assert summary["study_days"] == 5
    assert summary["tasks_completed"] == 5
    assert summary["domains"]["japanese"]["review"] == 3
    assert summary["domains"]["labview"]["practice"] == 2
    assert summary["domains"]["labview"]["errors"] == 1


def test_summary_empty_history(repo_root, tmp_path):
    engine = _engine(repo_root, tmp_path, [])
    summary = engine.summary(ref_date="2026-08-30", days=7)
    assert summary["study_days"] == 0
    assert summary["tasks_completed"] == 0
    assert summary["review"] == {"due": 0, "overdue": 0}
    assert summary["weakness"] == {"high": 0, "medium": 0}


def test_summary_review_and_weakness_from_state(repo_root, factory, tmp_path):
    grammar_item = "096afece-7efc-517c-969d-2ef50694eaa5"  # grammar-wake-dewa-nai (确定性 uuid)
    events = [
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": False, "grade": 1},
            item_id=grammar_item,
            result=Result.FAILURE,
            timestamp=f"2026-08-2{i}T10:00:00+00:00",
        )
        for i in range(3, 8)
    ]
    engine = _engine(repo_root, tmp_path, events)
    summary = engine.summary(ref_date="2026-08-30", days=7)
    assert summary["weakness"]["high"] == 1
    assert summary["review"]["overdue"] >= 1
