from __future__ import annotations

from learning.review.srs import apply_review


def _apply(grade=4, ts="2026-08-29T10:00:00+00:00", ladder=None):
    return apply_review(
        None,
        item_id="i",
        domain="japanese",
        grade=grade,
        timestamp=ts,
        event_id="e1",
        ladder=ladder,
    )


def test_due_at_interval_one_day():
    state = _apply()
    assert state["due_at"] == "2026-08-30T10:00:00+00:00"


def test_utc_normalization_from_offset():
    state = _apply(ts="2026-08-29T10:00:00+08:00")
    assert state["last_review_at"] == "2026-08-29T02:00:00+00:00"
    assert state["due_at"] == "2026-08-30T02:00:00+00:00"


def test_cross_day_boundary():
    state = _apply(ts="2026-08-29T23:30:00+00:00")
    assert state["due_at"] == "2026-08-30T23:30:00+00:00"


def test_zero_interval_due_equals_review_time():
    state = _apply(ladder=[0, 1, 2])
    assert state["interval_days"] == 0
    assert state["due_at"] == "2026-08-29T10:00:00+00:00"


def test_invalid_grade_does_not_crash():
    state = _apply(grade=6)  # 越界视为 easy 分支
    assert state["interval_days"] >= 1
    state2 = _apply(grade=-1)  # 视为 again
    assert state2["state"] == "lapsed"
