"""Progress Intelligence: derived views over History + Projected State.

Principles:
- History = Fact, State = Projection, Progress = Derived View (read-only).
- Completion != Mastery: completed means "at least one successful attempt";
  mastered means MasteryState/SkillState reached familiar/mastered.
- All views are deterministic for (content, history, state, ref_date).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from ..content.model import ContentIndex
from ..events.model import Event, EventType, Result
from ..projection.projector import ProjectedState


MAPPED_EVENT_TYPES = {
    EventType.REVIEW_COMPLETED,
    EventType.TEST_COMPLETED,
    EventType.SKILL_PRACTICE_COMPLETED,
}
ACTIVE_RESULTS = {Result.SUCCESS, Result.PARTIAL}


class ProgressEngine:
    def __init__(self, content: ContentIndex, projected: ProjectedState, events: list[Event]):
        self.content = content
        self.projected = projected
        self.events = events

    # ------------------------------------------------------------- item view
    def item_progress(self, item_id: str, *, ref_date: str) -> dict[str, Any]:
        item = self.content.items.get(item_id)
        mastery = self.projected.files.get(f"state/{item.domain}/mastery/{item_id}.yaml") if item else None
        review = self.projected.files.get(f"state/{item.domain}/reviews/{item_id}.yaml") if item else None
        weakness = self.projected.files.get(f"state/{item.domain}/weakness/{item_id}.yaml") if item else None
        skill = self.projected.files.get(f"state/labview/skills/{item_id}.yaml") if item and item.domain == "labview" else None
        started = any(v is not None for v in (mastery, review, skill))
        completed = bool(
            (mastery and int(mastery.get("correct", 0)) >= 1)
            or (skill and int(skill.get("pass_count", 0)) >= 1)
        )
        mastered = bool(
            (mastery and mastery.get("mastery_level") in ("familiar", "mastered"))
            or (skill and skill.get("mastery_level") == "familiar")
        )
        weak = bool(weakness and weakness.get("weakness_level") in ("medium", "high"))
        due = overdue = False
        if review and review.get("due_at"):
            due_dt = _parse_utc(review["due_at"])
            overdue = due_dt < _start_of_day(ref_date)
            due = not overdue and due_dt < _end_of_day(ref_date)
        return {
            "item_id": item_id,
            "slug": item.slug if item else None,
            "domain": item.domain if item else None,
            "item_type": item.item_type if item else None,
            "started": started,
            "completed": completed,
            "mastered": mastered,
            "weak": weak,
            "due": due,
            "overdue": overdue,
            "attempts": int((review or mastery or {}).get("total_reviews", 0) or (mastery or {}).get("attempts", 0) or 0),
            "correct": int((review or {}).get("total_correct", 0) or (mastery or {}).get("correct", 0) or 0),
            "incorrect": int((review or {}).get("total_incorrect", 0) or (mastery or {}).get("incorrect", 0) or 0),
            "first_learned_at": (review or mastery or {}).get("first_review_at"),
            "last_learned_at": (review or mastery or {}).get("last_review_at"),
            "last_grade": (review or {}).get("last_grade"),
            "next_review_at": (review or {}).get("due_at"),
            "mastery_level": (mastery or {}).get("mastery_level", "new"),
            "review_state": (review or {}).get("state", "new"),
            "weakness_level": (weakness or {}).get("weakness_level", "low"),
            "weakness_error_count": int((weakness or {}).get("error_count", 0)),
            "last_review_event_id": (review or {}).get("last_review_event_id"),
            "last_error_event_id": (weakness or {}).get("last_error_event_id"),
        }

    # ----------------------------------------------------------- module view
    def module_progress(self, curriculum_id: str, module_id: str, *, ref_date: str) -> dict[str, Any]:
        curriculum = next((c for c in self.content.curricula if c.curriculum_id == curriculum_id), None)
        module = next((m for m in (curriculum.modules if curriculum else []) if m.module_id == module_id), None)
        if module is None:
            return {"error": "module not found"}
        items = [item.item_id for item in module.items]
        views = [self.item_progress(item_id, ref_date=ref_date) for item_id in items]
        total = len(views)
        started = sum(1 for v in views if v["started"])
        completed = sum(1 for v in views if v["completed"])
        mastered = sum(1 for v in views if v["mastered"])
        weak = sum(1 for v in views if v["weak"])
        due = sum(1 for v in views if v["due"])
        overdue = sum(1 for v in views if v["overdue"])
        return {
            "curriculum_id": curriculum_id,
            "module_id": module_id,
            "module_title": module.title,
            "module_total_items": total,
            "module_started_items": started,
            "module_completed_items": completed,
            "module_mastered_items": mastered,
            "module_weak_items": weak,
            "module_due_items": due,
            "module_overdue_items": overdue,
            "module_progress_ratio": round(completed / total, 3) if total else 0.0,
        }

    # ---------------------------------------------------------- domain view
    def domain_progress(self, domain: str, *, ref_date: str) -> dict[str, Any]:
        items = [item.item_id for item in self.content.items.values() if item.domain == domain]
        views = [self.item_progress(item_id, ref_date=ref_date) for item_id in items]
        total = len(views)
        started = sum(1 for v in views if v["started"])
        completed = sum(1 for v in views if v["completed"])
        mastered = sum(1 for v in views if v["mastered"])
        weak = sum(1 for v in views if v["weak"])
        due = sum(1 for v in views if v["due"])
        overdue = sum(1 for v in views if v["overdue"])
        review_count = sum(
            1 for e in self.events
            if e.subject.value == domain and e.event_type in (EventType.REVIEW_COMPLETED, EventType.TEST_COMPLETED)
        )
        practice_count = sum(
            1 for e in self.events
            if e.subject.value == domain and e.event_type == EventType.SKILL_PRACTICE_COMPLETED
        )
        return {
            "domain": domain,
            "total_items": total,
            "started_items": started,
            "completed_items": completed,
            "completion_ratio": round(completed / total, 3) if total else 0.0,
            "mastered_items": mastered,
            "weak_items": weak,
            "due_items": due,
            "overdue_items": overdue,
            "review_count": review_count,
            "practice_count": practice_count,
        }

    # --------------------------------------------------------- overall view
    def overall_progress(self, *, ref_date: str) -> dict[str, Any]:
        domains = sorted({i.domain for i in self.content.items.values()})
        domain_views = {domain: self.domain_progress(domain, ref_date=ref_date) for domain in domains}
        total = sum(v["total_items"] for v in domain_views.values())
        started = sum(v["started_items"] for v in domain_views.values())
        completed = sum(v["completed_items"] for v in domain_views.values())
        mastered = sum(v["mastered_items"] for v in domain_views.values())
        weak = sum(v["weak_items"] for v in domain_views.values())
        due = sum(v["due_items"] for v in domain_views.values())
        overdue = sum(v["overdue_items"] for v in domain_views.values())
        return {
            "total_items": total,
            "started_items": started,
            "completed_items": completed,
            "completion_ratio": round(completed / total, 3) if total else 0.0,
            "mastered_items": mastered,
            "weak_items": weak,
            "due_items": due,
            "overdue_items": overdue,
            "domains": domain_views,
        }

    # ------------------------------------------------------------- activity
    def activity(self, *, ref_date: str, days: int = 30) -> dict[str, Any]:
        start = _date_shift(ref_date, -days + 1)
        mapped = [
            e for e in self.events
            if e.event_type in MAPPED_EVENT_TYPES and start <= e.timestamp[:10] <= ref_date
        ]
        sessions = [
            e for e in self.events
            if e.event_type == EventType.STUDY_SESSION_COMPLETED and start <= e.timestamp[:10] <= ref_date
        ]
        today_mapped = [e for e in mapped if e.timestamp[:10] == ref_date]
        return {
            "today": self._activity_window(today_mapped, sessions, ref_date, days=1),
            "last_7_days": self._activity_window([e for e in mapped if e.timestamp[:10] >= _date_shift(ref_date, -6)], sessions, ref_date, days=7),
            "last_30_days": self._activity_window(mapped, sessions, ref_date, days=30),
        }

    def _activity_window(self, mapped, sessions, ref_date: str, days: int | None = None) -> dict[str, Any]:
        start = _date_shift(ref_date, -(days - 1)) if days else None
        if start:
            mapped = [e for e in mapped if e.timestamp[:10] >= start]
            sessions = [e for e in sessions if e.timestamp[:10] >= start]
        duration = sum(int(e.payload.get("duration_min", 0)) for e in sessions)
        errors = sum(
            1 for e in mapped
            if e.result in (Result.FAILURE,)
            or (e.event_type == EventType.SKILL_PRACTICE_COMPLETED and e.payload.get("outcome") == "fail")
        )
        practices = sum(1 for e in mapped if e.event_type == EventType.SKILL_PRACTICE_COMPLETED)
        return {
            "study_count": len(mapped),
            "duration_min": duration,
            "completed_tasks": len(mapped),
            "errors": errors,
            "practices": practices,
        }

    # --------------------------------------------------------------- streak
    def streak(self, *, ref_date: str) -> dict[str, Any]:
        active_days = sorted(
            {
                e.timestamp[:10]
                for e in self.events
                if e.event_type in MAPPED_EVENT_TYPES and e.result in ACTIVE_RESULTS
            }
        )
        current = 0
        cursor = _date_shift(ref_date, 0)
        active = set(active_days)
        while cursor in active:
            current += 1
            cursor = _date_shift(cursor, -1)
        longest = 0
        run = 0
        prev = None
        for day in active_days:
            if prev is None or _days_between(prev, day) == 1:
                run += 1
            else:
                run = 1
            longest = max(longest, run)
            prev = day
        return {
            "current_streak": current,
            "longest_streak": longest,
            "active_days": len(active_days),
        }

    # -------------------------------------------------------------- summary
    def summary(self, *, ref_date: str, days: int = 7) -> dict[str, Any]:
        start = _date_shift(ref_date, -(days - 1))
        mapped = [
            e for e in self.events
            if e.event_type in MAPPED_EVENT_TYPES and start <= e.timestamp[:10] <= ref_date
        ]
        sessions = [
            e for e in self.events
            if e.event_type == EventType.STUDY_SESSION_COMPLETED and start <= e.timestamp[:10] <= ref_date
        ]
        study_days = len({e.timestamp[:10] for e in mapped})
        domain_breakdown: dict[str, dict[str, int]] = {}
        for event in mapped:
            entry = domain_breakdown.setdefault(
                event.subject.value, {"completed": 0, "review": 0, "practice": 0, "errors": 0}
            )
            entry["completed"] += 1
            if event.event_type in (EventType.REVIEW_COMPLETED, EventType.TEST_COMPLETED):
                entry["review"] += 1
            if event.event_type == EventType.SKILL_PRACTICE_COMPLETED:
                entry["practice"] += 1
            if event.result == Result.FAILURE or (
                event.event_type == EventType.SKILL_PRACTICE_COMPLETED and event.payload.get("outcome") == "fail"
            ):
                entry["errors"] += 1
        weakness_counts = {"high": 0, "medium": 0}
        for key, value in self.projected.files.items():
            if "/weakness/" in key and isinstance(value, dict):
                level = value.get("weakness_level")
                if level in weakness_counts:
                    weakness_counts[level] += 1
        end = _end_of_day(ref_date)
        review_due = sum(
            1
            for key, value in self.projected.files.items()
            if "/reviews/" in key and isinstance(value, dict) and value.get("due_at")
            and _parse_utc(value["due_at"]) < end
        )
        review_overdue = sum(
            1
            for key, value in self.projected.files.items()
            if "/reviews/" in key and isinstance(value, dict) and value.get("due_at")
            and _parse_utc(value["due_at"]) < _start_of_day(ref_date)
        )
        return {
            "period_start": start,
            "period_end": ref_date,
            "days": days,
            "study_days": study_days,
            "tasks_completed": len(mapped),
            "study_time_min": sum(int(e.payload.get("duration_min", 0)) for e in sessions),
            "domains": {k: domain_breakdown[k] for k in sorted(domain_breakdown)},
            "review": {"due": review_due, "overdue": review_overdue},
            "weakness": weakness_counts,
        }

    # --------------------------------------------------------------- stats
    def stats(self, *, ref_date: str) -> dict[str, Any]:
        return {
            "overall": self.overall_progress(ref_date=ref_date),
            "activity": self.activity(ref_date=ref_date),
            "streak": self.streak(ref_date=ref_date),
            "summary_7d": self.summary(ref_date=ref_date, days=7),
        }

    # ------------------------------------------------------------- explain
    def explain_item(self, item_id: str, *, ref_date: str) -> dict[str, Any]:
        item = self.content.items.get(item_id)
        if item is None:
            return {"error": "item not found"}
        view = self.item_progress(item_id, ref_date=ref_date)
        reasons: list[str] = []
        if not view["started"]:
            reasons.append("从未学习：无 review/mastery/skill 状态")
        else:
            reasons.append(
                f"首次学习 {view['first_learned_at'] or '-'}，最近 {view['last_learned_at'] or '-'}，"
                f"共 {view['attempts']} 次（对 {view['correct']} / 错 {view['incorrect']}）"
            )
        reasons.append(f"完成度（至少一次成功）= {'是' if view['completed'] else '否'}；掌握 = {view['mastery_level']}")
        if view["weak"]:
            reasons.append(
                f"weak：错误 {view['weakness_error_count']} 次，级别 {view['weakness_level']}，"
                f"来源事件 {view['last_error_event_id'] or '-'}"
            )
        else:
            reasons.append("weak：否（weakness low 或无错误）")
        if view["due"] or view["overdue"]:
            reasons.append(
                f"review：{'逾期' if view['overdue'] else '到期'}（next_review {view['next_review_at'] or '-'}，"
                f"来源事件 {view['last_review_event_id'] or '-'}）"
            )
        else:
            reasons.append(f"review：未到期（next_review {view['next_review_at'] or '-'}）")
        return {"item_id": item_id, "slug": item.slug, "reasons": reasons, "view": view}

    def explain_module(self, curriculum_id: str, module_id: str, *, ref_date: str) -> dict[str, Any]:
        module = self.module_progress(curriculum_id, module_id, ref_date=ref_date)
        return {
            "module_id": module_id,
            "completion_reason": (
                f"完成率 {module['module_progress_ratio']:.1%} = "
                f"completed {module['module_completed_items']} / total {module['module_total_items']}"
            ),
            "module": module,
        }


def _parse_utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _start_of_day(date: str) -> datetime:
    d = datetime.fromisoformat(date)
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)


def _end_of_day(date: str) -> datetime:
    d = datetime.fromisoformat(date)
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc) + timedelta(days=1)


def _date_shift(date: str, days: int) -> str:
    d = datetime.fromisoformat(date) + timedelta(days=days)
    return d.strftime("%Y-%m-%d")


def _days_between(start: str, end: str) -> int:
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).days
