from __future__ import annotations

from pathlib import Path

from learning.projection import Projector
from learning.store import EventLoader


FIXTURES = Path(__file__).parent / "fixtures"


def test_replay_fixture_history_to_expected_state():
    events = EventLoader(FIXTURES).load_all()
    state = Projector().project(events)

    assert state.event_count == 8
    manifest = state.files["state/manifest.yaml"]
    assert manifest["as_of"] == "2026-08-30"
    assert manifest["active_event_count"] == 8

    daily = state.files["state/global/daily/2026-08-29.yaml"]
    assert daily["plan"]["plan_id"] == "b2c3d4e5-0000-0000-0000-000000000002"
    assert daily["executed_plan_item_ids"] == ["11111111-0000-0000-0000-000000000001"]
    assert daily["missed_plan_item_ids"] == ["22222222-0000-0000-0000-000000000002"]
    assert daily["plan_status"] == "partial"

    mastery = state.files["state/japanese/mastery/3f2a9c10-0000-0000-0000-000000000101.yaml"]
    assert mastery["attempts"] == 2
    assert mastery["incorrect"] == 1

    weakness = state.files["state/japanese/weakness/3f2a9c10-0000-0000-0000-000000000101.yaml"]
    assert weakness["categories"]["meaning"]["error_count"] == 1

    skill = state.files["state/labview/skills/vi-basics.yaml"]
    assert skill["pass_count"] == 1

    progress = state.files["state/global/progress/2026-08-29.yaml"]
    assert progress["sessions"] == 1
    assert progress["reviews"] == 2
