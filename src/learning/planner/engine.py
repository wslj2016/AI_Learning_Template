"""Domain-agnostic adaptive planner (docs/planner-system.md)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date as date_cls
from datetime import datetime, timedelta, timezone
from typing import Any

from ..content.model import ContentIndex, ContentItem, LearningTask
from ..projection.projector import ProjectedState
from ..review.engine import review_policy_for
from .available_time import AvailableTime, derive_available_time
from .models import PlannerCandidate, TodayPlan


# Per-item-type default estimates (minutes) — deterministic, docs/planner-system.md §8.
ITEM_ESTIMATE_MIN = {
    "vocabulary": 2,
    "kanji": 2,
    "grammar": 3,
    "reading": 6,
    "listening": 6,
    "concept": 3,
    "pattern": 8,
    "vi": 10,
    "practice": 15,
    "exercise": 15,
    "project_task": 30,
}

KNOWLEDGE_EVENT_TYPES = frozenset({"review_completed", "test_completed"})
SKILL_EVENT_TYPES = frozenset({"skill_practice_completed"})
KNOWLEDGE_ITEM_TYPES = frozenset(
    {"vocabulary", "kanji", "grammar", "reading", "listening", "concept", "pattern"}
)
SKILL_ITEM_TYPES = frozenset({"practice", "exercise", "project_task", "vi"})

# Mode thresholds (auto suggestion) and strategy weights.
MODE_THRESHOLDS = {"minimum": 25, "standard": 75}  # <=25 minimum; <=75 standard; >75 deep
MINIMUM_MAX_ITEMS = 3
STANDARD_PRACTICE_MIN = 1
DEEP_INTEGRATED_MIN = 1


class PlannerError(Exception):
    """Raised when planning cannot proceed (missing checkin, etc.)."""


@dataclass
class Planner:
    content: ContentIndex
    projected: ProjectedState
    planner_version: str = "1.0"

    # ------------------------------------------------------------ public API
    def generate(
        self,
        *,
        date: str,
        mode: str = "auto",
        checkin: dict[str, Any] | None = None,
    ) -> TodayPlan:
        """Generate Today's Plan (derived decision). Never writes history/state."""
        available = self._available_time(date, checkin)
        if available.allocated_min <= 0:
            raise PlannerError(
                f"no usable time for {date}: certain={available.certain_min}min, "
                f"uncertain={available.uncertain_min}min; run `learning checkin` first"
            )
        mode = self._resolve_mode(mode, available)
        candidates = self.collect_candidates(date)
        plan_items, excluded = self._select(candidates, available.allocated_min, mode, date)
        return TodayPlan(
            date=date,
            mode=mode,
            available=available,
            items=plan_items,
            rationale=self._rationale(date, mode, available, candidates, excluded, plan_items),
        )

    def build_plan_created_event_data(self, plan: TodayPlan, plan_id: str | None = None) -> dict[str, Any]:
        """plan_created payload per Phase 2.1 contract."""
        plan_id = plan_id or deterministic_plan_id(plan.date, plan.mode, plan.available.allocated_min)
        return {
            "date": plan.date,
            "mode": plan.mode,
            "available_time_min": plan.available.allocated_min,
            "items": [
                {
                    "plan_item_id": item["plan_item_id"],
                    "seq": item["seq"],
                    "kind": item["kind"],
                    "subject": item["domain"],
                    "item_id": item["item_id"],
                    "estimated_min": item["estimated_min"],
                    # Phase 2.7 富化（非破坏）：运行时解析所需
                    "task_id": item["task_id"],
                    "slug": item["slug"],
                    "domain": item["domain"],
                    "action": item["action"],
                    "reason": item["reason"],
                    "priority": item["priority"],
                }
                for item in plan.items
            ],
            "rationale": plan.rationale,
        }

    def replan(
        self,
        *,
        date: str,
        replanned_from_event_id: str,
        reason: str,
        remaining_time_min: int,
        completed_plan_item_ids: list[str],
        new_mode: str | None = None,
    ) -> dict[str, Any]:
        """Build a plan_replanned payload (basic replanning)."""
        daily = self.projected.files.get(f"state/global/daily/{date}.yaml") or {}
        plan = daily.get("plan") or {}
        items = plan.get("items", [])
        kept = [
            item for item in items if item.get("plan_item_id") not in completed_plan_item_ids
        ]
        remaining_budget = int(remaining_time_min * 0.9)
        kept_fitting: list[dict[str, Any]] = []
        used = 0
        for item in sorted(kept, key=lambda i: (i.get("seq", 0), i.get("plan_item_id", ""))):
            est = int(item.get("estimated_min", 0))
            if used + est <= remaining_budget:
                kept_fitting.append(item)
                used += est
        kept_ids = [i["plan_item_id"] for i in kept]
        dropped = [i["plan_item_id"] for i in kept if i["plan_item_id"] not in {k["plan_item_id"] for k in kept_fitting}]
        return {
            "date": date,
            "replanned_from_event_id": replanned_from_event_id,
            "reason": reason,
            "remaining_time_min": remaining_time_min,
            "new_mode": new_mode,
            "kept_items": kept_fitting,
            "dropped_items": dropped,
            "adjusted_items": kept_fitting,
        }

    # --------------------------------------------------------- candidate stage
    def collect_candidates(self, date: str) -> list[PlannerCandidate]:
        candidates: list[PlannerCandidate] = []
        candidates.extend(self._review_candidates(date))
        candidates.extend(self._backlog_candidates(date))
        candidates.extend(self._new_candidates())
        candidates.extend(self._weakness_candidates())
        return self._merge_candidates(candidates)

    @staticmethod
    def _merge_candidates(candidates: list[PlannerCandidate]) -> list[PlannerCandidate]:
        """同一 item 可能来自多个来源（review + weakness 等），合并为单个候选。"""
        merged: dict[str, PlannerCandidate] = {}
        source_rank = {"review": 0, "weakness": 1, "backlog": 2, "new": 3}
        for candidate in candidates:
            existing = merged.get(candidate.item_id)
            if existing is None:
                merged[candidate.item_id] = candidate
                continue
            existing.priority = max(existing.priority, candidate.priority)
            existing.reason = list(dict.fromkeys([*existing.reason, *candidate.reason]))
            if source_rank.get(candidate.source, 9) < source_rank.get(existing.source, 9):
                existing.source = candidate.source
        return sorted(merged.values(), key=lambda c: c.item_id)

    def _review_candidates(self, date: str) -> list[PlannerCandidate]:
        now = _start_of_day(date)
        next_day = _start_of_day(date, days=1)
        out: list[PlannerCandidate] = []
        for item in self.content.items.values():
            if review_policy_for(item) == "informational":
                continue
            review = self.projected.files.get(f"state/{item.domain}/reviews/{item.item_id}.yaml")
            if review is None:
                continue
            due_at = review.get("due_at")
            state = review["state"]
            reasons: list[str] = []
            overdue_by = 0
            if due_at:
                due_dt = datetime.fromisoformat(due_at)
                if due_dt.tzinfo is None:
                    due_dt = due_dt.replace(tzinfo=timezone.utc)
                if due_dt < now:
                    reasons.append("overdue")
                    overdue_by = (now - due_dt).days
                elif due_dt < next_day:
                    reasons.append("due")
            if state == "lapsed":
                reasons.append("lapsed")
            weakness = self.projected.files.get(f"state/{item.domain}/weakness/{item.item_id}.yaml")
            if weakness and weakness.get("weakness_level") in ("medium", "high"):
                reasons.append("weak")
            if not reasons:
                continue
            priority = self._review_priority(reasons, overdue_by, weakness)
            task = self._best_task(item)
            if task is None:
                continue
            out.append(
                PlannerCandidate(
                    item_id=item.item_id,
                    domain=item.domain,
                    item_type=item.item_type,
                    slug=item.slug,
                    title=item.title,
                    task_id=task.task_id,
                    action="review",
                    kind="review",
                    estimated_min=self._estimate(item),
                    priority=priority,
                    reason=reasons,
                    source="review",
                    due_at=due_at,
                )
            )
        return out

    def _backlog_candidates(self, date: str) -> list[PlannerCandidate]:
        out: list[PlannerCandidate] = []
        for key, daily in sorted(self.projected.files.items()):
            if not key.startswith("state/global/daily/") or not key.endswith(".yaml"):
                continue
            daily_date = key.split("/")[-1][:-5]
            if daily_date >= date:
                continue
            plan_items = (daily.get("plan") or {}).get("items", [])
            item_by_plan_id = {
                item.get("plan_item_id"): item.get("item_id")
                for item in plan_items
            }
            for item_id in daily.get("missed_plan_item_ids", []):
                resolved_item_id = item_by_plan_id.get(item_id, item_id)
                item = self.content.items.get(resolved_item_id)
                if item is None:
                    continue
                task = self._best_task(item)
                if task is None:
                    continue
                out.append(
                    PlannerCandidate(
                        item_id=item.item_id,
                        domain=item.domain,
                        item_type=item.item_type,
                        slug=item.slug,
                        title=item.title,
                        task_id=task.task_id,
                        action=self._action_for(item),
                        kind=self._kind_for(item),
                        estimated_min=self._estimate(item),
                        priority=700 + max(0, _days_between(daily_date, date)),
                        reason=["backlog"],
                        source="backlog",
                    )
                )
        return out

    def _new_candidates(self) -> list[PlannerCandidate]:
        out: list[PlannerCandidate] = []
        for curriculum in sorted(self.content.curricula, key=lambda c: c.curriculum_id):
            active_modules = self._active_modules(curriculum)
            if not active_modules:
                continue
            for module in active_modules:
                for item in module.items:
                    if self._is_new(item):
                        task = self._best_task(item)
                        if task is None:
                            continue
                        out.append(
                            PlannerCandidate(
                                item_id=item.item_id,
                                domain=item.domain,
                                item_type=item.item_type,
                                slug=item.slug,
                                title=item.title,
                                task_id=task.task_id,
                                action=self._action_for(item),
                                kind=self._kind_for(item),
                                estimated_min=self._estimate(item),
                                priority=500 - module.order * 5,
                                reason=["curriculum_next"],
                                source="new",
                                module_order=module.order,
                            )
                        )
        return out

    def _weakness_candidates(self) -> list[PlannerCandidate]:
        out: list[PlannerCandidate] = []
        for item in self.content.items.values():
            weakness = self.projected.files.get(f"state/{item.domain}/weakness/{item.item_id}.yaml")
            if not weakness or weakness.get("weakness_level") not in ("medium", "high"):
                continue
            task = self._best_task(item)
            if task is None:
                continue
            out.append(
                PlannerCandidate(
                    item_id=item.item_id,
                    domain=item.domain,
                    item_type=item.item_type,
                    slug=item.slug,
                    title=item.title,
                    task_id=task.task_id,
                    action=self._action_for(item),
                    kind=self._kind_for(item),
                    estimated_min=self._estimate(item),
                    priority=800 + {"high": 15, "medium": 10}.get(weakness["weakness_level"], 10),
                    reason=["weak"],
                    source="weakness",
                )
            )
        return out

    # ------------------------------------------------------------- selection
    def _select(
        self, candidates: list[PlannerCandidate], budget: int, mode: str, date: str
    ) -> tuple[list[dict], list[dict]]:
        ordered = self._order(candidates)
        selected: list[PlannerCandidate] = []
        used = 0
        recovery_count = 0
        practice_count = 0
        integrated_count = 0

        for candidate in ordered:
            if mode == "minimum" and candidate.source in ("new",) and recovery_count >= MINIMUM_MAX_ITEMS:
                continue
            if mode == "minimum" and candidate.source == "new" and recovery_count > 0:
                # 有恢复项时 minimum 不引入新知识
                continue
            if mode == "minimum" and len(selected) >= MINIMUM_MAX_ITEMS:
                break
            if mode == "standard" and candidate.source == "new" and candidate.kind == "practice" and practice_count >= STANDARD_PRACTICE_MIN:
                continue
            if used + candidate.estimated_min > budget:
                continue
            if candidate.source in ("review", "weakness"):
                recovery_count += 1
            if candidate.kind == "practice":
                practice_count += 1
            if candidate.kind in ("reading", "listening", "daily_test") and mode == "deep":
                integrated_count += 1
            selected.append(candidate)
            used += candidate.estimated_min
            if used >= budget:
                break
            if mode == "minimum" and len(selected) >= MINIMUM_MAX_ITEMS:
                break

        plan_items = [
            self._plan_item(candidate, seq, mode, date)
            for seq, candidate in enumerate(selected, start=1)
        ]
        excluded = self._excluded_summary(candidates, selected, budget)
        return plan_items, excluded

    def _order(self, candidates: list[PlannerCandidate]) -> list[PlannerCandidate]:
        return sorted(
            candidates,
            key=lambda c: (
                -c.priority,
                c.due_at or "",
                c.module_order,
                c.item_id,
            ),
        )

    def _plan_item(self, candidate: PlannerCandidate, seq: int, mode: str, date: str) -> dict[str, Any]:
        plan_item_id = str(
            uuid.uuid5(
                uuid.NAMESPACE_URL,
                f"plan:{date}:{seq}:{candidate.item_id}",
            )
        )
        return {
            "plan_item_id": plan_item_id,
            "task_id": candidate.task_id,
            "item_id": candidate.item_id,
            "domain": candidate.domain,
            "item_type": candidate.item_type,
            "slug": candidate.slug,
            "title": candidate.title,
            "action": candidate.action,
            "kind": candidate.kind,
            "estimated_min": candidate.estimated_min,
            "priority": candidate.priority,
            "reason": list(candidate.reason),
            "seq": seq,
        }

    def _rationale(
        self,
        date: str,
        mode: str,
        available: AvailableTime,
        candidates: list[PlannerCandidate],
        excluded: list[dict],
        plan_items: list[dict],
    ) -> dict[str, Any]:
        strategy = self._strategy(mode)
        selected_ids = [i["item_id"] for i in plan_items]
        return {
            "strategy": strategy,
            "constraints": {
                "available_min": available.allocated_min,
                "certain_min": available.certain_min,
                "uncertain_min": available.uncertain_min,
                "certainty": available.certainty,
                "mode": mode,
                "buffer": "0.9",
            },
            "selected_priorities": [
                {"item_id": i["item_id"], "priority": i["priority"], "reason": i["reason"]}
                for i in plan_items
            ],
            "excluded_candidates": excluded,
            "candidate_counts": self._candidate_counts(candidates),
        }

    @staticmethod
    def _strategy(mode: str) -> list[str]:
        if mode == "minimum":
            return [
                "recover overdue/lapsed/high-weak items first",
                "if nothing urgent, keep continuity with a few new items",
            ]
        if mode == "deep":
            return [
                "recover review backlog first",
                "continue current curriculum module",
                "include integrated reading/listening",
                "include practice and project tasks within budget",
            ]
        return [
            "recover review backlog first",
            "continue current curriculum module",
            "preserve minimum practice coverage",
        ]

    @staticmethod
    def _excluded_summary(
        candidates: list[PlannerCandidate], selected: list[PlannerCandidate], budget: int
    ) -> list[dict]:
        selected_ids = {c.item_id for c in selected}
        excluded = [c for c in candidates if c.item_id not in selected_ids]
        by_reason: dict[str, int] = {}
        for c in excluded:
            for reason in c.reason:
                by_reason[reason] = by_reason.get(reason, 0) + 1
        return [
            {
                "reason": reason,
                "count": count,
                "note": "not selected (priority/insufficient time)",
            }
            for reason, count in sorted(by_reason.items())
        ]

    @staticmethod
    def _candidate_counts(candidates: list[PlannerCandidate]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for c in candidates:
            for reason in c.reason:
                counts[reason] = counts.get(reason, 0) + 1
        return dict(sorted(counts.items()))

    # -------------------------------------------------------------- helpers
    def _available_time(self, date: str, checkin: dict[str, Any] | None) -> AvailableTime:
        if checkin is None:
            daily = self.projected.files.get(f"state/global/daily/{date}.yaml") or {}
            checkin = daily.get("checkin")
        if not checkin:
            raise PlannerError(
                f"no check-in found for {date}; run `learning checkin --date {date}` first"
            )
        return derive_available_time(checkin)

    def _resolve_mode(self, mode: str, available: AvailableTime) -> str:
        if mode != "auto":
            return mode
        budget = available.allocated_min
        if budget <= MODE_THRESHOLDS["minimum"]:
            return "minimum"
        if budget <= MODE_THRESHOLDS["standard"]:
            return "standard"
        return "deep"

    def _active_modules(self, curriculum) -> list:
        """所有前置满足且仍有新条目的模块（按 order 排序）。"""
        by_id = {m.module_id: m for m in curriculum.modules}
        return [
            module
            for module in sorted(curriculum.modules, key=lambda m: m.order)
            if self._module_prerequisites_satisfied(module, by_id)
            and any(self._is_new(item) for item in module.items)
        ]

    def _module_prerequisites_satisfied(self, module, by_id) -> bool:
        for prereq_id in module.prerequisite_modules:
            prereq = by_id.get(prereq_id)
            if prereq is None:
                continue
            if not any(self._module_has_progress(item) for item in prereq.items):
                return False
        return True

    def _module_has_progress(self, item: ContentItem) -> bool:
        review = self.projected.files.get(f"state/{item.domain}/reviews/{item.item_id}.yaml")
        if review and review.get("state") in ("review", "learning"):
            return True
        mastery = self.projected.files.get(f"state/{item.domain}/mastery/{item.item_id}.yaml")
        if mastery and mastery.get("mastery_level") in ("familiar", "mastered"):
            return True
        return False

    def _is_new(self, item: ContentItem) -> bool:
        review = self.projected.files.get(f"state/{item.domain}/reviews/{item.item_id}.yaml")
        mastery = self.projected.files.get(f"state/{item.domain}/mastery/{item.item_id}.yaml")
        return review is None and mastery is None

    def _best_task(self, item: ContentItem) -> LearningTask | None:
        candidates = [
            t for t in self.content.tasks if item.slug in t.item_slugs and t.self_contained
        ]
        if not candidates:
            return None
        expected = SKILL_EVENT_TYPES if item.item_type in SKILL_ITEM_TYPES else KNOWLEDGE_EVENT_TYPES

        def key(task: LearningTask):
            event_ok = 0 if task.event_type in expected else 1
            pure = 0 if all(i.item_type == item.item_type for i in task.items) else 1
            return (event_ok, pure, len(task.items), task.task_id)

        return min(candidates, key=key)

    def _estimate(self, item: ContentItem) -> int:
        return ITEM_ESTIMATE_MIN.get(item.item_type, 5)

    def _action_for(self, item: ContentItem) -> str:
        if item.item_type in ("reading",):
            return "reading"
        if item.item_type in ("listening",):
            return "listening"
        if item.item_type in SKILL_ITEM_TYPES:
            return "practice"
        return "new"

    def _kind_for(self, item: ContentItem) -> str:
        if item.item_type == "reading":
            return "reading"
        if item.item_type == "listening":
            return "listening"
        if item.item_type in SKILL_ITEM_TYPES:
            return "practice"
        if item.item_type == "grammar":
            return "daily_test"
        return "new"

    @staticmethod
    def _review_priority(reasons: list[str], overdue_by: int, weakness: dict | None) -> int:
        score = 0
        if "overdue" in reasons:
            score += 1000 + min(max(overdue_by, 0), 30)
        if "lapsed" in reasons:
            score += 900
        if "weak" in reasons:
            level = (weakness or {}).get("weakness_level", "low")
            score += 800 + {"high": 15, "medium": 10, "low": 5}.get(level, 5)
        if "due" in reasons:
            score += 600
        return score

def deterministic_plan_id(date: str, mode: str, allocated_min: int) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"plan:{date}:{mode}:{allocated_min}"))


def _days_between(start: str, end: str) -> int:
    try:
        return (date_cls.fromisoformat(end) - date_cls.fromisoformat(start)).days
    except ValueError:
        return 0


def _start_of_day(date: str, days: int = 0) -> datetime:
    d = date_cls.fromisoformat(date)
    if days:
        d = d + timedelta(days=days)
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)
