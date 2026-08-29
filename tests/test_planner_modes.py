from __future__ import annotations

from learning.content import ContentLoader
from learning.events.model import EventType, Result, Subject
from learning.planner.engine import Planner
from learning.projection import Projector
from learning.store import EventStore


CHECKIN = {
    "date": "2026-08-30",
    "slots": [{"period": "evening", "available_min": 60, "certain": True}],
}


def _planner(repo_root, root):
    content = ContentLoader(repo_root).load()
    events = EventStore(root).load_all()
    return Planner(content=content, projected=Projector().project(events))


def _review(factory, item_id, correct, grade, ts):
    return factory.create(
        EventType.REVIEW_COMPLETED,
        Subject.JAPANESE,
        {"mode": "quiz", "correct": correct, "grade": grade},
        item_id=item_id,
        result=Result.SUCCESS if correct else Result.FAILURE,
        timestamp=ts,
    )


def test_time_budget_respected(repo_root, factory, tmp_path):
    store = EventStore(tmp_path)
    content = ContentLoader(repo_root).load()
    store.append(_review(factory, content.items_by_slug["vocab-kaizen"].item_id, True, 4, "2026-08-25T10:00:00+08:00"))
    planner = _planner(repo_root, tmp_path)
    plan = planner.generate(date="2026-08-30", mode="standard", checkin=CHECKIN)
    assert plan.available.allocated_min == 54  # 60 × 0.9
    assert sum(item["estimated_min"] for item in plan.items) <= 54


def test_minimum_mode_prefers_recovery(repo_root, factory, tmp_path):
    store = EventStore(tmp_path)
    content = ContentLoader(repo_root).load()
    store.append(_review(factory, content.items_by_slug["grammar-wake-dewa-nai"].item_id, False, 1, "2026-08-28T10:00:00+08:00"))
    planner = _planner(repo_root, tmp_path)
    plan = planner.generate(date="2026-08-30", mode="minimum", checkin=CHECKIN)
    assert plan.items
    assert all(
        any(r in item["reason"] for r in ("overdue", "lapsed", "weak", "due"))
        for item in plan.items
    )


def test_minimum_fallback_to_new_when_nothing_urgent(repo_root, tmp_path):
    planner = _planner(repo_root, tmp_path)
    plan = planner.generate(date="2026-08-30", mode="minimum", checkin=CHECKIN)
    assert plan.items  # 无紧急项时保持连续性，少量 new
    assert len(plan.items) <= 3


def test_standard_mixes_review_new_and_practice(repo_root, factory, tmp_path):
    store = EventStore(tmp_path)
    content = ContentLoader(repo_root).load()
    store.append(_review(factory, content.items_by_slug["vocab-kaizen"].item_id, True, 4, "2026-08-25T10:00:00+08:00"))
    planner = _planner(repo_root, tmp_path)
    plan = planner.generate(date="2026-08-30", mode="standard", checkin=CHECKIN)
    kinds = {item["kind"] for item in plan.items}
    assert "review" in kinds
    assert bool(kinds & {"new", "practice", "daily_test", "reading", "listening"})


def test_deep_includes_integrated_learning(repo_root, factory, tmp_path):
    store = EventStore(tmp_path)
    content = ContentLoader(repo_root).load()
    store.append(_review(factory, content.items_by_slug["vocab-kaizen"].item_id, True, 4, "2026-08-25T10:00:00+08:00"))
    planner = _planner(repo_root, tmp_path)
    checkin = {"date": "2026-08-30", "slots": [{"period": "evening", "available_min": 120, "certain": True}]}
    plan = planner.generate(date="2026-08-30", mode="deep", checkin=checkin)
    kinds = {item["kind"] for item in plan.items}
    assert "review" in kinds
    assert len(plan.items) >= 3


def test_insufficient_time_skips_oversized_items(repo_root, factory, tmp_path):
    store = EventStore(tmp_path)
    content = ContentLoader(repo_root).load()
    store.append(_review(factory, content.items_by_slug["vocab-kaizen"].item_id, True, 4, "2026-08-25T10:00:00+08:00"))
    planner = _planner(repo_root, tmp_path)
    checkin = {"date": "2026-08-30", "slots": [{"period": "evening", "available_min": 2, "certain": True}]}
    plan = planner.generate(date="2026-08-30", mode="standard", checkin=checkin)
    assert plan.available.allocated_min == 1
    assert all(item["estimated_min"] <= 1 for item in plan.items)
