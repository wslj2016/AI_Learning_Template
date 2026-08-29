from __future__ import annotations

import shutil

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.planner.engine import Planner
from learning.projection import Projector
from learning.store import EventStore
from learning.study.engine import StudyEngine


def _workspace(repo_root, tmp_path):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    content = ContentLoader(tmp_path).load()
    store = EventStore(tmp_path)
    store.append(
        EventFactory("work-pc").create(
            EventType.CHECKIN_RECORDED,
            Subject.GLOBAL,
            {"date": "2026-08-30", "slots": [{"period": "evening", "available_min": 40, "certain": True}]},
            result=Result.SUCCESS,
        )
    )
    projected = Projector().project(store.load_all())
    plan = Planner(content=content, projected=projected).generate(date="2026-08-30", mode="standard")
    store.append(
        EventFactory("work-pc").create(
            EventType.PLAN_CREATED,
            Subject.GLOBAL,
            Planner(content=content, projected=projected).build_plan_created_event_data(plan),
            item_id="aaaaaaaa-0000-4000-8000-0000000000aa",
            result=Result.SUCCESS,
        )
    )
    return tmp_path, content


def test_study_start_provides_complete_learning_context(repo_root, tmp_path):
    root, content = _workspace(repo_root, tmp_path)
    engine = StudyEngine(root, content)
    plan_item = engine.projected().files["state/global/daily/2026-08-30.yaml"]["plan"]["items"][0]
    started = engine.start("2026-08-30", plan_item["plan_item_id"])
    context = started["context"]
    required = {
        "objective": "学习目标",
        "learning_content": "具体知识",
        "explanation": "解释",
        "example": "例子",
        "instructions": "练习",
        "expected_output": "预期输出",
        "completion_criteria": "完成标准",
        "hints": "提示",
        "evaluation": "评估",
        "reason": "为什么学",
        "current_mastery": "当前掌握",
        "current_weakness": "当前弱项",
    }
    for field in required:
        assert field in context, field
    # 内部 ID 存在但不应成为主要交互：上下文同时提供 slug/title 等人类可读信息
    assert context["slug"]
    assert context["title"]
