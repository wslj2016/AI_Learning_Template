"""Content validation split into schema layer and semantic layer."""

from __future__ import annotations

import re
from typing import Any

from ..events.model import EventType
from .model import ContentIndex, ContentItem, Curriculum


UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
STATUSES = frozenset({"draft", "active", "deprecated"})

# Per-item-type required learning-depth fields (docs/content-system.md §5).
ITEM_CONTENT_FIELDS: dict[str, frozenset[str]] = {
    "vocabulary": frozenset(
        {"expression", "kana", "meaning", "part_of_speech", "target_level",
         "semantic_group", "usage", "examples"}
    ),
    "kanji": frozenset(
        {"character", "onyomi", "kunyomi", "meaning", "compounds", "target_level"}
    ),
    "grammar": frozenset(
        {"pattern", "meaning", "formation", "usage", "examples",
         "target_level", "common_mistakes"}
    ),
    "reading": frozenset(
        {"title", "text", "target_level", "learning_objective",
         "questions", "answers", "explanation"}
    ),
    "listening": frozenset(
        {"title", "target_level", "learning_objective", "transcript",
         "questions", "answers", "transcript_only"}
    ),
    "concept": frozenset({"title", "definition", "why_it_matters", "explanation", "example", "common_mistakes"}),
    "pattern": frozenset({"pattern_name", "problem", "when_to_use", "structure", "example", "tradeoffs", "common_mistakes"}),
    "vi": frozenset({"title", "objective", "inputs", "outputs", "expected_behavior", "explanation", "related_concepts", "related_skills"}),
    "practice": frozenset({"title", "objective", "difficulty", "expected_result", "completion_criteria", "instructions"}),
    "exercise": frozenset({"title", "objective", "inputs", "goal", "constraints", "expected_output", "completion_criteria", "hints", "evaluation"}),
    "project_task": frozenset({"title", "goal", "acceptance_criteria", "steps"}),
}

TASK_EVENT_TYPES = frozenset(
    {
        EventType.REVIEW_COMPLETED.value,
        EventType.TEST_COMPLETED.value,
        EventType.SKILL_PRACTICE_COMPLETED.value,
        EventType.STUDY_SESSION_COMPLETED.value,
    }
)


class ContentValidationError(Exception):
    def __init__(self, diagnostics: list[str]):
        self.diagnostics = diagnostics
        super().__init__("\n".join(diagnostics))


