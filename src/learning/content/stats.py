"""Deterministic content statistics (docs/content-system.md)."""

from __future__ import annotations

from collections import Counter

import yaml

from ..content.validator import ITEM_CONTENT_FIELDS
from .model import ContentIndex
from .validator import ContentValidator


class ContentStats:
    @staticmethod
    def compute(index: ContentIndex) -> dict:
        module_count = sum(len(c.modules) for c in index.curricula)
        prerequisite_count = sum(
            len(m.prerequisite_modules) for c in index.curricula for m in c.modules
        )
        relation_count = sum(len(item.relations) for item in index.items.values())

        module_items = {
            item.slug
            for curriculum in index.curricula
            for module in curriculum.modules
            for item in module.items
        }
        task_items = {slug for task in index.tasks for slug in task.item_slugs}
        informational = {
            slug
            for slug, item in index.items_by_slug.items()
            if bool(item.content.get("informational"))
        }
        orphan_count = len(
            set(index.items_by_slug) - module_items - informational
        )
        unreferenced_count = len(
            set(index.items_by_slug) - task_items - informational
        )

        diagnostics = ContentValidator().validate(index)
        unresolved_reference_count = sum(
            1
            for d in diagnostics
            if any(token in d for token in ("does not exist", "unknown items", "does not resolve"))
        )

        return {
            "curriculum_count": len(index.curricula),
            "module_count": module_count,
            "item_count": len(index.items),
            "task_count": len(index.tasks),
            "external_material_count": len(index.external_materials),
            "items_by_domain": dict(sorted(Counter(i.domain for i in index.items.values()).items())),
            "items_by_type": dict(sorted(Counter(i.item_type for i in index.items.values()).items())),
            "tasks_by_domain": dict(sorted(Counter(t.domain for t in index.tasks).items())),
            "tasks_by_kind": dict(sorted(Counter(t.kind for t in index.tasks).items())),
            "prerequisite_count": prerequisite_count,
            "relation_count": relation_count,
            "self_contained_coverage": (
                round(sum(1 for t in index.tasks if t.self_contained) / len(index.tasks), 2)
                if index.tasks
                else 1.0
            ),
            "orphan_item_count": orphan_count,
            "unreferenced_item_count": unreferenced_count,
            "unresolved_reference_count": unresolved_reference_count,
        }

    @staticmethod
    def to_yaml(index: ContentIndex) -> str:
        return yaml.safe_dump(
            ContentStats.compute(index),
            sort_keys=True,
            allow_unicode=True,
            default_flow_style=False,
        )

    @staticmethod
    def compute_quality(index: ContentIndex) -> dict:
        """Deterministic content quality report (Phase 2.8)."""
        base = ContentStats.compute(index)
        weak_items: set[str] = set()
        missing_fields: list[tuple[str, str]] = []
        for item in index.items.values():
            required = ITEM_CONTENT_FIELDS.get(item.item_type, frozenset())
            for field in sorted(required):
                value = item.content.get(field)
                if value is None or value == "" or value == []:
                    missing_fields.append((item.slug, field))
                    weak_items.add(item.item_id)

        from ..study.validation import FORBIDDEN_DEPENDENCY_PHRASES, RuntimeValidator, _stringify

        external_hits = 0
        for item in index.items.values():
            text = _stringify(item.content)
            external_hits += sum(1 for p in FORBIDDEN_DEPENDENCY_PHRASES if p in text)
        for task in index.tasks:
            text = " ".join(task.instructions) + str(task.title)
            external_hits += sum(1 for p in FORBIDDEN_DEPENDENCY_PHRASES if p in text)

        module_order: dict[str, int] = {}
        for curriculum in index.curricula:
            for module in curriculum.modules:
                for item in module.items:
                    current = module_order.get(item.item_id, 10**9)
                    if module.order < current:
                        module_order[item.item_id] = module.order
        backward_relations = 0
        for item in index.items.values():
            source_order = module_order.get(item.item_id)
            if source_order is None:
                continue
            for relation in item.relations:
                target_slug = relation.get("target_slug")
                target = index.items_by_slug.get(target_slug) if target_slug else None
                if target and module_order.get(target.item_id, 10**9) > source_order:
                    backward_relations += 1

        runtime_problems = len(RuntimeValidator(index).validate())
        module_items = {
            item.item_id
            for curriculum in index.curricula
            for module in curriculum.modules
            for item in module.items
        }
        task_items = {item.item_id for task in index.tasks for item in task.items}
        referenced = module_items | task_items
        coverage = round(len(referenced) / len(index.items), 3) if index.items else 0.0

        breakdown: dict[str, dict[str, int]] = {}
        for domain in sorted({i.domain for i in index.items.values()}):
            domain_items = [i for i in index.items.values() if i.domain == domain]
            breakdown[domain] = {"items": len(domain_items)}
            for item_type in sorted({i.item_type for i in domain_items}):
                type_items = [i for i in domain_items if i.item_type == item_type]
                weak = sum(1 for i in type_items if i.item_id in weak_items)
                breakdown[domain][item_type] = {"count": len(type_items), "depth_ok": len(type_items) - weak}

        return {
            "curriculum_count": base["curriculum_count"],
            "module_count": base["module_count"],
            "item_count": base["item_count"],
            "task_count": base["task_count"],
            "coverage": coverage,
            "orphan_item_count": base["orphan_item_count"],
            "unreferenced_item_count": base["unreferenced_item_count"],
            "unresolved_reference_count": base["unresolved_reference_count"],
            "content_depth_ok_count": len(index.items) - len(weak_items),
            "weak_content_count": len(weak_items),
            "missing_required_field_count": len(missing_fields),
            "missing_required_fields": [
                {"slug": slug, "field": field} for slug, field in sorted(missing_fields)
            ],
            "self_contained_coverage": base["self_contained_coverage"],
            "task_executable_count": len(index.tasks) - runtime_problems,
            "task_executable_problems": runtime_problems,
            "external_dependency_count": external_hits,
            "backward_relation_count": backward_relations,
            "domain_breakdown": breakdown,
        }

    @staticmethod
    def quality_to_yaml(index: ContentIndex) -> str:
        return yaml.safe_dump(
            ContentStats.compute_quality(index),
            sort_keys=True,
            allow_unicode=True,
            default_flow_style=False,
        )
