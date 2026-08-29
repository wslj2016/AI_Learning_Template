"""Planner candidate and plan models (derived decisions, not source of truth)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PlannerCandidate:
    item_id: str
    domain: str
    item_type: str
    slug: str
    title: str
    task_id: str
    action: str          # review | new | practice | daily_test | reading | listening
    kind: str            # plan item kind (Phase 2.1 enum)
    estimated_min: int
    priority: int
    reason: list[str] = field(default_factory=list)
    source: str = "review"   # review | new | backlog | weakness
    module_order: int = 999
    due_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "domain": self.domain,
            "item_type": self.item_type,
            "slug": self.slug,
            "task_id": self.task_id,
            "action": self.action,
            "kind": self.kind,
            "estimated_min": self.estimated_min,
            "priority": self.priority,
            "reason": list(self.reason),
            "source": self.source,
            "module_order": self.module_order,
            "due_at": self.due_at,
        }


@dataclass
class TodayPlan:
    date: str
    mode: str
    available: AvailableTime
    items: list[dict[str, Any]] = field(default_factory=list)
    rationale: dict[str, Any] = field(default_factory=dict)

    def total_min(self) -> int:
        return sum(int(item.get("estimated_min", 0)) for item in self.items)
