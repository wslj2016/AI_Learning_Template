from __future__ import annotations

from learning.content import ContentLoader
from learning.events.model import EventType, Result, Subject
from learning.projection import Projector, StateWriter
from learning.store import EventStore


def test_labview_practice_e2e_loop(repo_root, factory, tmp_path):
    index = ContentLoader(repo_root).load()
    practice = index.items_by_slug["practice-simple-vi"]

    store = EventStore(tmp_path)
    event = factory.create(
        EventType.SKILL_PRACTICE_COMPLETED,
        Subject.LABVIEW,
        {
            "practice_item_id": practice.item_id,
            "skill_id": ["vi-basics"],
            "stage": "independent",
            "outcome": "pass",
            "self_evaluation": {"difficulty": 2, "confidence": "high", "notes": "完成相加 VI"},
            "evidence": [{"type": "vi", "path": "examples/add.vi"}],
        },
        item_id=practice.item_id,
        result=Result.SUCCESS,
    )
    store.append(event)

    projected = Projector().project(store.load_all())
    StateWriter(tmp_path / "state").write(projected)

    skill = projected.files["state/labview/skills/vi-basics.yaml"]
    assert skill["pass_count"] == 1
    assert skill["attempts"] == 1
    assert skill["last_event_id"] == event.event_id

    mastery = projected.files[f"state/labview/mastery/{practice.item_id}.yaml"]
    assert mastery["attempts"] == 1
    assert mastery["correct"] == 1
    assert mastery["last_update_event_id"] == event.event_id
    assert (tmp_path / "state/labview/skills/vi-basics.yaml").is_file()
