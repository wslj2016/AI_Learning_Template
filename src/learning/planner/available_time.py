"""Available time derivation from a checkin payload (docs/planner-system.md §3)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


# Fixed planning buffer: plan allocates 90% of the certain (or fallback) budget.
PLAN_BUFFER = 0.9


@dataclass
class AvailableTime:
    date: str
    certain_min: int = 0
    uncertain_min: int = 0
    slots: list[dict[str, Any]] = field(default_factory=list)

    @property
    def total_available_min(self) -> int:
        return self.certain_min + self.uncertain_min

    @property
    def planned_budget_min(self) -> int:
        """Planner 默认优先使用确定时间；无确定时间才使用不确定时间。"""
        return self.certain_min if self.certain_min > 0 else self.uncertain_min

    @property
    def allocated_min(self) -> int:
        return int(self.planned_budget_min * PLAN_BUFFER)

    @property
    def certainty(self) -> str:
        if self.certain_min > 0:
            return "certain"
        if self.uncertain_min > 0:
            return "uncertain"
        return "none"

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.date,
            "certain_min": self.certain_min,
            "uncertain_min": self.uncertain_min,
            "total_available_min": self.total_available_min,
            "planned_budget_min": self.planned_budget_min,
            "allocated_min": self.allocated_min,
            "certainty": self.certainty,
            "slots": self.slots,
        }


def derive_available_time(checkin_payload: dict[str, Any]) -> AvailableTime:
    """Derive AvailableTime from a checkin_recorded payload (deterministic)."""
    date = str(checkin_payload["date"])
    certain_min = 0
    uncertain_min = 0
    slots: list[dict[str, Any]] = []
    for slot in checkin_payload.get("slots", []):
        period = str(slot.get("period", "other"))
        available_min = slot.get("available_min")
        certain = bool(slot.get("certain", False))
        minutes = int(available_min) if isinstance(available_min, int) else 0
        slots.append(
            {
                "period": period,
                "available_min": minutes if available_min is not None else None,
                "certain": certain,
            }
        )
        if available_min is not None:
            if certain:
                certain_min += minutes
            else:
                uncertain_min += minutes
    return AvailableTime(
        date=date,
        certain_min=certain_min,
        uncertain_min=uncertain_min,
        slots=slots,
    )
