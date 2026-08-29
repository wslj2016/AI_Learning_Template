from __future__ import annotations

import pytest

from learning.events.model import EventType, Result, Subject
from learning.store import EventLoader, LoadError


def test_supported_schema_version_ok(factory, root):
    event = factory.create(
        EventType.REVIEW_COMPLETED,
        Subject.JAPANESE,
        {"mode": "quiz", "correct": True, "grade": 4},
        item_id="00000000-0000-4000-8000-000000000101",
        result=Result.SUCCESS,
    )
    assert event.schema_version == 1
    from learning.store import EventStore

    EventStore(root).append(event)
    assert EventLoader(root).load_all() == [event]


def test_unsupported_schema_version_fails(tmp_path):
    path = tmp_path / "history" / "reviews"
    path.mkdir(parents=True)
    (path / "2026-08-29_080000_work-pc_00000000.yaml").write_text(
        """\
event_id: 00000000-0000-4000-8000-000000000001
event_type: review_completed
schema_version: 2
timestamp: 2026-08-29T08:00:00+08:00
device_id: work-pc
subject: japanese
item_id: 00000000-0000-4000-8000-000000000101
result: success
payload:
  mode: quiz
  correct: true
  grade: 4
""",
        encoding="utf-8",
        newline="\n",
    )
    with pytest.raises(LoadError) as exc:
        EventLoader(tmp_path).load_all()
    assert "unsupported schema_version" in "\n".join(exc.value.diagnostics)
