from __future__ import annotations

from learning.content import ContentLoader
from learning.events.model import EventType, Result, Subject
from learning.planner.engine import Planner
from learning.projection import Projector
from learning.store import EventStore


def _planner(repo_root, root):
    content = ContentLoader(repo_root).load()
    events = EventStore(root).load_all()
    projected = Projector().project(events)
    return Planner(content=content, projected=projected)


def _review(factory, item_id, correct, grade, ts, subject=Subject.JAPANESE):
    return factory.create(
        EventType.REVIEW_COMPLETED,
        subject,
        {"mode": "quiz", "correct": correct, "grade": grade},
        item_id=item_id,
        result=Result.SUCCESS if correct else Result.FAILURE,
        timestamp=ts,
    )


def test_review_candidates_collected(repo_root, factory, tmp_path):
    store = EventStore(tmp_path)
    content = ContentLoader(repo_root).load()
    vocab = content.items_by_slug["vocab-kaizen"]
    grammar = content.items_by_slug["grammar-wake-dewa-nai"]
    store.append(_review(factory, vocab.item_id, True, 4, "2026-08-25T10:00:00+08:00"))
    store.append(_review(factory, grammar.item_id, False, 1, "2026-08-29T10:00:00+08:00"))
    store.append(_review(factory, grammar.item_id, False, 1, "2026-08-30T10:00:00+08:00"))

    planner = _planner(repo_root, tmp_path)
    candidates = planner.collect_candidates("2026-08-30")
    by_slug = {c.slug: c for c in candidates}
    assert "vocab-kaizen" in by_slug
    assert "overdue" in by_slug["vocab-kaizen"].reason
    assert by_slug["vocab-kaizen"].task_id == "t-jp-vocab-recall"
    assert "grammar-wake-dewa-nai" in by_slug
    assert set(by_slug["grammar-wake-dewa-nai"].reason) >= {"lapsed", "weak"}


def test_new_candidates_from_foundation_without_history(repo_root, tmp_path):
    planner = _planner(repo_root, tmp_path)
    candidates = planner.collect_candidates("2026-08-30")
    new_candidates = [c for c in candidates if c.source == "new"]
    assert new_candidates
    slugs = {c.slug for c in new_candidates}
    assert "vocab-mendou" in slugs          # jp-foundation
    assert "concept-vi" in slugs            # labview-fundamentals


def test_weakness_merge_single_candidate(repo_root, factory, tmp_path):
    store = EventStore(tmp_path)
    content = ContentLoader(repo_root).load()
    grammar = content.items_by_slug["grammar-wake-dewa-nai"]
    store.append(_review(factory, grammar.item_id, False, 1, "2026-08-28T10:00:00+08:00"))
    store.append(_review(factory, grammar.item_id, False, 1, "2026-08-29T10:00:00+08:00"))
    planner = _planner(repo_root, tmp_path)
    candidates = planner.collect_candidates("2026-08-30")
    matching = [c for c in candidates if c.slug == "grammar-wake-dewa-nai"]
    assert len(matching) == 1
    assert set(matching[0].reason) >= {"weak", "lapsed"}


def test_prerequisite_gating(repo_root, factory, tmp_path):
    store = EventStore(tmp_path)
    content = ContentLoader(repo_root).load()
    planner_fresh = _planner(repo_root, tmp_path)
    fresh_slugs = {
        c.slug for c in planner_fresh.collect_candidates("2026-08-30") if c.source == "new"
    }
    assert "vocab-shuccho" not in fresh_slugs  # jp-vocabulary-core 前置未满足

    foundation = content.items_by_slug["vocab-mendou"]
    store.append(_review(factory, foundation.item_id, True, 4, "2026-08-29T10:00:00+08:00"))
    planner_progress = _planner(repo_root, tmp_path)
    progressed_slugs = {
        c.slug for c in planner_progress.collect_candidates("2026-08-30") if c.source == "new"
    }
    assert "vocab-shuccho" in progressed_slugs  # jp-foundation 有进度 → 下一模块开放
