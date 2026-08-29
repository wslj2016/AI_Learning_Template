"""Loads content/ tree into a ContentIndex with deterministic item ids."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

import yaml

from ..store.loader import normalize_datetimes
from .model import ContentIndex, ContentItem, Curriculum, ExternalMaterial, LearningTask, Module


ITEM_SUBDIRS = {
    "japanese": {"vocab", "kanji", "grammar", "reading", "listening"},
    "labview": {"concepts", "patterns", "vis", "practices", "exercises", "projects"},
}

ITEM_TYPE_BY_DIR = {
    "vocab": "vocabulary",
    "kanji": "kanji",
    "grammar": "grammar",
    "reading": "reading",
    "listening": "listening",
    "concepts": "concept",
    "patterns": "pattern",
    "vis": "vi",
    "practices": "practice",
    "exercises": "exercise",
    "projects": "project_task",
}


def derive_item_id(domain: str, item_type: str, slug: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"ai-learning:{domain}:{item_type}:{slug}"))


class ContentLoader:
    def __init__(self, root: Path):
        self.root = Path(root)

    def load(self, include_external: bool = True) -> ContentIndex:
        index = ContentIndex()
        content_root = self.root / "content"
        if not content_root.exists():
            return index

        for domain in sorted(p for p in content_root.iterdir() if p.is_dir()):
            if domain.name == "external" and include_external:
                self._load_external(index, domain)
                continue
            if domain.name == "external":
                continue
            if domain.name not in ITEM_SUBDIRS:
                continue
            self._load_domain(index, domain)

        self._resolve_modules(index)
        self._resolve_task_items(index)
        return index

    def _load_domain(self, index: ContentIndex, domain_dir: Path) -> None:
        domain = domain_dir.name
        for subdir in sorted(p for p in domain_dir.iterdir() if p.is_dir()):
            item_type = ITEM_TYPE_BY_DIR.get(subdir.name)
            if item_type is None:
                continue
            for path in sorted(p for p in subdir.iterdir() if p.suffix == ".yaml"):
                raw = self._read(path)
                item = self._item_from_raw(raw, domain, item_type, path)
                index.items[item.item_id] = item
                index.items_by_slug[item.slug] = item
                index.raw_files[str(path)] = raw

        curriculum_file = domain_dir / "curriculum.yaml"
        if curriculum_file.exists():
            raw = self._read(curriculum_file)
            index.raw_files[str(curriculum_file)] = raw
            index.curricula.append(self._curriculum_from_raw(raw, curriculum_file))

        tasks_file = domain_dir / "tasks.yaml"
        if tasks_file.exists():
            raw = self._read(tasks_file)
            index.raw_files[str(tasks_file)] = raw
            for task_raw in raw.get("tasks", []):
                task = LearningTask(
                    task_id=task_raw["task_id"],
                    domain=task_raw.get("domain", domain),
                    title=task_raw["title"],
                    kind=task_raw.get("kind", "practice"),
                    item_slugs=list(task_raw.get("item_slugs", [])),
                    event_type=task_raw.get("event_type", "review_completed"),
                    assessment=task_raw.get("assessment"),
                    instructions=list(task_raw.get("instructions", [])),
                    estimated_min=task_raw.get("estimated_min", 5),
                    self_contained=bool(task_raw.get("self_contained", True)),
                    path=str(tasks_file),
                )
                index.tasks.append(task)

    def _load_external(self, index: ContentIndex, external_dir: Path) -> None:
        materials_file = external_dir / "materials.yaml"
        if not materials_file.exists():
            return
        raw = self._read(materials_file)
        index.raw_files[str(materials_file)] = raw
        for mat in raw.get("materials", []):
            index.external_materials.append(
                ExternalMaterial(
                    material_id=mat["material_id"],
                    material_type=mat.get("type", "reference"),
                    title=mat["title"],
                    ref=mat.get("ref", ""),
                    note=mat.get("note", ""),
                    domains=list(mat.get("domains", [])),
                    path=str(materials_file),
                )
            )

    def _item_from_raw(self, raw: dict, domain: str, item_type: str, path: Path) -> ContentItem:
        slug = raw["slug"]
        provided_id = raw.get("item_id")
        item_id = provided_id if isinstance(provided_id, str) else derive_item_id(domain, item_type, slug)
        return ContentItem(
            slug=slug,
            domain=raw.get("domain", domain),
            item_type=raw.get("item_type", item_type),
            title=raw["title"],
            content_version=raw.get("content_version"),
            status=raw.get("status", "active"),
            item_id=item_id,
            content=raw.get("content", raw),
            relations=list(raw.get("relations", [])),
            source=raw.get("source", {"type": "synthetic"}),
            path=str(path),
        )

    def _curriculum_from_raw(self, raw: dict, path: Path) -> Curriculum:
        modules = [
            Module(
                module_id=mod["module_id"],
                title=mod.get("title", mod["module_id"]),
                objective=mod.get("objective", ""),
                order=mod.get("order"),
                prerequisite_modules=list(mod.get("prerequisite_modules", [])),
                item_slugs=list(mod.get("items", [])),
                items=[],
            )
            for mod in raw.get("modules", [])
        ]
        return Curriculum(
            curriculum_id=raw["curriculum_id"],
            domain=raw["domain"],
            goal=raw["goal"],
            title=raw.get("title", raw["curriculum_id"]),
            description=raw.get("description", ""),
            version=raw.get("version", 1),
            prerequisites=list(raw.get("prerequisites", [])),
            completion_criteria=list(raw.get("completion_criteria", [])),
            modules=modules,
            path=str(path),
        )

    def _resolve_modules(self, index: ContentIndex) -> None:
        for curriculum in index.curricula:
            for module in curriculum.modules:
                for slug in module.item_slugs:
                    item = index.items_by_slug.get(slug)
                    if item is not None:
                        module.items.append(item)

    def _resolve_task_items(self, index: ContentIndex) -> None:
        for task in index.tasks:
            task.items = [
                index.items_by_slug[slug] for slug in task.item_slugs if slug in index.items_by_slug
            ]

    def _read(self, path: Path) -> dict[str, Any]:
        with open(path, "r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
        if not isinstance(data, dict):
            raise ValueError(f"content file must contain a YAML mapping: {path}")
        return normalize_datetimes(data)
