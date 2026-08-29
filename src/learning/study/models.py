"""Study runtime models (workflow artifacts; learning facts live in history/)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class StudySession:
    session_id: str
    started_at: str
    date: str
    plan_id: str | None
    plan_item_id: str
    task_id: str
    item_id: str
    domain: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "started_at": self.started_at,
            "date": self.date,
            "plan_id": self.plan_id,
            "plan_item_id": self.plan_item_id,
            "task_id": self.task_id,
            "item_id": self.item_id,
            "domain": self.domain,
        }


@dataclass
class StudyResult:
    session_id: str
    domain: str
    item_id: str
    slug: str
    title: str
    item_type: str
    task_id: str
    event_type: str
    result_label: str
    review: dict[str, Any] = field(default_factory=dict)
    weakness: dict[str, Any] = field(default_factory=dict)
    mastery: dict[str, Any] = field(default_factory=dict)
    progress: dict[str, Any] = field(default_factory=dict)
    daily: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "domain": self.domain,
            "item_id": self.item_id,
            "slug": self.slug,
            "title": self.title,
            "item_type": self.item_type,
            "task_id": self.task_id,
            "event_type": self.event_type,
            "result": self.result_label,
            "review": self.review,
            "weakness": self.weakness,
            "mastery": self.mastery,
            "progress": self.progress,
            "daily": self.daily,
        }
