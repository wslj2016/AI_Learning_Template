from __future__ import annotations

from datetime import datetime, timezone

from learning.content import ContentLoader
from learning.events.model import EventType, Result, Subject
from learning.projection import Projector
from learning.review.engine import ReviewEngine


NOW = datetime(2026, 9, 1, 12, 0, 0, tzinfo=timezone.utc)


def _review(factory, item_id, ts="2026-08-25T10:00:00+08:00"):
    return factory.create(
        EventType.REVIEW_COMPLETED,
        Subject.JAPANESE,
        {"mode": "quiz", "correct": True, "grade": 4},
        item_id=item_id,
        result=Result.SUCCESS,
        timestamp=ts,
    )


def _test(factory, item_id, ts="2026-08-25T10:00:00+08:00"):
    return factory.create(
        EventType.TEST_COMPLETED,
        Subject.JAPANESE,
        {
            "test_id": "t1",
            "mode": "quiz",
            "score": {"total": 1, "correct": 1, "incorrect": 0, "skipped": 0},
            "attempts": [{"item_id": item_id, "correct": True, "grade": 4}],
        },
        result=Result.SUCCESS,
        timestamp=ts,
    )


def test_all_japanese_types_enter_review_engine(repo_root, factory):
    index = ContentLoader(repo_root).load()
    targets = {
        "vocab-kaizen": _review,
        "kanji-kai": _review,
        "grammar-wake-dewa-nai": _test,
        "reading-shop-notice": _test,
        "listening-hotel-annai": _test,
    }
    events = []
    for slug, maker in targets.items():
        item = index.items_by_slug[slug]
        events.append(maker(factory, item.item_id))
    projected = Projector().project(events)
    engine = ReviewEngine(projected, index, NOW)

    for slug in targets:
        item = index.items_by_slug[slug]
        review = projected.files.get(f"state/japanese/reviews/{item.item_id}.yaml")
        assert review is not None, f"{slug} has no ReviewState"
        candidate = next(
            c for c in engine.select_candidates(include_new=True) if c.item_id == item.item_id
        )
        assert candidate.review_state in ("learning", "review")
