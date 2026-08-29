"""Deterministic content statistics (docs/content-system.md)."""

from __future__ import annotations

from collections import Counter

import yaml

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
