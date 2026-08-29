from __future__ import annotations

from learning.content import ContentLoader
from learning.planner.engine import Planner
from learning.projection import Projector
from learning.store import EventStore


CHECKIN = {
    "date": "2026-08-30",
    "slots": [{"period": "evening", "available_min": 60, "certain": True}],
}


def test_japanese_plan_items_are_concrete(repo_root, tmp_path):
    content = ContentLoader(repo_root).load()
    projected = Projector().project(EventStore(tmp_path).load_all())
    plan = Planner(content=content, projected=projected).generate(
        date="2026-08-30", mode="standard", checkin=CHECKIN
    )
    jp_items = [i for i in plan.items if i["domain"] == "japanese"]
    assert jp_items
    for item in jp_items:
        assert item["task_id"]
        assert content.items.get(item["item_id"]) is not None
        assert item["kind"] in {"new", "review", "daily_test", "reading", "listening", "practice"}


def test_labview_plan_items_are_concrete(repo_root, tmp_path):
    content = ContentLoader(repo_root).load()
    projected = Projector().project(EventStore(tmp_path).load_all())
    plan = Planner(content=content, projected=projected).generate(
        date="2026-08-30", mode="standard", checkin=CHECKIN
    )
    lv_items = [i for i in plan.items if i["domain"] == "labview"]
    assert lv_items
    for item in lv_items:
        task = next(t for t in content.tasks if t.task_id == item["task_id"])
        assert item["slug"] in task.item_slugs


def test_both_domains_in_same_plan(repo_root, tmp_path):
    content = ContentLoader(repo_root).load()
    projected = Projector().project(EventStore(tmp_path).load_all())
    plan = Planner(content=content, projected=projected).generate(
        date="2026-08-30", mode="standard", checkin=CHECKIN
    )
    domains = {i["domain"] for i in plan.items}
    assert domains == {"japanese", "labview"}
