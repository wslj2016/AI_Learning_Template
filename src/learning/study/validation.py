"""Runtime executability validation for all learning tasks."""

from __future__ import annotations

from typing import Any

from ..content.model import ContentIndex
from ..content.validator import ITEM_CONTENT_FIELDS
from ..review.engine import review_policy_for
from .resolver import KNOWLEDGE_TYPES, SKILL_TYPES


FORBIDDEN_DEPENDENCY_PHRASES = [
    "参考教材",
    "参考网页",
    "请参考",
    "请自行搜索",
    "请自行查找",
    "请购买教材",
    "购买教材",
    "请安装",
    "搜索教程",
    "找教程",
    "请阅读教材",
]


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


class SelfContainedRuntimeValidator:
    """Validates that every core task is executable without any external material."""

    def __init__(self, content: ContentIndex):
        self.content = content

    def validate(self) -> list[str]:
        diagnostics: list[str] = []
        diagnostics.extend(RuntimeValidator(self.content).validate())
        diagnostics.extend(self._scan_forbidden_phrases())
        diagnostics.extend(self._task_completeness())
        return diagnostics

    def _scan_forbidden_phrases(self) -> list[str]:
        out: list[str] = []
        for item in self.content.items.values():
            for phrase in FORBIDDEN_DEPENDENCY_PHRASES:
                if phrase in _stringify(item.content):
                    out.append(
                        f"{item.path}: item {item.slug} contains mandatory-external phrase {phrase!r}"
                    )
        for task in self.content.tasks:
            text = " ".join(task.instructions) + " " + str(task.title) + " " + str(task.assessment or "")
            for phrase in FORBIDDEN_DEPENDENCY_PHRASES:
                if phrase in text:
                    out.append(f"{task.path}: task {task.task_id} contains mandatory-external phrase {phrase!r}")
        return out

    def _task_completeness(self) -> list[str]:
        out: list[str] = []
        for task in self.content.tasks:
            for item in task.items:
                missing = _missing_context_fields(item, task)
                if missing:
                    out.append(
                        f"{item.path}: task {task.task_id} / item {item.slug} missing "
                        f"runtime context fields: {sorted(missing)}"
                    )
        return out

    def summary(self) -> tuple[int, int]:
        diagnostics = self.validate()
        return len(self.content.tasks), len(diagnostics)


def _stringify(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return " ".join(_stringify(v) for v in value)
    if isinstance(value, dict):
        return " ".join(_stringify(v) for v in value.values())
    return str(value)


def _missing_context_fields(item, task) -> list[str]:
    content = item.content
    missing: list[str] = []
    if not (content.get("objective") or task.title):
        missing.append("objective")
    if not task.instructions:
        missing.append("practice")
    if item.item_type in ("vocabulary", "kanji", "grammar"):
        if not (content.get("examples") or content.get("example") or content.get("example_sentences")):
            missing.append("example")
        if item.item_type == "vocabulary" and not (content.get("common_mistakes") or content.get("common_confusion")):
            missing.append("what_if_wrong")
        elif item.item_type == "kanji" and not (
            content.get("common_mistakes") or content.get("confused_with") or content.get("reading_distinction")
        ):
            missing.append("what_if_wrong")
        elif item.item_type == "grammar" and not content.get("common_mistakes"):
            missing.append("what_if_wrong")
    elif item.item_type in ("reading", "listening"):
        if not (content.get("questions") and content.get("answers")):
            missing.append("example")
        if not (content.get("explanation") or content.get("common_traps")):
            missing.append("what_if_wrong")
    elif item.item_type in ("concept", "pattern"):
        if not content.get("example"):
            missing.append("example")
        if not content.get("common_mistakes"):
            missing.append("what_if_wrong")
    elif item.item_type in ("practice", "exercise", "project_task", "vi"):
        if not (content.get("expected_output") or content.get("expected_result") or content.get("acceptance_criteria")):
            missing.append("expected_output")
        if not (content.get("completion_criteria") or content.get("acceptance_criteria")):
            missing.append("completion_criteria")
        if not (content.get("troubleshooting") or content.get("hints")):
            missing.append("what_if_wrong")
    if not (content.get("evaluation") or task.assessment or content.get("self_evaluation")):
        missing.append("evaluation")
    return missing
