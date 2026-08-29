from __future__ import annotations

import pytest

from learning.events.model import EventType, Result, Subject
from learning.projection import Projector


ITEM = "00000000-0000-4000-8000-000000000101"
ITEM2 = "00000000-0000-4000-8000-000000000102"
SKILL_ITEM = "00000000-0000-4000-8000-000000000201"


def _review(factory, *, item=ITEM, correct=True, grade=4, ts="2026-08-29T09:00:00+08:00", mode="quiz", plan_item_id=None):
    payload = {"mode": mode, "correct": correct, "grade": grade}
    if plan_item_id:
        payload["plan_item_id"] = plan_item_id
    return factory.create(
        EventType.REVIEW_COMPLETED,
        Subject.JAPANESE,
        payload,
        item_id=item,
        result=Result.SUCCESS if correct else Result.FAILURE,
        timestamp=ts,
    )


def _test(factory, *, ts="2026-08-29T10:00:00+08:00"):
    return factory.create(
        EventType.TEST_COMPLETED,
        Subject.JAPANESE,
        {
            "test_id": "t1",
            "mode": "quiz",
            "score": {"total": 2, "correct": 1, "incorrect": 1, "skipped": 0},
            "attempts": [
                {"item_id": ITEM, "correct": True, "grade": 4},
                {"item_id": ITEM2, "correct": False, "grade": 1},
            ],
        },
        result=Result.PARTIAL,
        timestamp=ts,
    )


def _practice(factory, *, item=SKILL_ITEM, outcome="pass", ts="2026-08-30T20:00:00+08:00"):
    return factory.create(
        EventType.SKILL_PRACTICE_COMPLETED,
        Subject.LABVIEW,
        {
            "practice_item_id": item,
            "skill_id": ["vi-basics"],
            "stage": "reproduce",
            "outcome": outcome,
        },
        item_id=item,
        result=Result.SUCCESS if outcome == "pass" else Result.FAILURE,
        timestamp=ts,
    )


def test_mastery_promotion_and_demotion(factory):
    events = [
        _review(factory, ts=f"2026-08-29T09:0{i}:00+08:00") for i in range(5)
    ]
    state = Projector().project(events)
    mastery = state.files[f"state/japanese/mastery/{ITEM}.yaml"]
    assert mastery["mastery_level"] == "familiar"
    assert mastery["attempts"] == 5
    assert mastery["recent_correct_rate"] == 1.0

    events.append(_review(factory, correct=False, grade=1, ts="2026-08-29T10:00:00+08:00"))
    state = Projector().project(events)
    mastery = state.files[f"state/japanese/mastery/{ITEM}.yaml"]
    assert mastery["mastery_level"] == "learning"
    assert mastery["incorrect"] == 1
    assert mastery["consecutive_correct"] == 0
    assert mastery["last_update_event_id"] == events[-1].event_id


def test_mastery_mastered_after_ten_spaced_successes(factory):
    events = [
        _review(factory, mode="review", ts=f"2026-08-29T09:{i:02d}:00+08:00") for i in range(10)
    ]
    state = Projector().project(events)
    mastery = state.files[f"state/japanese/mastery/{ITEM}.yaml"]
    assert mastery["mastery_level"] == "mastered"


def test_review_simple_ladder(factory):
    events = [
        _review(factory, ts="2026-08-29T09:00:00+08:00"),
        _review(factory, ts="2026-08-29T10:00:00+08:00"),
        _review(factory, correct=False, grade=1, ts="2026-08-29T11:00:00+08:00"),
    ]
    state = Projector().project(events)
    review = state.files[f"state/japanese/reviews/{ITEM}.yaml"]
    assert review["state"] == "lapsed"
    assert review["lapses"] == 1
    assert review["repetitions"] == 0
    assert review["interval_days"] == 1
    assert review["due_at"].startswith("2026-08-30")
    assert review["srs_algorithm"] == "simple_ladder"


def test_weakness_from_wrong_reviews(factory):
    events = [
        _review(factory, correct=False, grade=1, ts=f"2026-08-29T1{i}:00:00+08:00")
        for i in range(2, 7)
    ]
    state = Projector().project(events)
    weakness = state.files[f"state/japanese/weakness/{ITEM}.yaml"]
    assert weakness["weakness_level"] == "high"
    assert weakness["error_count"] == 5
    assert weakness["last_error_event_id"] == events[-1].event_id


def test_daily_state_plan_execution_and_missed(factory):
    plan_id = "aaaaaaaa-0000-4000-8000-000000000001"
    plan = factory.create(
        EventType.PLAN_CREATED,
        Subject.GLOBAL,
        {
            "date": "2026-08-29",
            "mode": "standard",
            "available_time_min": 70,
            "items": [
                {
                    "plan_item_id": "11111111-0000-4000-8000-000000000001",
                    "seq": 1,
                    "kind": "review",
                    "subject": "japanese",
                    "item_id": ITEM,
                    "estimated_min": 5,
                },
                {
                    "plan_item_id": "22222222-0000-4000-8000-000000000002",
                    "seq": 2,
                    "kind": "practice",
                    "subject": "labview",
                    "item_id": SKILL_ITEM,
                    "estimated_min": 20,
                },
            ],
        },
        item_id=plan_id,
        result=Result.SUCCESS,
        timestamp="2026-08-29T08:10:00+08:00",
    )
    checkin = factory.create(
        EventType.CHECKIN_RECORDED,
        Subject.GLOBAL,
        {"date": "2026-08-29", "slots": [{"period": "lunch", "available_min": 20, "certain": True}]},
        result=Result.SUCCESS,
        timestamp="2026-08-29T08:00:00+08:00",
    )
    executed = _review(factory, plan_item_id="11111111-0000-4000-8000-000000000001", ts="2026-08-29T12:30:00+08:00")
    completed = factory.create(
        EventType.PLAN_COMPLETED,
        Subject.GLOBAL,
        {
            "date": "2026-08-29",
            "plan_id": plan_id,
            "status": "partial",
            "completion": {"planned_count": 2, "completed_count": 1, "skipped_count": 1, "duration_min": 40},
        },
        item_id=plan_id,
        result=Result.PARTIAL,
        timestamp="2026-08-29T20:30:00+08:00",
    )
    state = Projector().project([checkin, plan, executed, completed])
    daily = state.files["state/global/daily/2026-08-29.yaml"]
    assert daily["checkin"]["slots"][0]["period"] == "lunch"
    assert daily["plan"]["plan_id"] == plan_id
    assert daily["plan"]["version_event_id"] == plan.event_id
    assert daily["executed_plan_item_ids"] == ["11111111-0000-4000-8000-000000000001"]
    assert daily["missed_plan_item_ids"] == ["22222222-0000-4000-8000-000000000002"]
    assert daily["plan_status"] == "partial"


