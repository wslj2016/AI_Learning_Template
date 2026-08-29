from __future__ import annotations

from datetime import datetime, timezone

from learning.content import ContentLoader
from learning.events.model import EventType, Result, Subject
from learning.projection import Projector
from learning.review.engine import ReviewEngine


NOW = datetime(2026, 9, 5, 12, 0, 0, tzinfo=timezone.utc)


def _review(factory, item_id, correct, grade, ts):
    return factory.create(
        EventType.REVIEW_COMPLETED,
        Subject.JAPANESE,
        {"mode": "quiz", "correct": correct, "grade": grade},
        item_id=item_id,
        result=Result.SUCCESS if correct else Result.FAILURE,
        timestamp=ts,
    )


def _engine(repo_root, factory, events):
    index = ContentLoader(repo_root).load()
    projected = Projector().project(events)
    return ReviewEngine(projected, index, NOW)


def test_errors_create_weakness_and_candidate(repo_root, factory):
    item = ContentLoader(repo_root).load().items_by_slug["grammar-wake-dewa-nai"].item_id
    events = [
        _review(factory, item, False, 1, f"2026-08-2{i}:10:00+08:00") for i in range(3, 8)
    ]
    engine = _engine(repo_root, factory, events)
    weakness = engine.weakness_for(engine.content.items[item])
    assert weakness["weakness_level"] == "high"
    candidates = engine.select_candidates()
    candidate = next(c for c in candidates if c.item_id == item)
    assert "weak" in candidate.reason
    assert candidate.error_count == 5


def test_again_shortens_interval_good_recovers(repo_root, factory):
    item = ContentLoader(repo_root).load().items_by_slug["vocab-kaizen"].item_id
    events = [
        _review(factory, item, True, 4, "2026-08-01T10:00:00+08:00"),
        _review(factory, item, True, 4, "2026-08-02T10:00:00+08:00"),
        _review(factory, item, True, 4, "2026-08-04T10:00:00+08:00"),
        _review(factory, item, False, 1, "2026-08-08T10:00:00+08:00"),
    ]
    projected = Projector().project(events)
    review = projected.files[f"state/japanese/reviews/{item}.yaml"]
    assert review["interval_days"] == 1
    assert review["state"] == "lapsed"
    assert review["lapses"] == 1

    recovered = events + [_review(factory, item, True, 4, "2026-08-09T10:00:00+08:00")]
    review2 = Projector().project(recovered).files[f"state/japanese/reviews/{item}.yaml"]
    assert review2["state"] == "learning"
    assert review2["interval_days"] == 1

    stable = recovered + [_review(factory, item, True, 4, "2026-08-10T10:00:00+08:00")]
    review3 = Projector().project(stable).files[f"state/japanese/reviews/{item}.yaml"]
    assert review3["state"] == "review"
    assert review3["interval_days"] == 2


def test_consecutive_errors_increase_lapses(repo_root, factory):
    item = ContentLoader(repo_root).load().items_by_slug["kanji-kai"].item_id
    events = [
        _review(factory, item, False, 1, f"2026-08-2{i}:10:00+08:00") for i in range(3, 6)
    ]
    review = Projector().project(events).files[f"state/japanese/reviews/{item}.yaml"]
    assert review["lapses"] == 3
    assert review["consecutive_incorrect"] == 3
