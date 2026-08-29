"""Event type / payload contract metadata (Phase 2.1: docs/event-schema.md 2.2)."""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import EventType, Result, Subject


@dataclass(frozen=True)
class PayloadContract:
    required: frozenset[str]
    optional: frozenset[str] = frozenset()
    allowed_subjects: frozenset[Subject] = frozenset(
        {Subject.JAPANESE, Subject.LABVIEW, Subject.GLOBAL}
    )
    # item_id semantics: required | optional | forbidden | plan_id
    item_id: str = "optional"
    allowed_results: frozenset[Result] = frozenset(
        {Result.SUCCESS, Result.FAILURE, Result.PARTIAL, Result.SKIPPED, Result.UNKNOWN}
    )


def _s(*values: Subject) -> frozenset[Subject]:
    return frozenset(values)


def _r(*values: Result) -> frozenset[Result]:
    return frozenset(values)


PAYLOAD_CONTRACTS: dict[EventType, PayloadContract] = {
    EventType.CONTENT_IMPORTED: PayloadContract(
        required=frozenset({"domain", "item_type", "content_version", "source"}),
        optional=frozenset({"item_id", "batch", "summary"}),
        allowed_subjects=_s(Subject.JAPANESE, Subject.LABVIEW, Subject.GLOBAL),
        item_id="optional",
        allowed_results=_r(Result.SUCCESS, Result.FAILURE),
    ),
    EventType.CHECKIN_RECORDED: PayloadContract(
        required=frozenset({"date", "slots"}),
        optional=frozenset({"note", "declared_mode"}),
        allowed_subjects=_s(Subject.GLOBAL),
        item_id="forbidden",
        allowed_results=_r(Result.SUCCESS),
    ),
    EventType.PLAN_CREATED: PayloadContract(
        required=frozenset({"date", "mode", "available_time_min", "items"}),
        optional=frozenset({"rationale", "planner_version"}),
        allowed_subjects=_s(Subject.GLOBAL),
        item_id="plan_id",
        allowed_results=_r(Result.SUCCESS),
    ),
    EventType.PLAN_REPLANNED: PayloadContract(
        required=frozenset(
            {"date", "replanned_from_event_id", "reason", "remaining_time_min"}
        ),
        optional=frozenset({"kept_items", "dropped_items", "adjusted_items", "new_mode"}),
        allowed_subjects=_s(Subject.GLOBAL),
        item_id="plan_id",
        allowed_results=_r(Result.SUCCESS),
    ),
    EventType.STUDY_SESSION_COMPLETED: PayloadContract(
        required=frozenset({"session_id", "started_at", "ended_at", "duration_min", "subject"}),
        optional=frozenset({"plan_id", "item_count", "summary"}),
        allowed_subjects=_s(Subject.JAPANESE, Subject.LABVIEW),
        item_id="session_id",
        allowed_results=_r(Result.SUCCESS, Result.PARTIAL),
    ),
    EventType.REVIEW_COMPLETED: PayloadContract(
        required=frozenset({"mode", "correct", "grade"}),
        optional=frozenset(
            {"answer", "response_ms", "content_version", "plan_item_id",
             "interval_before", "supersedes_event_id", "correction", "session_id"}
        ),
        allowed_subjects=_s(Subject.JAPANESE, Subject.LABVIEW),
        item_id="required",
        allowed_results=_r(Result.SUCCESS, Result.FAILURE, Result.PARTIAL),
    ),
    EventType.TEST_COMPLETED: PayloadContract(
        required=frozenset({"test_id", "mode", "score", "attempts"}),
        optional=frozenset({"plan_item_id", "duration_ms", "content_version", "session_id"}),
        allowed_subjects=_s(Subject.JAPANESE, Subject.LABVIEW),
        item_id="optional",
        allowed_results=_r(Result.SUCCESS, Result.PARTIAL, Result.FAILURE),
    ),
    EventType.MISTAKE_RECORDED: PayloadContract(
        required=frozenset({"item_id", "category"}),
        optional=frozenset(
            {"given_answer", "expected_answer", "source_event_id", "content_version", "note"}
        ),
        allowed_subjects=_s(Subject.JAPANESE, Subject.LABVIEW),
        item_id="required",
        allowed_results=_r(Result.SUCCESS),
    ),
    EventType.SKILL_PRACTICE_COMPLETED: PayloadContract(
        required=frozenset({"practice_item_id", "skill_id", "stage", "outcome"}),
        optional=frozenset(
            {"self_evaluation", "evidence", "duration_min", "plan_item_id", "session_id"}
        ),
        allowed_subjects=_s(Subject.LABVIEW),
        item_id="practice_item_id",
        allowed_results=_r(Result.SUCCESS, Result.PARTIAL, Result.FAILURE),
    ),
    EventType.PLAN_COMPLETED: PayloadContract(
        required=frozenset({"date", "plan_id", "status"}),
        optional=frozenset({"completion", "missed_items"}),
        allowed_subjects=_s(Subject.GLOBAL),
        item_id="plan_id",
        allowed_results=_r(Result.SUCCESS, Result.PARTIAL, Result.SKIPPED),
    ),
}


PLAN_KINDS = frozenset({"review", "new", "daily_test", "practice", "reading", "listening"})
PLAN_MODES = frozenset({"minimum", "standard", "deep"})
PLAN_STATUSES = frozenset({"done", "partial", "skipped"})
PRACTICE_STAGES = frozenset({"reproduce", "modify", "independent", "project"})
PRACTICE_OUTCOMES = frozenset({"pass", "fail", "partial"})
CHECKIN_PERIODS = frozenset({"lunch", "evening", "other"})
