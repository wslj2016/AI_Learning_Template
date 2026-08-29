from __future__ import annotations

from pathlib import Path

import yaml

from learning.projection import Projector, StateWriter


def _projected(root, factory):
    from learning.events.model import EventType, Result, Subject

    event = factory.create(
        EventType.REVIEW_COMPLETED,
        Subject.JAPANESE,
        {"mode": "quiz", "correct": True, "grade": 4},
        item_id="00000000-0000-4000-8000-000000000101",
        result=Result.SUCCESS,
    )
    return Projector().project([event]), event


def test_writer_produces_human_readable_yaml(root, factory):
    projected, _ = _projected(root, factory)
    written = StateWriter(root / "state").write(projected)
    assert written
    for path in written:
        assert path.is_file()
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert isinstance(data, dict)


def test_writer_deterministic_and_no_temp_leftovers(root, factory):
    projected, _ = _projected(root, factory)
    StateWriter(root / "state").write(projected)
    before = {
        p.relative_to(root / "state"): p.read_bytes()
        for p in (root / "state").rglob("*.yaml")
    }
    assert list(root.rglob("*.tmp-*")) == []

    StateWriter(root / "state").write(projected)
    after = {
        p.relative_to(root / "state"): p.read_bytes()
        for p in (root / "state").rglob("*.yaml")
    }
    assert before == after


def test_projector_output_deterministic(factory):
    from learning.events.model import EventType, Result, Subject

    event = factory.create(
        EventType.REVIEW_COMPLETED,
        Subject.JAPANESE,
        {"mode": "quiz", "correct": True, "grade": 4},
        item_id="00000000-0000-4000-8000-000000000101",
        result=Result.SUCCESS,
    )
    projected1 = Projector().project([event])
    projected2 = Projector().project([event])
    assert projected1.files == projected2.files