def test_replan_updates_plan_version(factory):
    plan_id = "aaaaaaaa-0000-4000-8000-000000000001"
    plan = factory.create(
        EventType.PLAN_CREATED,
        Subject.GLOBAL,
        {
            "date": "2026-08-29",
            "mode": "standard",
            "available_time_min": 70,
            "items": [{"plan_item_id": "11111111-0000-4000-8000-000000000001", "seq": 1, "kind": "review", "subject": "japanese", "item_id": ITEM, "estimated_min": 5}],
        },
        item_id=plan_id,
        result=Result.SUCCESS,
        timestamp="2026-08-29T08:10:00+08:00",
    )
    replan = factory.create(
        EventType.PLAN_REPLANNED,
        Subject.GLOBAL,
        {
            "date": "2026-08-29",
            "replanned_from_event_id": plan.event_id,
            "reason": "overtime",
            "remaining_time_min": 20,
            "new_mode": "minimum",
            "kept_items": [{"plan_item_id": "11111111-0000-4000-8000-000000000001", "seq": 1, "kind": "review", "subject": "japanese", "item_id": ITEM, "estimated_min": 5}],
        },
        item_id=plan_id,
        result=Result.SUCCESS,
        timestamp="2026-08-29T17:00:00+08:00",
    )
    state = Projector().project([plan, replan])
    daily = state.files["state/global/daily/2026-08-29.yaml"]
    assert daily["plan"]["version_event_id"] == replan.event_id
    assert daily["plan"]["mode"] == "minimum"
    assert len(daily["replans"]) == 1
    assert daily["replans"][0]["reason"] == "overtime"


def test_progress_counts(factory):
    events = [
        _review(factory, ts="2026-08-29T09:00:00+08:00"),
        _test(factory, ts="2026-08-29T10:00:00+08:00"),
        _practice(factory, ts="2026-08-30T20:00:00+08:00"),
    ]
    session = factory.create(
        EventType.STUDY_SESSION_COMPLETED,
        Subject.JAPANESE,
        {
            "session_id": "bbbbbbbb-0000-4000-8000-000000000001",
            "started_at": "2026-08-29T09:00:00+08:00",
            "ended_at": "2026-08-29T09:35:00+08:00",
            "duration_min": 35,
            "subject": "japanese",
        },
        item_id="bbbbbbbb-0000-4000-8000-000000000001",
        result=Result.SUCCESS,
        timestamp="2026-08-29T09:35:00+08:00",
    )
    state = Projector().project([*events, session])
    progress = state.files["state/global/progress/2026-08-29.yaml"]
    assert progress["sessions"] == 1
    assert progress["reviews"] == 1
    assert progress["tests"] == 1
    assert progress["correct"] == 2  # 1 review + 1 test attempt
    assert progress["incorrect"] == 1
    assert progress["duration_min"] == 35


def test_skill_state(factory):
    events = [
        _practice(factory, ts="2026-08-30T20:00:00+08:00"),
        _practice(factory, ts="2026-08-30T21:00:00+08:00"),
        _practice(factory, ts="2026-08-30T22:00:00+08:00"),
    ]
    state = Projector().project(events)
    skill = state.files["state/labview/skills/vi-basics.yaml"]
    assert skill["mastery_level"] == "familiar"
    assert skill["attempts"] == 3
    assert skill["pass_count"] == 3

    state = Projector().project([*events, _practice(factory, outcome="fail", ts="2026-08-31T20:00:00+08:00")])
    skill = state.files["state/labview/skills/vi-basics.yaml"]
    assert skill["mastery_level"] == "learning"
    assert skill["fail_count"] == 1


def test_superseded_event_ignored(factory):
    original = _review(factory, correct=False, grade=1, ts="2026-08-29T09:00:00+08:00")
    correction = _review(
        factory,
        correct=True,
        grade=4,
        ts="2026-08-29T09:05:00+08:00",
    )
    correction = factory.create(
        EventType.REVIEW_COMPLETED,
        Subject.JAPANESE,
        {
            "mode": "quiz",
            "correct": True,
            "grade": 4,
            "supersedes_event_id": original.event_id,
            "correction": True,
        },
        item_id=ITEM,
        result=Result.SUCCESS,
        timestamp="2026-08-29T09:05:00+08:00",
    )
    state = Projector().project([original, correction])
    mastery = state.files[f"state/japanese/mastery/{ITEM}.yaml"]
    assert mastery["incorrect"] == 0
    assert mastery["correct"] == 1
