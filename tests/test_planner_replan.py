from __future__ import annotations

from learning.content import ContentLoader
from learning.events.model import EventType, Result, Subject
from learning.planner.engine import Planner
from learning.projection import Projector
from learning.store import EventStore


def test_replan_flow_and_immutability(repo_root, factory, tmp_path):
    store = EventStore(tmp_path)
    content = ContentLoader(repo_root).load()
    checkin = store.append(
        factory.create(
            EventType.CHECKIN_RECORDED,
            Subject.GLOBAL,
            {"date": "2026-08-30", "slots": [{"period": "evening", "available_min": 60, "certain": True}]},
            result=Result.SUCCESS,
        )
    )
    projected = Projector().project(EventStore(tmp_path).load_all())
    planner = Planner(content=content, projected=projected)
    plan = planner.generate(date="2026-08-30", mode="standard")
    plan_id = "aaaaaaaa-0000-4000-8000-000000000099"
    payload = planner.build_plan_created_event_data(plan, plan_id=plan_id)
    created = store.append(
        factory.create(
            EventType.PLAN_CREATED,
            Subject.GLOBAL,
            payload,
            item_id=plan_id,
            result=Result.SUCCESS,
        )
    )
    before = created.read_bytes()

    projected2 = Projector().project(EventStore(tmp_path).load_all())
    planner2 = Planner(content=content, projected=projected2)
    daily = projected2.files["state/global/daily/2026-08-30.yaml"]
    completed = [daily["plan"]["items"][0]["plan_item_id"]] if daily["plan"]["items"] else []
    replan_payload = planner2.replan(
        date="2026-08-30",
        replanned_from_event_id=daily["plan"]["version_event_id"],
        reason="overtime",
        remaining_time_min=20,
        completed_plan_item_ids=completed,
    )
    replan_event = factory.create(
        EventType.PLAN_REPLANNED,
        Subject.GLOBAL,
        replan_payload,
        item_id=plan_id,
        result=Result.SUCCESS,
    )
    replanned = store.append(replan_event)
    assert created.read_bytes() == before  # 旧事件 immutable
    assert replanned.exists()

    projected3 = Projector().project(EventStore(tmp_path).load_all())
    daily3 = projected3.files["state/global/daily/2026-08-30.yaml"]
    assert len(daily3["replans"]) == 1
    assert daily3["replans"][0]["reason"] == "overtime"
    assert daily3["plan"]["version_event_id"] == replan_event.event_id
    assert checkin.exists()
