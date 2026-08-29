from __future__ import annotations

import shutil

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.planner.engine import Planner
from learning.projection import Projector
from learning.store import EventStore
from learning.study.engine import StudyEngine


def _setup(repo_root, tmp_path):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    content = ContentLoader(tmp_path).load()
    store = EventStore(tmp_path)
    factory = EventFactory("work-pc")
    store.append(
        factory.create(
            EventType.CHECKIN_RECORDED,
            Subject.GLOBAL,
            {"date": "2026-08-30", "slots": [{"period": "evening", "available_min": 40, "certain": True}]},
            result=Result.SUCCESS,
        )
    )
    projected = Projector().project(store.load_all())
    plan = Planner(content=content, projected=projected).generate(date="2026-08-30", mode="standard")
    store.append(
        factory.create(
            EventType.PLAN_CREATED,
            Subject.GLOBAL,
            Planner(content=content, projected=projected).build_plan_created_event_data(plan),
            item_id="aaaaaaaa-0000-4000-8000-0000000000aa",
            result=Result.SUCCESS,
        )
    )
    return tmp_path, content


def test_japanese_full_loop_with_mistake_recovery(repo_root, tmp_path):
    root, content = _setup(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    projected = engine.projected()
    plan_items = projected.files["state/global/daily/2026-08-30.yaml"]["plan"]["items"]
    jp_items = [i for i in plan_items if i["domain"] == "japanese"]
    assert jp_items

    # 完成一个日语词汇任务（连续答错 3 次）→ weakness / review / next plan
    vocab_item = jp_items[0]
    for index in range(3):
        engine.complete(
            "2026-08-30",
            vocab_item["plan_item_id"],
            session_id=f"jp-e2e-{index}",
            result="incorrect",
            grade=1,
            answer="wrong",
        )
    projected_after = Projector().project(EventStore(root).load_all())
    review = projected_after.files.get(f"state/japanese/reviews/{vocab_item['item_id']}.yaml")
    weakness = projected_after.files.get(f"state/japanese/weakness/{vocab_item['item_id']}.yaml")
    assert review is not None
    assert weakness is not None
    assert weakness["weakness_level"] == "high"

    # 次日 Planner 感知：错误项成为 weak/review 候选
    day2_candidates = Planner(content=content, projected=projected_after).collect_candidates("2026-08-31")
    assert any(c.item_id == vocab_item["item_id"] and "weak" in c.reason for c in day2_candidates)


def test_japanese_five_types_map_to_events(repo_root, tmp_path):
    root, content = _setup(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    projected = engine.projected()
    plan_items = projected.files["state/global/daily/2026-08-30.yaml"]["plan"]["items"]
    jp_items = [i for i in plan_items if i["domain"] == "japanese"]
    event_types = set()
    for index, item in enumerate(jp_items[:5]):
        result = engine.complete(
            "2026-08-30",
            item["plan_item_id"],
            session_id=f"jp-type-{index}",
            result="correct" if index % 2 == 0 else "incorrect",
        )
        event_types.add(result.event_type)
    assert event_types & {"review_completed", "test_completed"}
