from __future__ import annotations

from datetime import datetime, timezone

from learning.content import ContentLoader
from learning.events.model import EventType, Result, Subject
from learning.projection import Projector
from learning.review.engine import ReviewEngine


NOW = datetime(2026, 9, 2, 0, 0, 0, tzinfo=timezone.utc)


def _review(factory, item_id, correct, grade, ts, subject=Subject.JAPANESE):
    return factory.create(
        EventType.REVIEW_COMPLETED,
        subject,
        {"mode": "quiz", "correct": correct, "grade": grade},
        item_id=item_id,
        result=Result.SUCCESS if correct else Result.FAILURE,
        timestamp=ts,
    )


def _engine(repo_root, factory, events):
    index = ContentLoader(repo_root).load()
    projected = Projector().project(events)
    return ReviewEngine(projected, index, NOW)


def _slug_item_id(repo_root, slug):
    return ContentLoader(repo_root).load().items_by_slug[slug].item_id


def test_candidate_types_and_multiple_reasons(repo_root, factory):
    vocab = _slug_item_id(repo_root, "vocab-kaizen")
    kanji = _slug_item_id(repo_root, "kanji-kai")
    grammar = _slug_item_id(repo_root, "grammar-wake-dewa-nai")

    events = [
        _review(factory, vocab, True, 4, "2026-08-25T10:00:00+08:00"),
        _review(factory, vocab, True, 4, "2026-08-26T10:00:00+08:00"),
        _review(factory, kanji, True, 4, "2026-09-01T00:00:00+00:00"),
        _review(factory, grammar, False, 1, "2026-08-30T10:00:00+08:00"),
        _review(factory, grammar, False, 1, "2026-08-31T10:00:00+08:00"),
    ]
    engine = _engine(repo_root, factory, events)
    candidates = engine.select_candidates()
    by_slug = {c.slug: c for c in candidates}

    assert by_slug["vocab-kaizen"].review_state == "review"
    assert "overdue" in by_slug["vocab-kaizen"].reason
    assert by_slug["kanji-kai"].review_state in ("learning", "review")
    assert "due" in by_slug["kanji-kai"].reason
    assert by_slug["grammar-wake-dewa-nai"].review_state == "lapsed"
    assert set(by_slug["grammar-wake-dewa-nai"].reason) >= {"overdue", "lapsed", "weak"}


def test_priority_order_and_tie_break(repo_root, factory):
    vocab = _slug_item_id(repo_root, "vocab-kaizen")
    kanji = _slug_item_id(repo_root, "kanji-kai")
    grammar = _slug_item_id(repo_root, "grammar-wake-dewa-nai")
    events = [
        _review(factory, vocab, True, 4, "2026-08-25T10:00:00+08:00"),   # overdue
        _review(factory, grammar, False, 1, "2026-08-30T10:00:00+08:00"),  # lapsed + weak
        _review(factory, kanji, True, 4, "2026-08-31T10:00:00+08:00"),   # overdue
    ]
    engine = _engine(repo_root, factory, events)
    candidates = engine.select_candidates()
    assert [c.slug for c in candidates[:3]] == [
        "grammar-wake-dewa-nai",
        "vocab-kaizen",
        "kanji-kai",
    ]
    # 相同原因且 due 相同的条目按 item_id 排序（确定性）。
    other = _slug_item_id(repo_root, "vocab-shinken")
    events2 = events + [_review(factory, other, True, 4, "2026-08-25T10:00:00+08:00")]
    engine2 = _engine(repo_root, factory, events2)
    overdue = [c for c in engine2.select_candidates() if "overdue" in c.reason and c.review_state != "lapsed"]
    assert overdue == sorted(overdue, key=lambda c: (c.due_at or "", c.item_id))


def test_domain_filter_and_limit(repo_root, factory):
    vocab = _slug_item_id(repo_root, "vocab-kaizen")
    concept = ContentLoader(repo_root).load().items_by_slug["concept-vi"].item_id
    events = [
        _review(factory, vocab, True, 4, "2026-08-25T10:00:00+08:00"),
        _review(factory, concept, True, 4, "2026-08-25T10:00:00+08:00", subject=Subject.LABVIEW),
    ]
    engine = _engine(repo_root, factory, events)
    jp = engine.select_candidates(domain="japanese")
    lv = engine.select_candidates(domain="labview")
    assert {c.slug for c in jp} == {"vocab-kaizen"}
    assert {c.slug for c in lv} == {"concept-vi"}
    assert len(engine.select_candidates(limit=1)) == 1


def test_weak_item_without_review_schedule(repo_root, factory):
    vocab = _slug_item_id(repo_root, "vocab-kaizen")
    mistake = factory.create(
        EventType.MISTAKE_RECORDED,
        Subject.JAPANESE,
        {"item_id": vocab, "category": "meaning"},
        item_id=vocab,
        result=Result.SUCCESS,
        timestamp="2026-08-29T10:00:00+08:00",
    )
    mistake2 = factory.create(
        EventType.MISTAKE_RECORDED,
        Subject.JAPANESE,
        {"item_id": vocab, "category": "meaning"},
        item_id=vocab,
        result=Result.SUCCESS,
        timestamp="2026-08-30T10:00:00+08:00",
    )
    mistake3 = factory.create(
        EventType.MISTAKE_RECORDED,
        Subject.JAPANESE,
        {"item_id": vocab, "category": "meaning"},
        item_id=vocab,
        result=Result.SUCCESS,
        timestamp="2026-08-31T10:00:00+08:00",
    )
    engine = _engine(repo_root, factory, [mistake, mistake2, mistake3])
    candidates = engine.select_candidates()
    by_slug = {c.slug: c for c in candidates}
    assert "vocab-kaizen" in by_slug
    assert "weak" in by_slug["vocab-kaizen"].reason
    assert by_slug["vocab-kaizen"].review_state == "new"


def test_new_items_excluded_by_default(repo_root, factory):
    engine = _engine(repo_root, factory, [])
    assert engine.select_candidates() == []
    assert engine.select_candidates(include_new=True)
