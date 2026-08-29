"""Phase 2.8 product-level acceptance tests (simulate real user journeys)."""

from __future__ import annotations

import shutil

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.planner.engine import Planner
from learning.projection import Projector
from learning.store import EventStore
from learning.study.engine import StudyEngine


def _workspace(repo_root, tmp_path, date="2026-08-30", slots=("evening", 60, True)):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    content = ContentLoader(tmp_path).load()
    store = EventStore(tmp_path)
    factory = EventFactory("work-pc")
    store.append(
        factory.create(
            EventType.CHECKIN_RECORDED,
            Subject.GLOBAL,
            {"date": date, "slots": [{"period": slots[0], "available_min": slots[1], "certain": slots[2]}]},
            result=Result.SUCCESS,
        )
    )
    return tmp_path, content, store, factory


def _make_plan(root, content, date, mode):
    store = EventStore(root)
    projected = Projector().project(store.load_all())
    plan = Planner(content=content, projected=projected).generate(date=date, mode=mode)
    store.append(
        EventFactory("work-pc").create(
            EventType.PLAN_CREATED,
            Subject.GLOBAL,
            Planner(content=content, projected=projected).build_plan_created_event_data(plan),
            item_id="aaaaaaaa-0000-4000-8000-0000000000aa",
            result=Result.SUCCESS,
        )
    )
    return plan


def _plan_items(root, date):
    return Projector().project(EventStore(root).load_all()).files[f"state/global/daily/{date}.yaml"]["plan"]["items"]


def test_scenario_a_japanese_40min(repo_root, tmp_path):
    root, content, _, _ = _workspace(repo_root, tmp_path, slots=("evening", 40, False))
    _make_plan(root, content, "2026-08-30", "auto")
    plan_items = _plan_items(root, "2026-08-30")
    assert plan_items
    jp_items = [i for i in plan_items if i["domain"] == "japanese"]
    assert jp_items
    engine = StudyEngine(root, content)
    started = engine.start("2026-08-30", jp_items[0]["plan_item_id"])
    context = started["context"]
    for field in ("objective", "explanation", "example", "instructions", "evaluation"):
        assert context.get(field) is not None, field
    result = engine.complete(
        "2026-08-30",
        jp_items[0]["plan_item_id"],
        session_id="acc-a",
        result="incorrect",
        grade=1,
    )
    assert result.review.get("state") == "lapsed"
    projected = Projector().project(EventStore(root).load_all())
    next_candidates = Planner(content=content, projected=projected).collect_candidates("2026-08-31")
    assert any(c.item_id == jp_items[0]["item_id"] for c in next_candidates)


def test_scenario_b_labview_60min(repo_root, tmp_path):
    root, content, _, _ = _workspace(repo_root, tmp_path, slots=("evening", 60, True))
    _make_plan(root, content, "2026-08-30", "deep")
    plan_items = _plan_items(root, "2026-08-30")
    lv_items = [i for i in plan_items if i["domain"] == "labview"]
    assert lv_items
    engine = StudyEngine(root, content)
    started = engine.start("2026-08-30", lv_items[0]["plan_item_id"])
    assert started["context"]["learning_content"]
    result = engine.complete(
        "2026-08-30",
        lv_items[0]["plan_item_id"],
        session_id="acc-b",
        result="correct",
    )
    assert result.review or result.mastery


def test_scenario_c_japanese_mistake_recovery(repo_root, tmp_path):
    root, content, _, _ = _workspace(repo_root, tmp_path, slots=("evening", 60, True))
    _make_plan(root, content, "2026-08-30", "standard")
    jp_item = next(i for i in _plan_items(root, "2026-08-30") if i["domain"] == "japanese")
    engine = StudyEngine(root, content)
    for index in range(3):
        engine.complete(
            "2026-08-30", jp_item["plan_item_id"], session_id=f"acc-c-{index}",
            result="incorrect", grade=1, timestamp=f"2026-08-30T10:0{index}:00+00:00",
        )
    projected = Projector().project(EventStore(root).load_all())
    weakness = projected.files[f"state/japanese/weakness/{jp_item['item_id']}.yaml"]
    assert weakness["weakness_level"] == "high"
    candidates = Planner(content=content, projected=projected).collect_candidates("2026-08-31")
    candidate = next(c for c in candidates if c.item_id == jp_item["item_id"])
    assert {"lapsed", "weak"} <= set(candidate.reason)
    # recovery: Good → learning
    engine.complete(
        "2026-08-30", jp_item["plan_item_id"], session_id="acc-c-rec",
        result="correct", grade=4, timestamp="2026-08-30T10:05:00+00:00",
    )
    review = Projector().project(EventStore(root).load_all()).files[f"state/japanese/reviews/{jp_item['item_id']}.yaml"]
    assert review["state"] == "learning"


