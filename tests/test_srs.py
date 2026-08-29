from __future__ import annotations

from learning.review.srs import DEFAULT_LADDER, apply_review, grade_label, grade_success


TS = "2026-08-29T10:00:00+00:00"


def _apply(grade, state=None, ts=TS, event_id="e1"):
    return apply_review(
        state,
        item_id="item-1",
        domain="japanese",
        grade=grade,
        timestamp=ts,
        event_id=event_id,
    )


def test_first_success():
    state = _apply(4)
    assert state["state"] == "learning"
    assert state["repetitions"] == 1
    assert state["interval_days"] == 1
    assert state["due_at"] == "2026-08-30T10:00:00+00:00"
    assert state["total_reviews"] == 1
    assert state["total_correct"] == 1
    assert state["first_review_at"] == state["last_review_at"]
    assert state["next_review_reason"] == "first_review"
    assert state["ease_factor"] == 2.5


def test_interval_ladder_progression():
    s1 = _apply(4)
    s2 = _apply(4, s1, ts="2026-08-30T10:00:00+00:00", event_id="e2")
    assert s2["repetitions"] == 2
    assert s2["interval_days"] == 2
    assert s2["state"] == "review"
    s3 = _apply(4, s2, ts="2026-09-01T10:00:00+00:00", event_id="e3")
    assert s3["repetitions"] == 3
    assert s3["interval_days"] == 4
    assert s3["state"] == "review"


def test_ladder_caps_at_max():
    state = None
    ts = "2026-08-01T10:00:00+00:00"
    for i in range(12):
        state = apply_review(
            state, item_id="i", domain="japanese", grade=4, timestamp=ts, event_id=f"e{i}"
        )
        ts = state["due_at"]
    assert state["interval_days"] == DEFAULT_LADDER[-1]


def test_again_resets_and_lapses():
    s1 = _apply(4)
    s2 = _apply(4, s1, ts="2026-08-30T10:00:00+00:00", event_id="e2")
    s3 = _apply(1, s2, ts="2026-09-01T10:00:00+00:00", event_id="e3")
    assert s3["state"] == "lapsed"
    assert s3["lapses"] == 1
    assert s3["repetitions"] == 0
    assert s3["interval_days"] == 1
    assert s3["consecutive_correct"] == 0
    assert s3["consecutive_incorrect"] == 1
    assert s3["ease_factor"] == 2.3
    assert s3["next_review_reason"] == "lapsed_recovery"


def test_hard_grows_slowly():
    s1 = _apply(2)
    assert s1["state"] == "learning"
    assert s1["interval_days"] == 1
    assert s1["repetitions"] == 0
    assert s1["lapses"] == 0
    assert s1["ease_factor"] == 2.4
    assert s1["next_review_reason"] == "hard_reset"
    s2 = _apply(4, s1, ts="2026-08-30T10:00:00+00:00", event_id="e2")
    assert s2["repetitions"] == 1
    assert s2["state"] == "learning"
    assert s2["interval_days"] == 1  # 小幅增长：重复上一阶梯
    assert s2["ease_factor"] == 2.4


def test_easy_skips_ladder_step():
    s1 = _apply(5)
    assert s1["interval_days"] == 2  # 跳一级：repetitions=1 -> ladder[1]
    assert s1["ease_factor"] == 2.6


def test_recovery_after_lapse():
    lapsed = _apply(1)
    recovered = _apply(4, lapsed, ts="2026-08-30T10:00:00+00:00", event_id="e2")
    assert recovered["state"] == "learning"
    assert recovered["repetitions"] == 1
    assert recovered["interval_days"] == 1
    assert recovered["next_review_reason"] == "recovery"
    stable = _apply(4, recovered, ts="2026-08-31T10:00:00+00:00", event_id="e3")
    assert stable["state"] == "review"
    assert stable["interval_days"] == 2


def test_grade_helpers():
    assert grade_success(0) is False
    assert grade_success(1) is False
    assert grade_success(2) is False  # 兼容 Phase 2.2：grade < 3 视为需要再次学习
    assert grade_success(5) is True
    assert grade_label(0) == "again"
    assert grade_label(1) == "again"
    assert grade_label(2) == "hard"
    assert grade_label(4) == "good"
    assert grade_label(5) == "easy"


def test_apply_is_deterministic():
    a = _apply(3)
    b = _apply(3)
    assert a == b
