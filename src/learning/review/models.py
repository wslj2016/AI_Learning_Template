"""Review candidate and statistics models (derived, never source of truth)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ReviewCandidate:
    item_id: str
    domain: str
    item_type: str
    slug: str
    title: str
    review_state: str
    due_at: str | None
    overdue_by: int
    priority: int
    priority_label: str
    reason: list[str] = field(default_factory=list)
    weakness_level: str = "low"
    error_count: int = 0
    last_grade: int | None = None
    lapses: int = 0
    last_review_at: str | None = None
    last_review_event_id: str | None = None
    review_policy: str = "standard"

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "domain": self.domain,
            "item_type": self.item_type,
            "slug": self.slug,
            "title": self.title,
            "review_state": self.review_state,
            "due_at": self.due_at,
            "overdue_by": self.overdue_by,
            "priority": self.priority,
            "priority_label": self.priority_label,
            "reason": list(self.reason),
            "weakness_level": self.weakness_level,
            "error_count": self.error_count,
            "last_grade": self.last_grade,
            "lapses": self.lapses,
            "last_review_at": self.last_review_at,
            "last_review_event_id": self.last_review_event_id,
            "review_policy": self.review_policy,
        }