def test_scenario_d_labview_fail_retry_pass(repo_root, tmp_path):
    root, content, _, _ = _workspace(repo_root, tmp_path, slots=("evening", 60, True))
    engine = StudyEngine(root, content)
    item = content.items_by_slug["practice-simple-vi"]
    plan_item = {
        "plan_item_id": "11111111-0000-4000-8000-0000000000a1",
        "seq": 1,
        "kind": "practice",
        "subject": "labview",
        "item_id": item.item_id,
        "estimated_min": 15,
        "task_id": "t-lv-practice-vi",
        "slug": item.slug,
        "domain": "labview",
        "action": "practice",
        "reason": ["test"],
        "priority": 100,
    }
    EventStore(root).append(
        EventFactory("work-pc").create(
            EventType.PLAN_CREATED,
            Subject.GLOBAL,
            {"date": "2026-08-30", "mode": "standard", "available_time_min": 30, "items": [plan_item]},
            item_id="aaaaaaaa-0000-4000-8000-0000000000aa",
            result=Result.SUCCESS,
        )
    )
    engine.complete(
        "2026-08-30", plan_item["plan_item_id"], session_id="acc-d-1",
        result="fail", duration_min=15, timestamp="2026-08-30T11:00:00+00:00",
    )
    engine.complete(
        "2026-08-30", plan_item["plan_item_id"], session_id="acc-d-2",
        result="pass", duration_min=20, timestamp="2026-08-30T11:30:00+00:00",
    )
    skill = Projector().project(EventStore(root).load_all()).files["state/labview/skills/vi-basics.yaml"]
    assert skill["fail_count"] == 1
    assert skill["pass_count"] == 1
    assert skill["attempts"] == 2
    # 技能条目不产生普通 SRS ReviewState
    assert f"state/labview/reviews/{item.item_id}.yaml" not in Projector().project(EventStore(root).load_all()).files


def test_scenario_e_replan_and_backlog(repo_root, tmp_path):
    root, content, _, _ = _workspace(repo_root, tmp_path, slots=("evening", 60, True))
    plan = _make_plan(root, content, "2026-08-30", "standard")
    plan_items = plan.items
    assert len(plan_items) >= 4
    engine = StudyEngine(root, content)
    engine.complete("2026-08-30", plan_items[0]["plan_item_id"], session_id="acc-e-1", result="correct")
    engine.complete("2026-08-30", plan_items[1]["plan_item_id"], session_id="acc-e-2", result="correct")

    projected = Projector().project(EventStore(root).load_all())
    daily = projected.files["state/global/daily/2026-08-30.yaml"]
    planner = Planner(content=content, projected=projected)
    replan_payload = planner.replan(
        date="2026-08-30",
        replanned_from_event_id=daily["plan"]["version_event_id"],
        reason="overtime",
        remaining_time_min=20,
        completed_plan_item_ids=[plan_items[0]["plan_item_id"], plan_items[1]["plan_item_id"]],
    )
    EventStore(root).append(
        EventFactory("work-pc").create(
            EventType.PLAN_REPLANNED,
            Subject.GLOBAL,
            replan_payload,
            item_id=daily["plan"]["plan_id"],
            result=Result.SUCCESS,
        )
    )
    assert len(replan_payload["kept_items"]) + len(replan_payload["dropped_items"]) == len(plan_items) - 2
    # 次日 Planner：未完成项进入 backlog
    projected2 = Projector().project(EventStore(root).load_all())
    backlog = [
        c for c in Planner(content=content, projected=projected2).collect_candidates("2026-08-31")
        if "backlog" in c.reason
    ]
    assert backlog


def test_cross_day_planning(repo_root, tmp_path):
    root, content, _, _ = _workspace(repo_root, tmp_path, date="2026-08-29", slots=("evening", 40, False))
    plan1 = _make_plan(root, content, "2026-08-29", "standard")
    engine = StudyEngine(root, content)
    done = plan1.items[:2]
    for index, item in enumerate(done):
        if index == 0:
            for attempt in range(3):
                engine.complete(
                    "2026-08-29", item["plan_item_id"],
                    session_id=f"cross-{attempt}", result="incorrect", grade=1,
                )
        else:
            engine.complete("2026-08-29", item["plan_item_id"], session_id="cross-ok", result="correct")

    projected = Projector().project(EventStore(root).load_all())
    day2_candidates = Planner(content=content, projected=projected).collect_candidates("2026-08-30")
    done_ids = {i["item_id"] for i in done}
    # 已完成项不会作为 new 候选
    assert not any(c.item_id in done_ids and c.source == "new" for c in day2_candidates)
    # 错误项进入 weak/review
    assert any(c.item_id == done[0]["item_id"] and "weak" in c.reason for c in day2_candidates)
    # 未完成项进入 backlog
    assert any("backlog" in c.reason for c in day2_candidates)
    # Day3 LabVIEW 独立
    root2, content2, _, _ = _workspace(repo_root, tmp_path / "lv", date="2026-08-31", slots=("evening", 60, True))
    lv_plan = _make_plan(root2, content2, "2026-08-31", "deep")
    assert any(i["domain"] == "labview" for i in lv_plan.items)


def test_multi_device_plan_sees_other_device_completion(repo_root, tmp_path):
    work = tmp_path / "work"
    home = tmp_path / "home"
    root_w, content_w, _, _ = _workspace(repo_root, work)
    plan_w = _make_plan(root_w, content_w, "2026-08-30", "standard")
    StudyEngine(root_w, content_w).complete("2026-08-30", plan_w.items[0]["plan_item_id"], session_id="md-w", result="correct")

    # Home：同一 content + checkin + plan（plan_id 确定性相同）→ 合并 Work 的 history
    shutil.copytree(repo_root / "content", home / "content")
    home_store = EventStore(home)
    home_store.append(
        EventFactory("home-pc").create(
            EventType.CHECKIN_RECORDED,
            Subject.GLOBAL,
            {"date": "2026-08-30", "slots": [{"period": "evening", "available_min": 60, "certain": True}]},
            result=Result.SUCCESS,
        )
    )
    for event in EventStore(work).load_all():
        home_store.append(event)
    content_h = ContentLoader(home).load()
    projected_h = Projector().project(home_store.load_all())
    daily_h = projected_h.files["state/global/daily/2026-08-30.yaml"]
    assert plan_w.items[0]["plan_item_id"] in daily_h["executed_plan_item_ids"]