class ContentValidator:
    """Schema validation (structure) + semantic validation (references/depth)."""

    def validate(self, index: ContentIndex) -> list[str]:
        diagnostics: list[str] = []
        for path, raw in sorted(index.raw_files.items()):
            diagnostics.extend(self._schema_validate_raw(path, raw))
        diagnostics.extend(self._semantic_validate(index))
        return diagnostics

    def validate_or_raise(self, index: ContentIndex) -> None:
        diagnostics = self.validate(index)
        if diagnostics:
            raise ContentValidationError(diagnostics)

    # ----------------------------------------------------------------- schema
    def _schema_validate_raw(self, path: str, raw: dict[str, Any]) -> list[str]:
        if "curriculum_id" in raw:
            return self._schema_curriculum(path, raw)
        if "task_id" in raw or "tasks" in raw:
            return self._schema_tasks(path, raw)
        if "material_id" in raw or "materials" in raw:
            return self._schema_external(path, raw)
        return self._schema_item(path, raw)

    def _schema_curriculum(self, path: str, raw: dict[str, Any]) -> list[str]:
        out: list[str] = []
        for field in ("curriculum_id", "domain", "goal", "title", "version", "modules"):
            if field not in raw:
                out.append(f"{path}: curriculum missing required field {field!r}")
        version = raw.get("version")
        if not isinstance(version, int) or version < 1:
            out.append(f"{path}: curriculum version must be a positive integer")
        modules = raw.get("modules")
        if not isinstance(modules, list):
            out.append(f"{path}: curriculum modules must be a list")
            return out
        seen_orders: dict[int, str] = {}
        for mod in modules:
            if not isinstance(mod, dict) or "module_id" not in mod:
                out.append(f"{path}: each module must be a mapping with module_id")
                continue
            for field in ("title", "objective", "order", "items"):
                if field not in mod:
                    out.append(f"{path}: module {mod.get('module_id')!r} missing {field!r}")
            order = mod.get("order")
            if isinstance(order, int):
                if order in seen_orders:
                    out.append(
                        f"{path}: duplicate module order {order} "
                        f"({seen_orders[order]} / {mod.get('module_id')})"
                    )
                seen_orders[order] = str(mod.get("module_id"))
            else:
                out.append(f"{path}: module order must be an integer")
            if not isinstance(mod.get("items"), list):
                out.append(f"{path}: module items must be a list")
        return out

    def _schema_tasks(self, path: str, raw: dict[str, Any]) -> list[str]:
        out: list[str] = []
        tasks = raw.get("tasks")
        if not isinstance(tasks, list):
            return [f"{path}: tasks must be a list"]
        for task in tasks:
            if not isinstance(task, dict):
                out.append(f"{path}: task must be a mapping")
                continue
            for field in ("task_id", "domain", "title", "kind", "item_slugs", "event_type", "instructions"):
                if field not in task:
                    out.append(f"{path}: task {task.get('task_id', '?')!r} missing {field!r}")
            if task.get("event_type") not in TASK_EVENT_TYPES:
                out.append(
                    f"{path}: task {task.get('task_id', '?')!r} event_type must be in "
                    f"{sorted(TASK_EVENT_TYPES)}"
                )
            if not isinstance(task.get("item_slugs"), list) or not task.get("item_slugs"):
                out.append(f"{path}: task {task.get('task_id', '?')!r} item_slugs must be non-empty")
            if not isinstance(task.get("instructions"), list):
                out.append(f"{path}: task {task.get('task_id', '?')!r} instructions must be a list")
            if not isinstance(task.get("self_contained", True), bool):
                out.append(f"{path}: task {task.get('task_id', '?')!r} self_contained must be boolean")
        return out

    def _schema_external(self, path: str, raw: dict[str, Any]) -> list[str]:
        out: list[str] = []
        materials = raw.get("materials")
        if not isinstance(materials, list):
            return [f"{path}: materials must be a list"]
        for mat in materials:
            if not isinstance(mat, dict):
                out.append(f"{path}: external material must be a mapping")
                continue
            for field in ("material_id", "type", "title", "ref"):
                if field not in mat:
                    out.append(f"{path}: external material missing {field!r}")
        return out

    def _schema_item(self, path: str, raw: dict[str, Any]) -> list[str]:
        out: list[str] = []
        for field in ("slug", "domain", "item_type", "title", "content_version", "status"):
            if field not in raw:
                out.append(f"{path}: item missing required field {field!r}")
        version = raw.get("content_version")
        if not isinstance(version, int) or version < 1:
            out.append(f"{path}: content_version must be a positive integer")
        if raw.get("status") not in STATUSES:
            out.append(f"{path}: status must be in {sorted(STATUSES)}")
        provided_id = raw.get("item_id")
        if provided_id is not None and not (isinstance(provided_id, str) and UUID_RE.match(provided_id)):
            out.append(f"{path}: item_id must be a UUID string or omitted")
        item_type = raw.get("item_type")
        required = ITEM_CONTENT_FIELDS.get(item_type)
        if required is not None:
            for field in sorted(required):
                value = raw.get(field)
                if value is None or value == "" or value == []:
                    out.append(f"{path}: {item_type} item missing content field {field!r}")
        elif item_type is not None:
            out.append(f"{path}: unknown item_type {item_type!r}")
        relations = raw.get("relations", [])
        if not isinstance(relations, list):
            out.append(f"{path}: relations must be a list")
        else:
            for relation in relations:
                if not isinstance(relation, dict) or "target_slug" not in relation:
                    out.append(f"{path}: relation must be a mapping with target_slug: {relation!r}")
        return out

    # ------------------------------------------------------------- semantic
    def _semantic_validate(self, index: ContentIndex) -> list[str]:
        out: list[str] = []
        for curriculum in index.curricula:
            out.extend(self._validate_curriculum(index, curriculum))
            out.extend(self._validate_prerequisite_dag(index, curriculum))
        for item in index.items.values():
            out.extend(self._validate_item_relations(index, item))
        out.extend(self._validate_coverage(index))
        for task in index.tasks:
            missing = [slug for slug in task.item_slugs if slug not in index.items_by_slug]
            if missing:
                out.append(
                    f"{task.path}: task {task.task_id!r} references unknown items: {missing}"
                )
            if not task.self_contained:
                out.append(
                    f"{task.path}: core task {task.task_id!r} must be self_contained "
                    "(external materials are optional only)"
                )
            if not task.items:
                out.append(f"{task.path}: task {task.task_id!r} resolves to no items")
            if not task.instructions:
                out.append(f"{task.path}: task {task.task_id!r} has no instructions")
        return out

    def _validate_prerequisite_dag(self, index: ContentIndex, curriculum: Curriculum) -> list[str]:
        """Detect circular module prerequisite chains."""
        out: list[str] = []
        by_id = {m.module_id: m for m in curriculum.modules}
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(module_id: str, path: list[str]) -> None:
            if module_id in visiting:
                cycle = " -> ".join([*path, module_id])
                out.append(
                    f"{curriculum.path}: circular prerequisite detected: {cycle}"
                )
                return
            if module_id in visited:
                return
            visiting.add(module_id)
            for prereq in by_id[module_id].prerequisite_modules:
                if prereq in by_id:
                    visit(prereq, [*path, module_id])
            visiting.discard(module_id)
            visited.add(module_id)

        for module in curriculum.modules:
            visit(module.module_id, [])
        return out

    def _validate_coverage(self, index: ContentIndex) -> list[str]:
        """Every item must be reachable from a module and referenced by a task,
        unless explicitly marked informational."""
        out: list[str] = []
        module_items = {
            item.slug
            for curriculum in index.curricula
            for module in curriculum.modules
            for item in module.items
        }
        task_items = {slug for task in index.tasks for slug in task.item_slugs}

        for slug, item in index.items_by_slug.items():
            informational = bool(item.content.get("informational"))
            if informational:
                continue
            if slug not in module_items:
                out.append(
                    f"{item.path}: item {slug!r} is not reachable from any curriculum module"
                )
            if slug not in task_items:
                out.append(
                    f"{item.path}: item {slug!r} is not referenced by any learning task"
                )
        return out

    def _validate_curriculum(self, index: ContentIndex, curriculum: Curriculum) -> list[str]:
        out: list[str] = []
        if not curriculum.completion_criteria:
            out.append(f"{curriculum.path}: curriculum {curriculum.curriculum_id!r} has no completion_criteria")
        module_ids = {m.module_id for m in curriculum.modules}
        for module in curriculum.modules:
            for prereq in module.prerequisite_modules:
                if prereq not in module_ids:
                    out.append(
                        f"{curriculum.path}: module {module.module_id!r} prerequisite "
                        f"{prereq!r} does not exist"
                    )
            if not module.items:
                out.append(
                    f"{curriculum.path}: module {module.module_id!r} resolves to no items"
                )
        return out

    def _validate_item_relations(self, index: ContentIndex, item: ContentItem) -> list[str]:
        out: list[str] = []
        for relation in item.relations:
            target = relation.get("target_slug")
            if target is not None and target not in index.items_by_slug:
                out.append(
                    f"{item.path}: item {item.slug!r} relation target {target!r} does not exist"
                )
        return out
