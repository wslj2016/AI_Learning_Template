"""Study runtime engine: plan item -> session -> result -> events -> history."""

from __future__ import annotations

import os
import socket
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ..content import ContentLoader
from ..content.model import ContentIndex
from ..events.factory import EventFactory
from ..events.model import EventType, Result, Subject
from ..projection import Projector
from ..store import EventStore
from .models import StudyResult, StudySession
from .resolver import SKILL_TYPES, StudyError, TaskResolver, mapped_event_type


def default_device() -> str:
    env = os.environ.get("LEARNING_DEVICE_ID")
    if env:
        return env
    host = "".join(ch for ch in socket.gethostname().lower() if ch.isalnum() or ch in "-")[:32]
    return host or "local"


class StudyEngine:
    """Records study facts through existing event types only.

    It never mutates state directly; Projector derives state from history.
    """

    def __init__(
        self,
        root: Path,
        content: ContentIndex | None = None,
        device_id: str | None = None,
    ):
        self.root = Path(root)
        self.content = content or ContentLoader(self.root).load()
        self.device_id = device_id or default_device()
        self.resolver = TaskResolver(self.content)
        self.factory = EventFactory(self.device_id)

    def projected(self):
        return Projector().project(EventStore(self.root).load_all())

    # ------------------------------------------------------------- workflow
    def start(self, date: str, plan_item_id: str) -> dict[str, Any]:
        projected = self.projected()
        plan_item = self.resolver.plan_item(projected, date, plan_item_id)
        task = self.resolver.task(plan_item["task_id"])
        item = self.resolver.item(task, plan_item["slug"])
        session = StudySession(
            session_id=str(uuid.uuid4()),
            started_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            date=date,
            plan_id=self.resolver.plan_id(projected, date),
            plan_item_id=plan_item_id,
            task_id=task.task_id,
            item_id=item.item_id,
            domain=item.domain,
        )
        context = self.resolver.build_context(plan_item, task, item, projected)
        return {"session": session.to_dict(), "context": context}

    def complete(
        self,
        date: str,
        plan_item_id: str,
        *,
        session_id: str,
        result: str,
        grade: int | None = None,
        answer: str | None = None,
        response_ms: int | None = None,
        duration_min: int = 5,
        evidence: list[dict] | None = None,
        self_evaluation: dict | None = None,
        skill_stage: str = "independent",
        started_at: str | None = None,
        timestamp: str | None = None,
    ) -> StudyResult:
        session_uuid = self._normalize_session(session_id)
        existing = [
            e
            for e in EventStore(self.root).load_all()
            if e.payload.get("session_id") == session_uuid
            and e.event_type
            in (EventType.REVIEW_COMPLETED, EventType.TEST_COMPLETED, EventType.SKILL_PRACTICE_COMPLETED)
        ]
        if existing:
            raise StudyError(
                f"session {session_id} already completed; 如需重试请使用新的 session"
            )
        projected = self.projected()
        plan_item = self.resolver.plan_item(projected, date, plan_item_id)
        task = self.resolver.task(plan_item["task_id"])
        item = self.resolver.item(task, plan_item["slug"])
        event_type = task.event_type
        correct = result in ("correct", "pass")
        partial = result in ("partial",)

        if event_type == "review_completed":
            grade = grade if grade is not None else (4 if correct else 1)
            event = self.factory.create(
                EventType.REVIEW_COMPLETED,
                Subject(item.domain),
                {
                    "mode": task.kind or "quiz",
                    "correct": correct,
                    "grade": grade,
                    "answer": answer,
                    "response_ms": response_ms,
                    "plan_item_id": plan_item_id,
                    "session_id": session_uuid,
                },
                item_id=item.item_id,
                result=Result.SUCCESS if correct else Result.FAILURE,
                timestamp=timestamp,
            )
        elif event_type == "test_completed":
            grade = grade if grade is not None else (4 if correct else 1)
            event = self.factory.create(
                EventType.TEST_COMPLETED,
                Subject(item.domain),
                {
                    "test_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"test:{session_id}")),
                    "mode": task.kind or "quiz",
                    "score": {
                        "total": 1,
                        "correct": 1 if correct else 0,
                        "incorrect": 0 if correct else 1,
                        "skipped": 0,
                    },
                    "attempts": [
                        {
                            "item_id": item.item_id,
                            "answer": answer,
                            "correct": correct,
                            "grade": grade,
                        }
                    ],
                    "plan_item_id": plan_item_id,
                    "session_id": session_uuid,
                },
                item_id=item.item_id,
                result=Result.SUCCESS if correct else Result.FAILURE,
                timestamp=timestamp,
            )
        else:  # skill_practice_completed
            outcome = "pass" if result == "pass" else ("partial" if result == "partial" else "fail")
            skill_ids = item.content.get("skill_id") or item.content.get("related_skills") or ["labview-core"]
            event = self.factory.create(
                EventType.SKILL_PRACTICE_COMPLETED,
                Subject(item.domain),
                {
                    "practice_item_id": item.item_id,
                    "skill_id": list(skill_ids),
                    "stage": skill_stage,
                    "outcome": outcome,
                    "self_evaluation": self_evaluation,
                    "evidence": evidence,
                    "duration_min": duration_min,
                    "plan_item_id": plan_item_id,
                    "session_id": session_uuid,
                },
                item_id=item.item_id,
                result=Result.SUCCESS if outcome == "pass" else (Result.PARTIAL if outcome == "partial" else Result.FAILURE),
                timestamp=timestamp,
            )

        store = EventStore(self.root)
        store.append(event)
        self._append_session(date, plan_item_id, session_uuid, item, duration_min, started_at or timestamp, correct)
        return self.result(session_uuid)

    def _append_session(
        self,
        date: str,
        plan_item_id: str,
        session_id: str,
        item,
        duration_min: int,
        started_at: str | None,
        correct: bool,
    ) -> None:
        start = started_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
        end = (datetime.fromisoformat(start) + timedelta(minutes=duration_min)).isoformat(timespec="seconds")
        payload = {
            "session_id": session_id,
            "started_at": start,
            "ended_at": end,
            "duration_min": duration_min,
            "subject": item.domain,
            "plan_id": self.resolver.plan_id(self.projected(), date),
            "item_count": 1,
            "summary": {"reviews": 1 if item.item_type not in SKILL_TYPES else 0, "tests": 0, "practices": 1 if item.item_type in SKILL_TYPES else 0, "correct": 1 if correct else 0, "incorrect": 0 if correct else 1},
        }
        event = self.factory.create(
            EventType.STUDY_SESSION_COMPLETED,
            Subject(item.domain),
            payload,
            item_id=session_id,
            result=Result.SUCCESS if correct else Result.PARTIAL,
        )
        EventStore(self.root).append(event)

    def skip(self, date: str, plan_item_id: str) -> dict[str, Any]:
        projected = self.projected()
        plan_item = self.resolver.plan_item(projected, date, plan_item_id)
        return {
            "plan_item_id": plan_item_id,
            "slug": plan_item.get("slug"),
            "status": "skipped",
            "note": (
                "skip 不写入学习事实；该项目将作为 backlog 由下一次 Planner 感知"
                "（通过 plan_completed/missed 机制），避免伪造学习事件。"
            ),
        }

    def result(self, session_id: str) -> StudyResult:
        session_id = self._normalize_session(session_id)
        events = EventStore(self.root).load_all()
        mapped = [
            e
            for e in events
            if e.payload.get("session_id") == session_id
            and e.event_type in (EventType.REVIEW_COMPLETED, EventType.TEST_COMPLETED, EventType.SKILL_PRACTICE_COMPLETED)
        ]
        if not mapped:
            raise StudyError(f"no study result found for session {session_id!r}")
        event = sorted(mapped, key=lambda e: (e.timestamp, e.device_id, e.event_id))[-1]
        item_id = event.item_id
        item = self.content.items.get(item_id)
        if item is None:
            raise StudyError(f"item {item_id} not found in content")
        projected = self.projected()
        date = self._plan_date_for(projected, event.payload.get("plan_item_id")) or event.timestamp[:10]
        correct = bool(event.payload.get("correct", event.payload.get("outcome") == "pass"))
        return StudyResult(
            session_id=session_id,
            domain=item.domain,
            item_id=item.item_id,
            slug=item.slug,
            title=item.title,
            item_type=item.item_type,
            task_id=event.payload.get("plan_item_id") or "-",
            event_type=event.event_type.value,
            result_label="correct/pass" if correct else "incorrect/fail",
            review=projected.files.get(f"state/{item.domain}/reviews/{item.item_id}.yaml") or {},
            weakness=projected.files.get(f"state/{item.domain}/weakness/{item.item_id}.yaml") or {},
            mastery=projected.files.get(f"state/{item.domain}/mastery/{item.item_id}.yaml") or {},
            progress=projected.files.get(f"state/global/progress/{date}.yaml") or {},
            daily=projected.files.get(f"state/global/daily/{date}.yaml") or {},
        )

    @staticmethod
    def _plan_date_for(projected, plan_item_id) -> str | None:
        if not plan_item_id:
            return None
        for key, daily in projected.files.items():
            if not key.startswith("state/global/daily/") or not key.endswith(".yaml"):
                continue
            items = (daily.get("plan") or {}).get("items", [])
            if any(i.get("plan_item_id") == plan_item_id for i in items):
                return key.split("/")[-1][:-5]
        return None

    @staticmethod
    def _normalize_session(session_id: str) -> str:
        try:
            uuid.UUID(session_id)
            return session_id
        except (ValueError, AttributeError):
            return str(uuid.uuid5(uuid.NAMESPACE_URL, f"session:{session_id}"))

    def today(self, date: str) -> dict[str, Any]:
        projected = self.projected()
        daily = projected.files.get(f"state/global/daily/{date}.yaml") or {}
        plan = daily.get("plan") or {}
        executed = set(daily.get("executed_plan_item_ids", []))
        items = []
        for item in sorted(plan.get("items", []), key=lambda i: i.get("seq", 0)):
            items.append(
                {
                    "plan_item_id": item.get("plan_item_id"),
                    "seq": item.get("seq"),
                    "slug": item.get("slug"),
                    "domain": item.get("domain"),
                    "item_type": item.get("item_type"),
                    "task_id": item.get("task_id"),
                    "estimated_min": item.get("estimated_min"),
                    "status": "done" if item.get("plan_item_id") in executed else "planned",
                }
            )
        return {
            "date": date,
            "checkin": daily.get("checkin"),
            "mode": plan.get("mode"),
            "plan_id": plan.get("plan_id"),
            "items": items,
        }

    def progress(self, date: str) -> dict[str, Any]:
        projected = self.projected()
        daily = projected.files.get(f"state/global/daily/{date}.yaml") or {}
        progress = projected.files.get(f"state/global/progress/{date}.yaml") or {}
        plan_items = (daily.get("plan") or {}).get("items", [])
        executed = set(daily.get("executed_plan_item_ids", []))
        completed_slugs = [
            item.get("slug")
            for item in plan_items
            if item.get("plan_item_id") in executed
        ]
        by_domain: dict[str, dict[str, int]] = {}
        for item in plan_items:
            entry = by_domain.setdefault(item.get("domain", "?"), {"planned": 0, "done": 0})
            entry["planned"] += 1
            if item.get("plan_item_id") in executed:
                entry["done"] += 1
        end_of_day = _end_of_day_utc(date)
        weakness_count = sum(
            1
            for key, value in projected.files.items()
            if "/weakness/" in key
            and isinstance(value, dict)
            and value.get("weakness_level") in ("medium", "high")
        )
        due_review_count = sum(
            1
            for key, value in projected.files.items()
            if "/reviews/" in key
            and isinstance(value, dict)
            and value.get("due_at")
            and _parse_utc(value["due_at"]) < end_of_day
        )
        practice_count = sum(
            1
            for key, value in projected.files.items()
            if "/skills/" in key
            and isinstance(value, dict)
            and int(value.get("attempts", 0)) > 0
        )
        return {
            "date": date,
            "planned": len(plan_items),
            "completed": len(executed),
            "skipped": 0,
            "remaining": max(0, len(plan_items) - len(executed)),
            "duration_min": progress.get("duration_min", 0),
            "items": sorted(completed_slugs),
            "weakness_count": weakness_count,
            "due_review_count": due_review_count,
            "practice_count": practice_count,
            "by_domain": {k: by_domain[k] for k in sorted(by_domain)},
        }


def _parse_utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _end_of_day_utc(date: str) -> datetime:
    d = datetime.fromisoformat(date)
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc) + timedelta(days=1)
