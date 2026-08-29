"""Runtime executability validation for all learning tasks."""

from __future__ import annotations

from ..content.model import ContentIndex
from ..content.validator import ITEM_CONTENT_FIELDS
from ..review.engine import review_policy_for
from .resolver import KNOWLEDGE_TYPES, SKILL_TYPES


class RuntimeValidator:
    """Checks every LearningTask can be executed by the Study Runtime."""

    def __init__(self, content: ContentIndex):
        self.content = content

    def validate(self) -> list[str]:
        diagnostics: list[str] = []
        for task in self.content.tasks:
            diagnostics.extend(self._validate_task(task))
        return diagnostics

    def _validate_task(self, task) -> list[str]:
        out: list[str] = []
        if not task.self_contained:
            out.append(f"{task.path}: task {task.task_id} must be self_contained")
        if not task.instructions:
            out.append(f"{task.path}: task {task.task_id} has no instructions")
        if task.event_type not in {
            "review_completed",
            "test_completed",
            "skill_practice_completed",
        }:
            out.append(f"{task.path}: task {task.task_id} has illegal event_type {task.event_type!r}")
        if task.domain == "japanese" and task.assessment is None:
            out.append(f"{task.path}: Japanese task {task.task_id} must have assessment")
        for item in task.items:
            out.extend(self._validate_item(task, item))
        return out

    def _validate_item(self, task, item) -> list[str]:
        out: list[str] = []
        if item.domain != task.domain:
            out.append(
                f"{task.path}: task {task.task_id} domain {task.domain} != item {item.slug} domain {item.domain}"
            )
        required = ITEM_CONTENT_FIELDS.get(item.item_type, frozenset())
        for field in sorted(required):
            value = item.content.get(field)
            if value is None or value == "" or value == []:
                out.append(f"{item.path}: item {item.slug} missing required field {field!r}")
        policy = review_policy_for(item)
        if policy not in ("standard", "skill"):
            out.append(f"{item.path}: item {item.slug} has illegal review policy {policy!r}")
        if task.event_type == "skill_practice_completed":
            # 技能任务允许 concept/pattern 知识条目（LabVIEW 概念可通过练习承载）
            if item.item_type in KNOWLEDGE_TYPES and item.item_type not in ("concept", "pattern"):
                out.append(
                    f"{task.path}: skill task {task.task_id} cannot contain knowledge item {item.slug}"
                )
        elif task.event_type in ("review_completed", "test_completed"):
            if item.item_type in SKILL_TYPES:
                out.append(
                    f"{task.path}: {task.event_type} task {task.task_id} cannot contain skill item {item.slug}"
                )
        if item.item_type in SKILL_TYPES:
            skill_ids = item.content.get("skill_id") or item.content.get("related_skills")
            if not skill_ids:
                out.append(f"{item.path}: skill item {item.slug} must resolve skill_id")
        return out

    def summary(self) -> tuple[int, int]:
        diagnostics = self.validate()
        return len([t for t in self.content.tasks]), len(diagnostics)
