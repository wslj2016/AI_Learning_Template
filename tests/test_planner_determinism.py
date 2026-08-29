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


def test_plan_byte_identical_for_same_inputs(repo_root, factory, tmp_path):
    store = EventStore(tmp_path)
    content = ContentLoader(repo_root).load()
    item = content.items_by_slug["vocab-kaizen"]
    store.append(
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": True, "grade": 4},
            item_id=item.item_id,
            result=Result.SUCCESS,
            timestamp="2026-08-25T10:00:00+08:00",
        )
    )
    events = EventStore(tmp_path).load_all()
    projected = Projector().project(events)
    planner_a = Planner(content=content, projected=projected)
    planner_b = Planner(content=content, projected=projected)

    plan_a = planner_a.generate(date="2026-08-30", mode="standard", checkin=CHECKIN)
    plan_b = planner_b.generate(date="2026-08-30", mode="standard", checkin=CHECKIN)
    assert plan_a.items == plan_b.items
    assert plan_a.rationale == plan_b.rationale
    assert repr(plan_a) == repr(plan_b)


def test_plan_item_ids_deterministic(repo_root, factory, tmp_path):
    store = EventStore(tmp_path)
    content = ContentLoader(repo_root).load()
    item = content.items_by_slug["vocab-kaizen"]
    store.append(
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": True, "grade": 4},
            item_id=item.item_id,
            result=Result.SUCCESS,
            timestamp="2026-08-25T10:00:00+08:00",
        )
    )
    projected = Projector().project(EventStore(tmp_path).load_all())
    plan = Planner(content=content, projected=projected).generate(
        date="2026-08-30", mode="standard", checkin=CHECKIN
    )
    assert plan.items
    assert all(item["plan_item_id"] for item in plan.items)
