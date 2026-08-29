from __future__ import annotations

from learning.planner.available_time import derive_available_time


def _checkin(slots, date="2026-08-29"):
    return {"date": date, "slots": slots}


def test_certain_and_uncertain():
    available = derive_available_time(
        _checkin(
            [
                {"period": "lunch", "available_min": 20, "certain": True},
                {"period": "evening", "available_min": 60, "certain": False},
            ]
        )
    )
    assert available.certain_min == 20
    assert available.uncertain_min == 60
    assert available.total_available_min == 80
    assert available.planned_budget_min == 20  # 优先确定时间
    assert available.allocated_min == 18       # 20 × 0.9
    assert available.certainty == "certain"


def test_uncertain_only():
    available = derive_available_time(
        _checkin([{"period": "evening", "available_min": 30, "certain": False}])
    )
    assert available.certain_min == 0
    assert available.uncertain_min == 30
    assert available.planned_budget_min == 30
    assert available.allocated_min == 27
    assert available.certainty == "uncertain"


def test_zero_time():
    available = derive_available_time(_checkin([]))
    assert available.total_available_min == 0
    assert available.allocated_min == 0
    assert available.certainty == "none"


def test_null_minutes_uncertain_slot():
    available = derive_available_time(
        _checkin([{"period": "evening", "available_min": None, "certain": False}])
    )
    assert available.uncertain_min == 0
    assert available.total_available_min == 0
    assert available.certainty == "none"


def test_multiple_certain_slots_sum():
    available = derive_available_time(
        _checkin(
            [
                {"period": "lunch", "available_min": 20, "certain": True},
                {"period": "other", "available_min": 10, "certain": True},
            ]
        )
    )
    assert available.certain_min == 30
    assert available.allocated_min == 27
