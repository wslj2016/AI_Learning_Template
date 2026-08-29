"""Task / plan-item resolution into executable learning context."""

from __future__ import annotations

from typing import Any

from ..content.model import ContentIndex, ContentItem, LearningTask
from ..projection.projector import ProjectedState


class StudyError(Exception):
    """Raised when a plan item / task / item cannot be resolved."""


KNOWLEDGE_TYPES = frozenset({"vocabulary", "kanji", "grammar", "reading", "listening", "concept", "pattern"})
SKILL_TYPES = frozenset({"practice", "exercise", "project_task", "vi"})


def mapped_event_type(item: ContentItem) -> str:
    """Map item type to existing event type (Phase 2.1 contract)."""
    if item.item_type in SKILL_TYPES:
        return "skill_practice_completed"
    if item.item_type in ("grammar", "reading", "listening"):
        return "test_completed"
    return "review_completed"


class TaskResolver:
    """Resolves plan item -> task -> learning item, and assembles the full context."""

    def __init__(self, content: ContentIndex):
        self.content = content

    def task(self, task_id: str) -> LearningTask:
        for task in self.content.tasks:
            if task.task_id == task_id:
                return task
        raise StudyError(f"task {task_id!r} not found")

    def item(self, task: LearningTask, slug: str) -> ContentItem:
        item = self.content.items_by_slug.get(slug)
        if item is None:
            raise StudyError(f"item {slug!r} not found for task {task.task_id}")
        return item

    def plan_item(self, projected: ProjectedState, date: str, plan_item_id: str) -> dict[str, Any]:
        daily = projected.files.get(f"state/global/daily/{date}.yaml")
        if not daily or not daily.get("plan"):
            raise StudyError(f"no plan found for {date}")
        for item in daily["plan"].get("items", []):
            if item.get("plan_item_id") == plan_item_id:
                return item
        raise StudyError(f"plan_item {plan_item_id!r} not found in plan for {date}")

    def plan_id(self, projected: ProjectedState, date: str) -> str | None:
        daily = projected.files.get(f"state/global/daily/{date}.yaml")
        if daily and daily.get("plan"):
            return daily["plan"].get("plan_id")
        return None

    def build_context(
        self,
        plan_item: dict[str, Any],
        task: LearningTask,
        item: ContentItem,
        projected: ProjectedState,
    ) -> dict[str, Any]:
        content = item.content
        review = projected.files.get(f"state/{item.domain}/reviews/{item.item_id}.yaml") or {}
        weakness = projected.files.get(f"state/{item.domain}/weakness/{item.item_id}.yaml") or {}
        mastery = projected.files.get(f"state/{item.domain}/mastery/{item.item_id}.yaml") or {}
        last_event = review.get("last_review_event_id") or weakness.get("last_error_event_id")
        return {
            "plan_item_id": plan_item.get("plan_item_id"),
            "task_id": task.task_id,
            "item_id": item.item_id,
            "slug": item.slug,
            "domain": item.domain,
            "item_type": item.item_type,
            "title": item.title,
            "action": plan_item.get("action"),
            "estimated_min": plan_item.get("estimated_min"),
            "priority": plan_item.get("priority"),
            "reason": plan_item.get("reason", []),
            "objective": content.get("objective") or task.title,
            "learning_content": content,
            "explanation": content.get("explanation") or content.get("usage") or content.get("definition"),
            "example": content.get("example") or content.get("examples"),
            "practice": content.get("practice") or task.instructions,
            "expected_output": content.get("expected_output") or content.get("expected_result"),
            "completion_criteria": content.get("completion_criteria") or content.get("acceptance_criteria"),
            "hints": content.get("hints"),
            "evaluation": content.get("evaluation") or task.assessment,
            "prerequisite": content.get("prerequisites") or [],
            "instructions": task.instructions,
            "assessment": task.assessment,
            "event_type": mapped_event_type(item),
            "current_mastery": mastery,
            "current_review": review,
            "current_weakness": weakness,
            "last_relevant_event_id": last_event,
        }
