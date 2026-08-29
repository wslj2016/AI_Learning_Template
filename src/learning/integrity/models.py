"""Integrity report models (read-only verification; never a source of truth)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


SEVERITIES = ("info", "warning", "error", "fatal")
CATEGORIES = (
    "event",
    "history",
    "state",
    "projection",
    "plan",
    "study",
    "content",
    "reference",
    "version",
    "determinism",
    "rebuild",
)


@dataclass
class IntegrityIssue:
    severity: str
    category: str
    entity_type: str
    entity_id: str
    message: str
    details: dict[str, Any] | None = None
    recoverable: bool = True

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(f"invalid severity {self.severity!r}")
        if self.category not in CATEGORIES:
            raise ValueError(f"invalid category {self.category!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity,
            "category": self.category,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "message": self.message,
            "details": self.details or {},
            "recoverable": self.recoverable,
        }


@dataclass
class IntegrityReport:
    issues: list[IntegrityIssue] = field(default_factory=list)
    checks: dict[str, str] = field(default_factory=dict)

    def add(self, issue: IntegrityIssue) -> None:
        self.issues.append(issue)

    def summary(self) -> dict[str, int]:
        counts = {severity: 0 for severity in SEVERITIES}
        for issue in self.issues:
            counts[issue.severity] += 1
        return counts

    def ok(self, strict: bool = False) -> bool:
        problematic = {"error", "fatal"}
        if strict:
            problematic.add("warning")
        return not any(i.severity in problematic for i in self.issues)

    def to_dict(self) -> dict[str, Any]:
        return {
            "checks": dict(sorted(self.checks.items())),
            "summary": self.summary(),
            "issues": [issue.to_dict() for issue in self.issues],
        }
