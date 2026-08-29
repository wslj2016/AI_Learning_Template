from __future__ import annotations

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.progress.engine import ProgressEngine
from learning.projection import Projector
from learning.store import EventStore


def _review(factory, item_id, correct, grade, ts, subject=Subject.JAPANESE):
    return factory.create(
        EventType.REVIEW_COMPLETED,
        subject,
        {"mode": "quiz", "correct": correct, "grade": grade},
        item_id=item_id,
        result=Result.SUCCESS if correct else Result.FAILURE,
        timestamp=ts,
    )


def _engine(repo_root, root, events=None):
    content = ContentLoader(repo_root).load()
    store = EventStore(root)
    for event in events or []:
        store.append(event)
    loaded = store.load_all()
    return ProgressEngine(content, Projector().project(loaded), loaded), content


def test_empty_state_views(repo_root, tmp_path):
    engine, content = _engine(repo_root, tmp_path)
    overall = engine.overall_progress(ref_date="2026-08-30")
    assert overall["total_items"] == 178
    assert overall["started_items"] == 0
    assert overall["completion_ratio"] == 0.0
    assert engine.streak(ref_date="2026-08-30")["current_streak"] == 0
    assert engine.summary(ref_date="2026-08-30")["tasks_completed"] == 0


def test_completion_vs_mastery(repo_root, factory, tmp_path):
    content = ContentLoader(repo_root).load()
    vocab = content.items_by_slug["vocab-kaizen"]
    engine, _ = _engine(
        repo_root, tmp_path,
        [_review(factory, vocab.item_id, True, 4, "2026-08-25T10:00:00+08:00")],
    )
    view = engine.item_progress(vocab.item_id, ref_date="2026-08-30")
    assert view["started"] is True
    assert view["completed"] is True   # 至少一次成功
    assert view["mastered"] is False   # 一次成功 ≠ mastered
    assert view["mastery_level"] == "learning"


def test_weak_due_overdue_item(repo_root, factory, tmp_path):
    content = ContentLoader(repo_root).load()
    grammar = content.items_by_slug["grammar-wake-dewa-nai"]
    events = [
        _review(factory, grammar.item_id, False, 1, f"2026-08-2{i}T10:00:00+08:00")
        for i in range(3, 8)
    ]
    engine, _ = _engine(repo_root, tmp_path, events)
    view = engine.item_progress(grammar.item_id, ref_date="2026-08-30")
    assert view["weak"] is True
    assert view["weakness_level"] == "high"
    assert view["overdue"] is True
    assert view["review_state"] == "lapsed"
    assert view["last_error_event_id"]


def test_module_and_domain_progress(repo_root, factory, tmp_path):
    content = ContentLoader(repo_root).load()
    foundation = content.items_by_slug["vocab-mendou"]
    events = [_review(factory, foundation.item_id, True, 4, "2026-08-25T10:00:00+08:00")]
    engine, _ = _engine(repo_root, tmp_path, events)
    module = engine.module_progress("jlpt-n2-japanese", "jp-foundation", ref_date="2026-08-30")
    assert module["module_total_items"] == 14
    assert module["module_completed_items"] == 1
    assert module["module_progress_ratio"] == round(1 / 14, 3)
    domain = engine.domain_progress("japanese", ref_date="2026-08-30")
    assert domain["total_items"] == 133
    assert domain["started_items"] == 1
    assert domain["completion_ratio"] == round(1 / 133, 3)


def test_overall_progress_aggregation(repo_root, factory, tmp_path):
    content = ContentLoader(repo_root).load()
    vocab = content.items_by_slug["vocab-kaizen"]
    concept = content.items_by_slug["concept-vi"]
    events = [
        _review(factory, vocab.item_id, True, 4, "2026-08-25T10:00:00+08:00"),
        _review(factory, concept.item_id, True, 4, "2026-08-26T10:00:00+08:00", subject=Subject.LABVIEW),
    ]
    engine, _ = _engine(repo_root, tmp_path, events)
    overall = engine.overall_progress(ref_date="2026-08-30")
    assert overall["started_items"] == 2
    assert overall["completed_items"] == 2
    assert overall["domains"]["japanese"]["started_items"] == 1
    assert overall["domains"]["labview"]["started_items"] == 1
