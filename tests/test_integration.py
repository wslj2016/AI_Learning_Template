from __future__ import annotations

import yaml

from learning.events.model import EventType, Result, Subject
from learning.projection import Projector, StateWriter


def test_full_pipeline(factory, root):
    events = [
        factory.create(
            EventType.CHECKIN_RECORDED,
            Subject.GLOBAL,
            {"date": "2026-08-29", "slots": [{"period": "lunch", "available_min": 20, "certain": True}]},
            result=Result.SUCCESS,
        ),
        factory.create(
            EventType.REVIEW_COMPLETED,
            Subject.JAPANESE,
            {"mode": "quiz", "correct": True, "grade": 4},
            item_id="00000000-0000-4000-8000-000000000101",
            result=Result.SUCCESS,
        ),
        factory.create(
            EventType.MISTAKE_RECORDED,
            Subject.JAPANESE,
            {"item_id": "00000000-0000-4000-8000-000000000102", "category": "kanji"},
            item_id="00000000-0000-4000-8000-000000000102",
            result=Result.SUCCESS,
        ),
        factory.create(
            EventType.SKILL_PRACTICE_COMPLETED,
            Subject.LABVIEW,
            {
                "practice_item_id": "00000000-0000-4000-8000-000000000201",
                "skill_id": ["vi-basics"],
                "stage": "reproduce",
                "outcome": "pass",
            },
            item_id="00000000-0000-4000-8000-000000000201",
            result=Result.SUCCESS,
        ),
    ]
    from learning.store import EventStore

    store = EventStore(root)
    for event in events:
        store.append(event)

    loaded = store.load_all()
    assert len(loaded) == 4
    projected = Projector().project(loaded)
    written = StateWriter(root / "state").write(projected)

    manifest = yaml.safe_load((root / "state" / "manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["event_count"] == 4
    assert manifest["as_of"] == "2026-08-29"
    assert any(p.name == "00000000-0000-4000-8000-000000000101.yaml" and "mastery" in str(p) for p in written)
    assert (root / "state" / "japanese" / "weakness" / "00000000-0000-4000-8000-000000000102.yaml").is_file()
    assert (root / "state" / "labview" / "skills" / "vi-basics.yaml").is_file()
