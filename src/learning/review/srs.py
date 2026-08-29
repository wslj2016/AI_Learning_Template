"""First-generation SRS: SimpleSRS (deterministic, explainable, replaceable).

Compatibility: Phase 2.2 `review_completed` uses grade 0..5 with grade >= 3
meaning success. We keep that range and formalize grade semantics:

- grade 0..1  -> Again   (错误/不稳定): lapse, interval 重置, state=lapsed
- grade 2    -> Hard    (答对但困难): 兼容 Phase 2.2 的 0-5 量表，grade<3 视为
                需要再次学习：软重置（interval=1, state=learning, ease 下降），
                不增加 lapse、不进入 lapsed
- grade 3..4 -> Good    (正常正确): 阶梯正常增长
- grade 5    -> Easy    (非常容易): 阶梯跳一级, ease 上升

Interval ladder (Phase 2.2 default, kept): [1, 2, 4, 7, 15, 30, 60] days.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone


DEFAULT_LADDER = [1, 2, 4, 7, 15, 30, 60]
SRS_ALGORITHM = "simple_ladder"

MIN_EASE = 1.3
MAX_EASE = 3.0
GRADE_AGAIN_MAX = 1
GRADE_HARD = 2
GRADE_GOOD_MIN = 3
GRADE_EASY = 5


def grade_success(grade: int) -> bool:
    return grade >= GRADE_GOOD_MIN


def grade_label(grade: int) -> str:
    if grade <= GRADE_AGAIN_MAX:
        return "again"
    if grade == GRADE_HARD:
        return "hard"
    if grade == GRADE_EASY:
        return "easy"
    return "good"


def _clamp_ease(ease: float) -> float:
    return round(max(MIN_EASE, min(MAX_EASE, ease)), 2)


def apply_review(
    state: dict | None,
    *,
    item_id: str,
    domain: str,
    grade: int,
    timestamp: str,
    event_id: str,
    ladder: list[int] | None = None,
) -> dict:
    """Apply one review grade to a review state dict and return the new state.

    `timestamp` must be UTC-normalized ISO 8601 (event fact); `due_at` is derived
    as timestamp + interval days. Pure and deterministic.
    """
    ladder = list(ladder or DEFAULT_LADDER)
    prev = state or {}

    total_reviews = int(prev.get("total_reviews", 0)) + 1
    lapses = int(prev.get("lapses", 0))
    repetitions = int(prev.get("repetitions", 0))
    ease = float(prev.get("ease_factor", 2.5))
    state_name = prev.get("state", "new")
    consecutive_correct = int(prev.get("consecutive_correct", 0))
    consecutive_incorrect = int(prev.get("consecutive_incorrect", 0))
    total_correct = int(prev.get("total_correct", 0))
    total_incorrect = int(prev.get("total_incorrect", 0))
    first_review_at = prev.get("first_review_at")
    event_dt = datetime.fromisoformat(timestamp)
    if event_dt.tzinfo is None:
        event_dt = event_dt.replace(tzinfo=timezone.utc)
    event_dt = event_dt.astimezone(timezone.utc)

    success = grade >= GRADE_GOOD_MIN
    if grade == GRADE_HARD:
        # Hard：软重置（不视为 lapse，也不推进阶梯）
        repetitions = 0
        consecutive_correct = 0
        consecutive_incorrect += 1
        state_name = "learning"
        interval = 1
        ease = _clamp_ease(ease - 0.1)
        reason = "hard_reset"
        total_reviews += 1
    elif success:
        total_correct += 1
        consecutive_correct += 1
        consecutive_incorrect = 0
        if state_name in ("new", "lapsed"):
            state_name = "learning"
            repetitions = 1
        else:
            repetitions += 1
            if state_name == "learning" and repetitions >= 2:
                state_name = "review"

        if grade >= GRADE_EASY:
            index = repetitions
            ease = _clamp_ease(ease + 0.1)
        else:
            index = repetitions - 1
        if not prev or prev.get("state") == "new":
            reason = "first_review"
        elif prev.get("state") == "lapsed":
            reason = "recovery"
        else:
            reason = "scheduled"
        interval = ladder[min(index, len(ladder) - 1)]
    else:
        total_incorrect += 1
        lapses += 1
        repetitions = 0
        consecutive_correct = 0
        consecutive_incorrect += 1
        state_name = "lapsed"
        interval = 1
        ease = _clamp_ease(ease - 0.2)
        reason = "lapsed_recovery"

    if first_review_at is None:
        first_review_at = event_dt.isoformat(timespec="seconds")
    due_at = (event_dt + timedelta(days=interval)).isoformat(timespec="seconds")

    return {
        "item_id": item_id,
        "domain": domain,
        "state": state_name,
        "due_at": due_at,
        "interval_days": interval,
        "ease_factor": ease,
        "repetitions": repetitions,
        "lapses": lapses,
        "srs_algorithm": SRS_ALGORITHM,
        "srs_params": {"ladder": ladder},
        "last_review_event_id": event_id,
        "first_review_at": first_review_at,
        "last_review_at": event_dt.isoformat(timespec="seconds"),
        "last_grade": grade,
        "total_reviews": total_reviews,
        "total_correct": total_correct,
        "total_incorrect": total_incorrect,
        "consecutive_correct": consecutive_correct,
        "consecutive_incorrect": consecutive_incorrect,
        "next_review_reason": reason,
    }
