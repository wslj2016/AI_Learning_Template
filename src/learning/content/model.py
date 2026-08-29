"""Content model: curriculum, modules, items, tasks, external materials."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ContentItem:
    slug: str
    domain: str
    item_type: str
    title: str
    content_version: int
    status: str
    item_id: str
    content: dict[str, Any]
    relations: list[dict[str, Any]]
    source: dict[str, Any]
    path: str


@dataclass
class Module:
    module_id: str
    title: str
    objective: str
    order: int
    prerequisite_modules: list[str]
    item_slugs: list[str] = field(default_factory=list)
    items: list[ContentItem] = field(default_factory=list)


@dataclass
class Curriculum:
    curriculum_id: str
    domain: str
    goal: str
    title: str
    description: str
    version: int
    prerequisites: list[str]
    completion_criteria: list[str]
    modules: list[Module]
    path: str


@dataclass
class LearningTask:
    task_id: str
    domain: str
    title: str
    kind: str
    item_slugs: list[str]
    items: list[ContentItem] = field(default_factory=list)
    event_type: str = "review_completed"
    assessment: dict[str, Any] | None = None
    instructions: list[str] = field(default_factory=list)
    estimated_min: int = 5
    self_contained: bool = True
    path: str = ""


@dataclass
class ExternalMaterial:
    material_id: str
    material_type: str
    title: str
    ref: str
    note: str = ""
    domains: list[str] = field(default_factory=list)
    path: str = ""


@dataclass
class ContentIndex:
    curricula: list[Curriculum] = field(default_factory=list)
    items: dict[str, ContentItem] = field(default_factory=dict)  # by item_id
    items_by_slug: dict[str, ContentItem] = field(default_factory=dict)
    tasks: list[LearningTask] = field(default_factory=list)
    external_materials: list[ExternalMaterial] = field(default_factory=list)
    raw_files: dict[str, dict[str, Any]] = field(default_factory=dict)
