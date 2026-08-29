"""State models produced by the projector (docs/state-projection.md §3)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class MasteryState:
    item_id: str
    mastery_level: str = "new"  # new | learning | familiar | mastered
    attempts: int = 0
    correct: int = 0
    incorrect: int = 0
    recent_correct_rate: float = 0.0
    consecutive_correct: int = 0
    familiar_success_reviews: int = 0
    last_result: str | None = None
    last_review_at: str | None = None
    last_update_event_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "mastery_level": self.mastery_level,
            "attempts": self.attempts,
            "correct": self.correct,
            "incorrect": self.incorrect,
            "recent_correct_rate": round(self.recent_correct_rate, 2),
            "consecutive_correct": self.consecutive_correct,
            "familiar_success_reviews": self.familiar_success_reviews,
            "last_result": self.last_result,
            "last_review_at": self.last_review_at,
            "last_update_event_id": self.last_update_event_id,
        }


@dataclass
class ReviewState:
    item_id: str
    domain: str | None = None
    state: str = "learning"  # new | learning | review | lapsed
    due_at: str | None = None
    interval_days: int = 0
    ease_factor: float = 2.5
    repetitions: int = 0
    lapses: int = 0
    srs_algorithm: str = "simple_ladder"
    srs_params: dict[str, Any] = field(default_factory=lambda: {"ladder": [1, 2, 4, 7, 15, 30, 60]})
    last_review_event_id: str | None = None
    first_review_at: str | None = None
    last_review_at: str | None = None
    last_grade: int | None = None
    total_reviews: int = 0
    total_correct: int = 0
    total_incorrect: int = 0
    consecutive_correct: int = 0
    consecutive_incorrect: int = 0
    next_review_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "domain": self.domain,
            "state": self.state,
            "due_at": self.due_at,
            "interval_days": self.interval_days,
            "ease_factor": self.ease_factor,
            "repetitions": self.repetitions,
            "lapses": self.lapses,
            "srs_algorithm": self.srs_algorithm,
            "srs_params": self.srs_params,
            "last_review_event_id": self.last_review_event_id,
            "first_review_at": self.first_review_at,
            "last_review_at": self.last_review_at,
            "last_grade": self.last_grade,
            "total_reviews": self.total_reviews,
            "total_correct": self.total_correct,
            "total_incorrect": self.total_incorrect,
            "consecutive_correct": self.consecutive_correct,
            "consecutive_incorrect": self.consecutive_incorrect,
            "next_review_reason": self.next_review_reason,
        }


@dataclass
class CategoryWeakness:
    category: str
    error_count: int = 0
    recent_errors: int = 0
    recent_window: int = 5
    recent_error_rate: float = 0.0
    last_error_at: str | None = None
    last_error_event_id: str | None = None
    weakness_level: str = "low"  # low | medium | high

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "error_count": self.error_count,
            "recent_error_rate": round(self.recent_error_rate, 2),
            "last_error_at": self.last_error_at,
            "last_error_event_id": self.last_error_event_id,
            "weakness_level": self.weakness_level,
        }


@dataclass
class WeaknessState:
    item_id: str
    subject: str
    categories: dict[str, CategoryWeakness] = field(default_factory=dict)
    error_count: int = 0
    recent_errors: int = 0
    recent_error_rate: float = 0.0
    last_error_at: str | None = None
    last_error_event_id: str | None = None
    weakness_level: str = "low"

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "subject": self.subject,
            "error_count": self.error_count,
            "recent_error_rate": round(self.recent_error_rate, 2),
            "last_error_at": self.last_error_at,
            "last_error_event_id": self.last_error_event_id,
            "weakness_level": self.weakness_level,
            "categories": {
                cat: cw.to_dict() for cat, cw in sorted(self.categories.items())
            },
        }


@dataclass
class DailyState:
    date: str
    checkin: dict[str, Any] | None = None
    plan: dict[str, Any] | None = None
    replans: list[dict[str, Any]] = field(default_factory=list)
    plan_status: str | None = None
    plan_completion: dict[str, Any] | None = None
    executed_plan_item_ids: list[str] = field(default_factory=list)
    missed_plan_item_ids: list[str] = field(default_factory=list)
    tests: dict[str, Any] = field(default_factory=lambda: {"count": 0, "correct": 0, "incorrect": 0})

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.date,
            "checkin": self.checkin,
            "plan": self.plan,
            "replans": self.replans,
            "plan_status": self.plan_status,
            "plan_completion": self.plan_completion,
            "executed_plan_item_ids": sorted(self.executed_plan_item_ids),
            "missed_plan_item_ids": sorted(self.missed_plan_item_ids),
            "tests": self.tests,
        }


@dataclass
class LearningProgress:
    date: str
    sessions: int = 0
    reviews: int = 0
    tests: int = 0
    practices: int = 0
    correct: int = 0
    incorrect: int = 0
    duration_min: int = 0
    plan_status: str | None = None
    completed_plan_items: int = 0
    skipped_plan_items: int = 0
    backlog_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.date,
            "sessions": self.sessions,
            "reviews": self.reviews,
            "tests": self.tests,
            "practices": self.practices,
            "correct": self.correct,
            "incorrect": self.incorrect,
            "duration_min": self.duration_min,
            "plan_status": self.plan_status,
            "completed_plan_items": self.completed_plan_items,
            "skipped_plan_items": self.skipped_plan_items,
            "backlog_count": self.backlog_count,
        }


@dataclass
class SkillState:
    skill_id: str
    attempts: int = 0
    pass_count: int = 0
    fail_count: int = 0
    partial_count: int = 0
    last_outcome: str | None = None
    last_practice_at: str | None = None
    last_event_id: str | None = None
    mastery_level: str = "new"  # new | learning | familiar

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "attempts": self.attempts,
            "pass_count": self.pass_count,
            "fail_count": self.fail_count,
            "partial_count": self.partial_count,
            "last_outcome": self.last_outcome,
            "last_practice_at": self.last_practice_at,
            "last_event_id": self.last_event_id,
            "mastery_level": self.mastery_level,
        }
