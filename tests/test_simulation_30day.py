"""30-day long-running simulation + performance smoke (Phase 2.10)."""

from __future__ import annotations

import shutil
import time
import uuid
from datetime import datetime, timedelta

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.integrity.checker import IntegrityChecker
from learning.planner.engine import Planner
from learning.progress.engine import ProgressEngine
from learning.projection import Projector
from learning.store import EventStore


def _plan_item(content, slug, task_id, date, seq):
    item = content.items_by_slug[slug]
    return {
        "plan_item_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"sim:{date}:{seq}:{slug}")),
        "seq": seq,
        "kind": "new",
        "subject": item.domain,
        "item_id": item.item_id,
        "estimated_min": 5,
        "task_id": task_id,
        "slug": item.slug,
        "domain": item.domain,
        "action": "review",
        "reason": ["simulation"],
        "priority": 100,
    }


def _build_history(repo_root, tmp_path):
    shutil.copytree(repo_root / "content", tmp_path / "content")
    content = ContentLoader(tmp_path).load()
    store = EventStore(tmp_path)
    factory = EventFactory("work-pc", id_generator=lambda: str(uuid.uuid4()))
    start = datetime(2026, 9, 1)
    for day in range(30):
        date = (start + timedelta(days=day)).strftime("%Y-%m-%d")
        store.append(
            factory.create(
                EventType.CHECKIN_RECORDED,
                Subject.GLOBAL,
                {"date": date, "slots": [{"period": "evening", "available_min": 40 + day % 40, "certain": day % 2 == 0}]},
                result=Result.SUCCESS,
                timestamp=f"{date}T08:00:00+08:00",
            )
        )
        slugs = [
            ("vocab-kaizen", "t-jp-vocab-recall"),
            ("kanji-kai", "t-jp-kanji-recall"),
            ("grammar-wake-dewa-nai", "t-jp-grammar-quiz"),
            ("concept-vi", "t-lv-concept-selfcheck"),
        ]
        if day % 5 == 0:
            slugs.append(("practice-simple-vi", "t-lv-practice-vi"))
        plan_items = [_plan_item(content, slug, task, date, seq) for seq, (slug, task) in enumerate(slugs, start=1)]
        store.append(
            factory.create(
                EventType.PLAN_CREATED,
                Subject.GLOBAL,
                {"date": date, "mode": "standard", "available_time_min": 40, "items": plan_items},
                item_id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"plan:{date}")),
                result=Result.SUCCESS,
                timestamp=f"{date}T08:05:00+08:00",
            )
        )
        for index, plan_item in enumerate(plan_items):
            correct = (day + index) % 3 != 0
            item = content.items[plan_item["item_id"]]
            if item.item_type in ("practice",):
                outcome = "pass" if correct else "fail"
                payload = {
                    "practice_item_id": item.item_id,
                    "skill_id": ["vi-basics"],
                    "stage": "independent",
                    "outcome": outcome,
                    "plan_item_id": plan_item["plan_item_id"],
                    "session_id": f"sim-{date}-{index}",
                }
                result = Result.SUCCESS if outcome == "pass" else Result.FAILURE
                event_type = EventType.SKILL_PRACTICE_COMPLETED
            else:
                payload = {
                    "mode": "quiz",
                    "correct": correct,
                    "grade": 4 if correct else 1,
                    "plan_item_id": plan_item["plan_item_id"],
                    "session_id": f"sim-{date}-{index}",
                }
                result = Result.SUCCESS if correct else Result.FAILURE
                event_type = EventType.REVIEW_COMPLETED
            store.append(
                factory.create(
                    event_type,
                    Subject(item.domain),
                    payload,
                    item_id=item.item_id,
                    result=result,
                    timestamp=f"{date}T{10 + index}:00:00+08:00",
                )
            )
        if day % 7 == 0:  # 定期 replan（打断）
            store.append(
                factory.create(
                    EventType.PLAN_REPLANNED,
                    Subject.GLOBAL,
                    {
                        "date": date,
                        "replanned_from_event_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"plan:{date}")),
                        "reason": "simulation-interrupt",
                        "remaining_time_min": 20,
                        "kept_items": [],
                        "dropped_items": [],
                        "adjusted_items": [],
                    },
                    item_id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"plan:{date}")),
                    result=Result.SUCCESS,
                    timestamp=f"{date}T18:00:00+08:00",
                )
            )
    return tmp_path, content


def test_30day_simulation_stable(repo_root, tmp_path):
    root, content = _build_history(repo_root, tmp_path)
    events = EventStore(root).load_all()
    assert len(events) > 100

    t0 = time.monotonic()
    projected = Projector().project(events)
    t_project = time.monotonic() - t0

    t0 = time.monotonic()
    report = IntegrityChecker(root).run(rebuild=True, versions=True)
    t_integrity = time.monotonic() - t0
    assert report.ok() is True, [i.message for i in report.issues if i.severity in ("error", "fatal")]

    t0 = time.monotonic()
    progress = ProgressEngine(content, projected, events).stats(ref_date="2026-09-30")
    t_progress = time.monotonic() - t0
    assert progress["overall"]["started_items"] > 0

    t0 = time.monotonic()
    candidates = Planner(content=content, projected=projected).collect_candidates("2026-10-01")
    t_planner = time.monotonic() - t0
    assert candidates

    # Determinism + rebuild equality
    assert Projector().project(events).files == Projector().project(events).files
    assert ProgressEngine(content, projected, events).stats(ref_date="2026-09-30") == progress

    # Performance smoke：记录耗时，不做激进 benchmark
    print(
        f"[perf] events={len(events)} project={t_project:.2f}s integrity={t_integrity:.2f}s "
        f"progress={t_progress:.2f}s planner={t_planner:.2f}s"
    )
    assert t_integrity < 60
