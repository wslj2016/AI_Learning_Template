"""Deterministic projector framework (docs/state-projection.md)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from ..events.model import Event, EventType, Subject
from ..review.srs import apply_review
from .ordering import sort_events
from .states import (
    CategoryWeakness,
    DailyState,
    LearningProgress,
    MasteryState,
    ReviewState,
    SkillState,
    WeaknessState,
)


PROJECTOR_VERSION = "1.0"
DEFAULT_LADDER = [1, 2, 4, 7, 15, 30, 60]


@dataclass
class ProjectedState:
    """Deterministic projection output: relative path -> serializable dict."""

    files: dict[str, dict[str, Any]] = field(default_factory=dict)
    event_count: int = 0
    as_of: str | None = None


class Projector:
    """Replays the full event stream from an empty state (idempotent)."""

    def __init__(self, ladder: list[int] | None = None):
        self.ladder = list(ladder or DEFAULT_LADDER)
        self._mastery: dict[str, MasteryState] = {}
        self._reviews: dict[str, ReviewState] = {}
        self._weakness: dict[str, WeaknessState] = {}
        self._daily_by_date: dict[str, DailyState] = {}
        self._progress_by_date: dict[str, LearningProgress] = {}
        self._skills: dict[str, SkillState] = {}
        self._mastery_order: dict[str, Subject] = {}
        self._executed_plan_item_ids: set[str] = set()

    def project(self, events: list[Event]) -> ProjectedState:
        self._reset()
        ordered = sort_events(events)
        superseded = {
            e.payload["supersedes_event_id"]
            for e in ordered
            if isinstance(e.payload.get("supersedes_event_id"), str)
        }
        active = [e for e in ordered if e.event_id not in superseded]

        for event in active:
            self._apply(event)
        self._finalize()

        files: dict[str, dict[str, Any]] = {}
        for item_id, state in sorted(self._mastery.items()):
            subject = self._mastery_order[item_id].value
            files[f"state/{subject}/mastery/{item_id}.yaml"] = state.to_dict()
        for item_id, state in sorted(self._reviews.items()):
            subject = self._mastery_order[item_id].value
            files[f"state/{subject}/reviews/{item_id}.yaml"] = state.to_dict()
        for item_id, state in sorted(self._weakness.items()):
            files[f"state/{state.subject}/weakness/{item_id}.yaml"] = state.to_dict()
        for date, state in sorted(self._daily_by_date.items()):
            files[f"state/global/daily/{date}.yaml"] = state.to_dict()
        for date, state in sorted(self._progress_by_date.items()):
            files[f"state/global/progress/{date}.yaml"] = state.to_dict()
        for skill_id, state in sorted(self._skills.items()):
            files[f"state/labview/skills/{skill_id}.yaml"] = state.to_dict()

        as_of = max((e.timestamp[:10] for e in ordered), default=None)
        manifest = {
            "projector_version": PROJECTOR_VERSION,
            "event_count": len(ordered),
            "active_event_count": len(active),
            "as_of": as_of,
            "generated_from": "history",
        }
        files["state/manifest.yaml"] = manifest
        return ProjectedState(
            files=files, event_count=len(ordered), as_of=as_of
        )

    def _reset(self) -> None:
        self._mastery = {}
        self._reviews = {}
        self._weakness = {}
        self._daily_by_date = {}
        self._progress_by_date = {}
        self._skills = {}
        self._mastery_order = {}
        self._executed_plan_item_ids = set()

    # ------------------------------------------------------------------ apply
    def _apply(self, event: Event) -> None:
        if event.event_type == EventType.REVIEW_COMPLETED:
            self._on_review(event)
        elif event.event_type == EventType.TEST_COMPLETED:
            self._on_test(event)
        elif event.event_type == EventType.MISTAKE_RECORDED:
            self._on_mistake(event)
        elif event.event_type == EventType.SKILL_PRACTICE_COMPLETED:
            self._on_skill_practice(event)
        elif event.event_type == EventType.CHECKIN_RECORDED:
            self._daily(event).checkin = event.payload
        elif event.event_type == EventType.PLAN_CREATED:
            self._on_plan_created(event)
        elif event.event_type == EventType.PLAN_REPLANNED:
            self._on_plan_replanned(event)
        elif event.event_type == EventType.PLAN_COMPLETED:
            self._on_plan_completed(event)
        elif event.event_type == EventType.STUDY_SESSION_COMPLETED:
            self._on_session(event)

    def _on_review(self, event: Event) -> None:
        item_id = event.item_id
        assert item_id is not None
        self._mastery_order.setdefault(item_id, event.subject)
        correct = bool(event.payload["correct"])
        category = str(event.payload.get("category") or "general")
        self._update_mastery(item_id, correct, event, mode=event.payload.get("mode"))
        self._update_review(item_id, event.subject, int(event.payload["grade"]), event)
        if not correct:
            self._update_weakness(item_id, event.subject, category, event)
        self._progress(event).reviews += 1
        self._progress(event).correct += 1 if correct else 0
        self._progress(event).incorrect += 0 if correct else 1
        self._mark_plan_item_executed(event)

    def _on_test(self, event: Event) -> None:
        date = event.timestamp[:10]
        daily = self._daily(event)
        daily.tests["count"] += 1
        progress = self._progress(event)
        progress.tests += 1
        for attempt in event.payload["attempts"]:
            item_id = attempt["item_id"]
            correct = bool(attempt.get("correct", False))
            category = str(attempt.get("category") or "general")
            grade = int(attempt.get("grade", 4 if correct else 1))
            self._mastery_order.setdefault(item_id, event.subject)
            self._update_mastery(item_id, correct, event, mode=attempt.get("mode"))
            self._update_review(item_id, event.subject, grade, event)
            if not correct:
                self._update_weakness(item_id, event.subject, category, event)
            daily.tests["correct"] += 1 if correct else 0
            daily.tests["incorrect"] += 0 if correct else 1
            progress.correct += 1 if correct else 0
            progress.incorrect += 0 if correct else 1
        self._mark_plan_item_executed(event)

    def _on_mistake(self, event: Event) -> None:
        item_id = event.item_id
        assert item_id is not None
        category = str(event.payload["category"])
        self._mastery_order.setdefault(item_id, event.subject)
        self._update_weakness(item_id, event.subject, category, event)

    def _on_skill_practice(self, event: Event) -> None:
        item_id = event.item_id
        assert item_id is not None
        outcome = event.payload["outcome"]
        self._mastery_order.setdefault(item_id, event.subject)
        correct = outcome == "pass"
        incorrect = outcome == "fail"
        partial = outcome == "partial"
        if not partial:
            self._update_mastery(item_id, correct, event, mode="practice")
        else:
            mastery = self._mastery.setdefault(
                item_id, MasteryState(item_id=item_id)
            )
            mastery.attempts += 1
            mastery.last_result = "partial"
            mastery.last_review_at = event.timestamp
            mastery.last_update_event_id = event.event_id
        for skill_id in event.payload["skill_id"]:
            skill = self._skills.setdefault(skill_id, SkillState(skill_id=skill_id))
            skill.attempts += 1
            skill.pass_count += 1 if outcome == "pass" else 0
            skill.fail_count += 1 if outcome == "fail" else 0
            skill.partial_count += 1 if outcome == "partial" else 0
            skill.last_outcome = outcome
            skill.last_practice_at = event.timestamp
            skill.last_event_id = event.event_id
            if outcome == "fail":
                skill.mastery_level = "learning"
            else:
                if skill.mastery_level == "new":
                    skill.mastery_level = "learning"
                if skill.attempts >= 3 and skill.fail_count == 0:
                    skill.mastery_level = "familiar"
        progress = self._progress(event)
        progress.practices += 1
        progress.correct += 1 if correct else 0
        progress.incorrect += 1 if incorrect else 0
        self._mark_plan_item_executed(event)

    def _on_plan_created(self, event: Event) -> None:
        daily = self._daily(event)
        daily.plan = {
            "plan_id": event.item_id,
            "version_event_id": event.event_id,
            "mode": event.payload["mode"],
            "available_time_min": event.payload["available_time_min"],
            "items": event.payload["items"],
            "rationale": event.payload.get("rationale"),
        }

    def _on_plan_replanned(self, event: Event) -> None:
        daily = self._daily(event)
        replan = {
            "version_event_id": event.event_id,
            "replanned_from_event_id": event.payload["replanned_from_event_id"],
            "reason": event.payload["reason"],
            "remaining_time_min": event.payload["remaining_time_min"],
            "new_mode": event.payload.get("new_mode"),
            "kept_items": event.payload.get("kept_items"),
            "dropped_items": event.payload.get("dropped_items"),
            "adjusted_items": event.payload.get("adjusted_items"),
        }
        daily.replans.append(replan)
        if daily.plan is not None:
            daily.plan = dict(daily.plan)
            daily.plan["version_event_id"] = event.event_id
            daily.plan["replanned_from_event_id"] = event.payload["replanned_from_event_id"]
            if event.payload.get("new_mode"):
                daily.plan["mode"] = event.payload["new_mode"]
            if event.payload.get("kept_items") is not None:
                daily.plan["items"] = event.payload["kept_items"]
        else:
            daily.plan = {
                "plan_id": event.item_id,
                "version_event_id": event.event_id,
                "replanned_from_event_id": event.payload["replanned_from_event_id"],
                "reason": event.payload["reason"],
                "remaining_time_min": event.payload["remaining_time_min"],
                "items": event.payload.get("kept_items") or [],
            }

    def _on_plan_completed(self, event: Event) -> None:
        daily = self._daily(event)
        daily.plan_status = event.payload["status"]
        daily.plan_completion = event.payload.get("completion")
        progress = self._progress(event)
        progress.plan_status = event.payload["status"]
        completion = event.payload.get("completion") or {}
        progress.completed_plan_items = int(completion.get("completed_count", 0))
        progress.skipped_plan_items = int(completion.get("skipped_count", 0))

    def _on_session(self, event: Event) -> None:
        progress = self._progress(event)
        progress.sessions += 1
        progress.duration_min += int(event.payload["duration_min"])

    # ------------------------------------------------------------- sub-updates
    def _update_mastery(
        self,
        item_id: str,
        correct: bool,
        event: Event,
        *,
        mode: str | None = None,
    ) -> None:
        mastery = self._mastery.setdefault(item_id, MasteryState(item_id=item_id))
        mastery.attempts += 1
        mastery.last_result = "success" if correct else "failure"
        mastery.last_review_at = event.timestamp
        mastery.last_update_event_id = event.event_id

        if mastery.mastery_level == "new":
            mastery.mastery_level = "learning"

        if correct:
            mastery.correct += 1
            mastery.consecutive_correct += 1
            self._push_recent(mastery, 1)
            if mastery.mastery_level == "familiar" and mode in ("review", "quiz", None):
                mastery.familiar_success_reviews += 1
            if (
                mastery.consecutive_correct >= 10
                and mastery.recent_correct_rate >= 0.9
                and mastery.familiar_success_reviews >= 2
            ):
                mastery.mastery_level = "mastered"
            elif (
                mastery.recent_correct_rate >= 0.9
                and mastery.consecutive_correct >= 5
            ):
                mastery.mastery_level = "familiar"
        else:
            mastery.incorrect += 1
            mastery.consecutive_correct = 0
            mastery.familiar_success_reviews = 0
            self._push_recent(mastery, 0)
            if mastery.mastery_level == "mastered":
                mastery.mastery_level = "familiar"
            elif mastery.mastery_level == "familiar":
                mastery.mastery_level = "learning"

    @staticmethod
    def _push_recent(mastery: MasteryState, value: int) -> None:
        recent: deque[int] = getattr(mastery, "_recent", deque(maxlen=10))
        recent.append(value)
        setattr(mastery, "_recent", recent)
        mastery.recent_correct_rate = sum(recent) / len(recent)

    def _update_review(self, item_id: str, subject: Subject, grade: int, event: Event) -> None:
        """Formalized SimpleSRS update (docs/review-system.md)."""
        current = self._reviews.get(item_id)
        event_dt = datetime.fromisoformat(event.timestamp).astimezone(timezone.utc)
        new_state = apply_review(
            current.to_dict() if current else None,
            item_id=item_id,
            domain=subject.value,
            grade=grade,
            timestamp=event_dt.isoformat(timespec="seconds"),
            event_id=event.event_id,
            ladder=self.ladder,
        )
        self._reviews[item_id] = ReviewState(**new_state)

    def _update_weakness(
        self, item_id: str, subject: Subject, category: str, event: Event
    ) -> None:
        weakness = self._weakness.setdefault(
            item_id, WeaknessState(item_id=item_id, subject=subject.value)
        )
        cat = weakness.categories.setdefault(category, CategoryWeakness(category=category))
        self._push_error(cat)
        self._push_error_item(weakness)
        weakness.error_count += 1
        weakness.last_error_at = event.timestamp
        weakness.last_error_event_id = event.event_id
        weakness.weakness_level = _level(weakness.recent_errors, 5)
        cat.error_count += 1
        cat.last_error_at = event.timestamp
        cat.last_error_event_id = event.event_id
        cat.weakness_level = _level(cat.recent_errors, 5)

    @staticmethod
    def _push_error(cat: CategoryWeakness) -> None:
        recent: deque[int] = getattr(cat, "_recent", deque(maxlen=5))
        recent.append(1)
        setattr(cat, "_recent", recent)
        cat.recent_errors = len(recent)
        cat.recent_error_rate = sum(recent) / len(recent)

    @staticmethod
    def _push_error_item(weakness: WeaknessState) -> None:
        recent: deque[int] = getattr(weakness, "_recent", deque(maxlen=5))
        recent.append(1)
        setattr(weakness, "_recent", recent)
        weakness.recent_errors = len(recent)
        weakness.recent_error_rate = sum(recent) / len(recent)

    def _mark_plan_item_executed(self, event: Event) -> None:
        plan_item_id = event.payload.get("plan_item_id")
        if not isinstance(plan_item_id, str):
            return
        self._executed_plan_item_ids.add(plan_item_id)

    # --------------------------------------------------------------- helpers
    def _daily(self, event: Event) -> DailyState:
        payload_date = event.payload.get("date")
        date = payload_date if isinstance(payload_date, str) and len(payload_date) == 10 else event.timestamp[:10]
        return self._daily_by_date.setdefault(date, DailyState(date=date))

    def _progress(self, event: Event) -> LearningProgress:
        date = event.timestamp[:10]
        return self._progress_by_date.setdefault(date, LearningProgress(date=date))

    def _finalize(self) -> None:
        for date, daily in self._daily_by_date.items():
            if daily.plan is not None:
                plan_ids = {item.get("plan_item_id") for item in daily.plan.get("items", [])}
                executed = self._executed_plan_item_ids & plan_ids
                daily.executed_plan_item_ids = sorted(executed)
                missed = [
                    item["plan_item_id"]
                    for item in daily.plan.get("items", [])
                    if isinstance(item, dict)
                    and item.get("plan_item_id") not in executed
                ]
                daily.missed_plan_item_ids = sorted(missed)
        for date, progress in self._progress_by_date.items():
            progress.backlog_count = sum(
                1
                for review in self._reviews.values()
                if review.due_at is not None and review.due_at[:10] <= date
            )


def _level(recent_errors: int, window: int) -> str:
    if recent_errors >= 3:
        return "high"
    if recent_errors >= 2:
        return "medium"
    return "low"
