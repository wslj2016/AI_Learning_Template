from __future__ import annotations

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.planner.engine import Planner
from learning.projection import Projector
from learning.store import EventStore


CHECKIN = {
    "date": "2026-08-30",
    "slots": [{"period": "evening", "available_min": 60, "certain": True}],
}


def _review(factory, item_id, correct, grade, ts, subject=Subject.JAPANESE):
    return factory.create(
        EventType.REVIEW_COMPLETED,
        subject,
        {"mode": "quiz", "correct": correct, "grade": grade},
        item_id=item_id,
        result=Result.SUCCESS if correct else Result.FAILURE,
        timestamp=ts,
    )


def _planner(repo_root, root):
    content = ContentLoader(repo_root).load()
    return Planner(content=content, projected=Projector().project(EventStore(root).load_all()))


def test_priority_ordering_overdue_lapsed_weak_due_new(repo_root, factory, tmp_path):
    store = EventStore(tmp_path)
    content = ContentLoader(repo_root).load()
    vocab = content.items_by_slug["vocab-kaizen"]      # overdue
    grammar = content.items_by_slug["grammar-wake-dewa-nai"]  # lapsed+weak
    kanji = content.items_by_slug["kanji-kai"]          # due (review today)
    for slug, ts in ((vocab.slug, "2026-08-25T10:00:00+08:00"), (kanji.slug, "2026-08-29T00:00:00+00:00")):
        item = content.items_by_slug[slug]
        store.append(_review(factory, item.item_id, True, 4, ts))
    for day in (27, 28, 29):
        store.append(_review(factory, grammar.item_id, False, 1, f"2026-08-{day}T10:00:00+08:00"))
    planner = _planner(repo_root, tmp_path)
    plan = planner.generate(date="2026-08-30", mode="standard", checkin=CHECKIN)
    by_slug = {i["slug"]: i for i in plan.items}
    assert "grammar-wake-dewa-nai" in by_slug
    assert by_slug["grammar-wake-dewa-nai"]["priority"] > by_slug["vocab-kaizen"]["priority"]
    assert by_slug["vocab-kaizen"]["priority"] > by_slug["kanji-kai"]["priority"]
    assert sum(i["estimated_min"] for i in plan.items) <= plan.available.allocated_min


def test_plan_items_concrete_and_resolvable(repo_root, tmp_path):
    planner = _planner(repo_root, tmp_path)
    plan = planner.generate(date="2026-08-30", mode="standard", checkin=CHECKIN)
    assert plan.items
    content = planner.content
    for item in plan.items:
        assert content.items.get(item["item_id"]) is not None
        task = next(t for t in content.tasks if t.task_id == item["task_id"])
        assert item["slug"] in task.item_slugs
        assert item["reason"]
        assert item["estimated_min"] > 0
    assert plan.rationale["strategy"]
    assert plan.rationale["constraints"]["mode"] == "standard"


def test_prerequisite_blocking(repo_root, tmp_path):
    planner = _planner(repo_root, tmp_path)
    candidates = planner.collect_candidates("2026-08-30")
    # 未满足前置的模块条目不进入 new 候选（如 jp-vocabulary-core 需 foundation 进度）
    new_slugs = {c.slug for c in candidates if c.source == "new"}
    assert "vocab-shuccho" not in new_slugs
    assert "practice-simple-vi" not in new_slugs
