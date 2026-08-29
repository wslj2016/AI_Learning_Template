"""Multi-device long-running merge (Phase 2.10): A+B == B+A."""

from __future__ import annotations

import shutil
import uuid

from learning.content import ContentLoader
from learning.events.factory import EventFactory
from learning.events.model import EventType, Result, Subject
from learning.planner.engine import Planner
from learning.progress.engine import ProgressEngine
from learning.projection import Projector
from learning.store import EventStore


def _day(root, content, device, date, slugs):
    store = EventStore(root)
    factory = EventFactory(device, id_generator=lambda: str(uuid.uuid4()))
    store.append(
        factory.create(
            EventType.CHECKIN_RECORDED,
            Subject.GLOBAL,
            {"date": date, "slots": [{"period": "evening", "available_min": 60, "certain": True}]},
            result=Result.SUCCESS,
            timestamp=f"{date}T08:00:00+08:00",
        )
    )
    plan_items = []
    for seq, (slug, task) in enumerate(slugs, start=1):
        item = content.items_by_slug[slug]
        plan_items.append(
            {
                "plan_item_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"md:{date}:{seq}:{slug}")),
                "seq": seq,
                "kind": "new",
                "subject": item.domain,
                "item_id": item.item_id,
                "estimated_min": 5,
                "task_id": task,
                "slug": item.slug,
                "domain": item.domain,
                "action": "review",
                "reason": ["md-sim"],
                "priority": 100,
            }
        )
    store.append(
        factory.create(
            EventType.PLAN_CREATED,
            Subject.GLOBAL,
            {"date": date, "mode": "standard", "available_time_min": 40, "items": plan_items},
            item_id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"md-plan:{date}")),
            result=Result.SUCCESS,
            timestamp=f"{date}T08:05:00+08:00",
        )
    )
    for index, plan_item in enumerate(plan_items):
        item = content.items[plan_item["item_id"]]
        store.append(
            factory.create(
                EventType.REVIEW_COMPLETED,
                Subject(item.domain),
                {
                    "mode": "quiz",
                    "correct": True,
                    "grade": 4,
                    "plan_item_id": plan_item["plan_item_id"],
                    "session_id": f"md-{device}-{date}-{index}",
                },
                item_id=item.item_id,
                result=Result.SUCCESS,
                timestamp=f"{date}T{10 + index}:00:00+08:00",
            )
        )


def _merged_state(root, events):
    store = EventStore(root)
    for event in events:
        store.append(event)
    loaded = store.load_all()
    projected = Projector().project(loaded)
    content = ContentLoader(root).load()
    progress = ProgressEngine(content, projected, loaded).stats(ref_date="2026-09-06")
    planner = Planner(content=content, projected=projected).collect_candidates("2026-09-07")
    return projected.files, progress, sorted((c.slug, c.priority, tuple(c.reason)) for c in planner)


def test_multidevice_longrun_merge(repo_root, tmp_path):
    work = tmp_path / "work"
    home = tmp_path / "home"
    for root in (work, home):
        shutil.copytree(repo_root / "content", root / "content")
    content = ContentLoader(work).load()

    for day, device in ((1, "work"), (2, "home"), (3, "work"), (4, "home")):
        root = work if device == "work" else home
        _day(root, content, device, f"2026-09-0{day}", [("vocab-kaizen", "t-jp-vocab-recall")])
    # Day5 混合：A 做日语，B 做 LabVIEW
    _day(work, content, "work", "2026-09-05", [("grammar-wake-dewa-nai", "t-jp-grammar-quiz")])
    _day(home, content, "home", "2026-09-05", [("concept-vi", "t-lv-concept-selfcheck")])

    events_w = EventStore(work).load_all()
    events_h = EventStore(home).load_all()
    ab = _merged_state(tmp_path / "ab", events_w + events_h)
    ba = _merged_state(tmp_path / "ba", events_h + events_w)
    assert ab[0] == ba[0]      # identical State
    assert ab[1] == ba[1]      # identical Progress
    assert ab[2] == ba[2]      # identical Planner result
